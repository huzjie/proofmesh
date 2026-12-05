"""Which open subgoal to work on next.

Five policies, each with a reason to exist:

``dfs``           dive at the newest open node.  Cheapest bookkeeping, but it
                  oscillates: prove a, open b, prove b, open c, and never
                  notice that c was unprovable from the start.
``breadth_first`` drain shallow nodes first.  Great for short proofs, wastes
                  budget opening wide frontiers it cannot close.
``gap_weighted``  score = (1 - depth/max_depth) * (1 + gap_count) / (1 +
                  attempts).  Rewards shallow nodes, nodes near a known gap
                  and nodes that have not already been hammered.
``cost_aware``    gap_weighted divided by the marginal cost per step, so a
                  cheap prover gets more shots.
``random``        the honest control.  If a clever policy cannot beat random
                  on your problem set, the policy is decoration.

``gap_weighted`` is the default because it is the only one that uses the
information the checker already paid for: a located gap is evidence about
*where* the proof will fail, and throwing that away is the single biggest
waste in a naive loop.
"""
import math

POLICIES = ("dfs", "breadth_first", "gap_weighted", "cost_aware", "random")


class FrontierPolicy(object):
    def __init__(self, name="gap_weighted", adaptive=True):
        if name not in POLICIES:
            raise ValueError("unknown frontier policy %r (have: %s)"
                             % (name, ", ".join(POLICIES)))
        self.name = name
        self.adaptive = adaptive

    def score(self, node, ctx, layer_of):
        depth = layer_of.get(node.nid, 0)
        max_depth = max(1, ctx.depth)
        shallow = 1.0 - float(depth) / max_depth
        gaps = len(getattr(node, "gap_codes", ()) or ())
        tries = ctx.attempts.get(node.claim.label, 0)
        if self.name == "dfs":
            return float(depth) * 10.0 + (0.001 * int(node.nid[1:]))
        if self.name == "breadth_first":
            return -float(depth) * 10.0 - tries
        if self.name == "random":
            return ctx.rng.random()
        base = (0.35 + 0.65 * shallow) * (1.0 + 0.5 * gaps) / (1.0 + 0.6 * tries)
        # A freshly opened subgoal is the single most promising thing in the
        # frontier: it was just identified as the missing premise of a step
        # whose other premises are already in hand.  Without this bonus the
        # policy keeps returning to the outer goal (higher ``shallow``), which
        # re-derives the same subgoal it already opened and stalls a
        # multi-hop chain at its second hop.
        if tries == 0:
            base *= 1.6
        if self.name == "cost_aware":
            per_step = 0.031 + 0.004 * depth
            base = base / per_step
        return base

    def choose(self, ctx):
        """Return the chosen node, or ``None`` when nothing is worth trying.

        Filtering happens *before* scoring: a node that has exhausted its
        attempt budget is dropped from the candidate set, never merely
        down-weighted.  Otherwise every policy eventually returns the same
        dead node and the difference between policies disappears.
        """
        nodes = [n for n in ctx.open_nodes if not ctx.stale(n.claim.label)]
        if not nodes:
            return None
        layer_of = _layers_safe(ctx.graph)
        scored = [(self.score(n, ctx, layer_of), n.nid, n) for n in nodes]
        scored.sort(key=lambda row: (-row[0], row[1]))
        top = scored[0][0]
        ties = [row for row in scored if abs(row[0] - top) < 1e-9]
        if len(ties) > 1 and self.name == "random":
            return ties[ctx.rng.randint(0, len(ties) - 1)][2]
        return scored[0][2]

    def describe(self):
        return {"name": self.name, "adaptive": self.adaptive,
                "policies": list(POLICIES)}


def _layers_safe(graph):
    try:
        return graph.layers()
    except Exception:
        return {}


def select(name="gap_weighted", adaptive=True):
    return FrontierPolicy(name, adaptive)


def branch_factor(policy, ctx, base=2):
    """How many children to open for one subgoal.

    Adaptive branching spends more children on *new* nodes and fewer on nodes
    that already failed: a node that just failed twice is unlikely to yield
    three good branches, but a fresh node is exactly where diversity pays.
    """
    if not policy.adaptive:
        return max(1, base)
    node_tries = min(ctx.attempts.values()) if ctx.attempts else 0
    bonus = 1 if node_tries == 0 else 0
    penalty = 1 if ctx.n_open > 3 * max(1, base) else 0
    return max(1, base + bonus - penalty)
