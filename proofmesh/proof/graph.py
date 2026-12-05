"""The proof DAG.

Nodes are claims; edges point from a premise to the step that uses it.  The
graph knows nothing about rules - only about topology - which is why the same
structure can be reused for a different formal system by swapping the rule
set.

The two operations everything else is built on:

* ``closure()``   -- which targets are reachable from the assumptions.  A proof
  is *closed* when the target is in that set.  Reachability is computed from
  assumptions outward, not from the target inward, so a cycle can never make
  an unreachable node look proved.
* ``layers()``    -- a topological layering.  The depth of a node is its
  longest dependency chain, which is the natural "how much sub-structure does
  this rest on" measure and the input to the difficulty estimate used by the
  frontier policy.
"""
from ..core.errors import SchemaError
from .claim import Claim


class Node(object):
    __slots__ = ("nid", "claim", "rule", "premises", "origin", "note")

    def __init__(self, nid, claim, rule=None, premises=(), origin="agent", note=""):
        self.nid = nid
        self.claim = claim
        self.rule = rule
        self.premises = tuple(premises)
        self.origin = origin
        self.note = note

    @property
    def is_open(self):
        """A node with no justification is open - it still has to be proved.

        Deliberately *not* called ``open``: shadowing the builtin on the
        instance makes ``open(path)`` inside the class body fail with a
        confusing TypeError, and that mistake has cost people hours.
        """
        return self.rule is None

    def to_dict(self):
        return {
            "nid": self.nid,
            "claim": self.claim.to_dict(),
            "rule": self.rule,
            "premises": list(self.premises),
            "origin": self.origin,
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, row):
        return cls(row["nid"], Claim.from_dict(row["claim"]),
                   row.get("rule"), row.get("premises") or (),
                   row.get("origin", "agent"), row.get("note", ""))

    def __repr__(self):
        return "<Node %s %s rule=%s>" % (self.nid, self.claim.label, self.rule)


class ProofGraph(object):
    def __init__(self, name="proof"):
        self.name = name
        self.nodes = {}
        self._next = 1
        self._by_claim = {}

    # -- construction ---------------------------------------------------
    def add(self, claim, rule=None, premises=(), origin="agent", note=""):
        existing = self._by_claim.get(claim.key)
        if existing is not None:
            node = self.nodes[existing]
            # A second arrival at the same claim upgrades an open node with a
            # real justification - that is the common case when two agents
            # converge, and it must not create a duplicate.
            if node.is_open and rule is not None:
                premises = tuple(p for p in premises if p != existing)
                node.rule = rule
                node.premises = premises
                node.origin = origin
                node.note = note
            return node
        nid = "n%03d" % self._next
        self._next += 1
        node = Node(nid, claim, rule, premises, origin, note)
        self.nodes[nid] = node
        self._by_claim[claim.key] = nid
        self._validate(premises)
        return node

    def _validate(self, premises):
        for pid in premises:
            if pid not in self.nodes:
                raise SchemaError("premise %r is not in the graph" % (pid,))

    def open_claim(self, claim, origin="agent", note=""):
        return self.add(claim, None, (), origin, note)

    def close_with(self, nid, rule, premises, origin="agent"):
        node = self.nodes.get(nid)
        if node is None:
            raise SchemaError("no node %r" % (nid,))
        if nid in premises:
            # A step that cites itself as a premise is the graph-level form of
            # "assume the conclusion".  Rejecting it here - rather than relying
            # on ``cycle()`` after the fact - keeps the invariant local so no
            # caller can accidentally build the bad edge.
            raise SchemaError("node %r cannot be its own premise" % (nid,))
        node.rule = rule
        node.premises = tuple(premises)
        node.origin = origin
        self._validate(node.premises)
        return node

    # -- lookup ---------------------------------------------------------
    def get(self, nid):
        return self.nodes.get(nid)

    def find(self, claim):
        nid = self._by_claim.get(claim.key)
        return self.nodes.get(nid) if nid else None

    def __len__(self):
        return len(self.nodes)

    def __iter__(self):
        return iter(sorted(self.nodes.values(), key=lambda n: n.nid))

    def by_origin(self, origin):
        return [n for n in self if n.origin == origin]

    def open_nodes(self):
        return [n for n in self if n.is_open]

    def assumptions(self):
        from .claim import ASSUMABLE
        return [n for n in self if n.claim.kind in ASSUMABLE]

    # -- topology -------------------------------------------------------
    def edges(self):
        out = []
        for node in self:
            for pid in node.premises:
                out.append((pid, node.nid))
        return out

    def children(self, nid):
        return [n.nid for n in self if nid in n.premises]

    def parents(self, nid):
        node = self.nodes.get(nid)
        return list(node.premises) if node else []

    def cycle(self):
        """Return a node id sequence forming a cycle, or ``None``.

        A proof graph containing a cycle is never accepted regardless of the
        rule checks: it is the structural analogue of "assume what you are
        trying to prove".
        """
        state = {}
        stack = []

        def visit(nid):
            state[nid] = 1
            stack.append(nid)
            for pid in self.nodes[nid].premises:
                mark = state.get(pid, 0)
                if mark == 1:
                    idx = stack.index(pid)
                    return stack[idx:] + [pid]
                if mark == 0:
                    found = visit(pid)
                    if found:
                        return found
            stack.pop()
            state[nid] = 2
            return None

        for nid in self.nodes:
            if state.get(nid, 0) == 0:
                found = visit(nid)
                if found:
                    return found
        return None

    def closure(self):
        """Node ids proved from the assumptions, in dependency order.

        Seeds are ``given``/``axiom``/``lemma`` nodes: anything already
        assumed is available for free.  Everything else must have a rule and
        all premises inside the set, which is what "closed" means.
        """
        from .claim import ASSUMABLE
        ready = set()
        for node in self:
            if node.claim.kind in ASSUMABLE:
                ready.add(node.nid)
        changed = True
        while changed:
            changed = False
            for node in self:
                if node.nid in ready or node.is_open:
                    continue
                if node.premises and all(p in ready for p in node.premises):
                    ready.add(node.nid)
                    changed = True
                elif not node.premises and node.rule in ("numeric", "axiom_use", "lemma_use"):
                    ready.add(node.nid)
                    changed = True
        return ready

    def is_closed(self, target_claim):
        node = self.find(target_claim)
        if node is None:
            return False
        return node.nid in self.closure()

    def layers(self):
        """Longest-dependency depth per node (Kahn layering)."""
        depth = {}
        for nid in self._topo_order():
            node = self.nodes[nid]
            if not node.premises:
                depth[nid] = 0
            else:
                depth[nid] = 1 + max(depth.get(p, 0) for p in node.premises)
        return depth

    def _topo_order(self):
        indeg = dict((nid, len(n.premises)) for nid, n in self.nodes.items())
        ready = [nid for nid, d in indeg.items() if d == 0]
        ready.sort()
        order = []
        while ready:
            nid = ready.pop(0)
            order.append(nid)
            for child in self.children(nid):
                indeg[child] -= 1
                if indeg[child] == 0:
                    ready.append(child)
            ready.sort()
        if len(order) != len(self.nodes):
            raise SchemaError("graph has a cycle; layers are undefined")
        return order

    def max_depth(self):
        layers = self.layers()
        return max(layers.values()) if layers else 0

    def width(self, layer_index):
        layers = self.layers()
        return sum(1 for v in layers.values() if v == layer_index)

    # -- statistics -----------------------------------------------------
    def stats(self):
        closure = self.closure()
        return {
            "nodes": len(self.nodes),
            "open": len(self.open_nodes()),
            "closed": len(closure),
            "depth": self.max_depth() if self.cycle() is None else -1,
            "assumptions": len(self.assumptions()),
            "cyclic": self.cycle() is not None,
        }

    # -- serialisation --------------------------------------------------
    def to_dict(self):
        return {"name": self.name,
                "next": self._next,
                "nodes": [n.to_dict() for n in self]}

    @classmethod
    def from_dict(cls, row):
        g = cls(row.get("name", "proof"))
        g._next = int(row.get("next", 1))
        for nrow in row.get("nodes") or []:
            node = Node.from_dict(nrow)
            g.nodes[node.nid] = node
            g._by_claim[node.claim.key] = node.nid
        return g

    def copy(self):
        return ProofGraph.from_dict(self.to_dict())

    def __repr__(self):
        return "<ProofGraph %s %d nodes>" % (self.name, len(self.nodes))
