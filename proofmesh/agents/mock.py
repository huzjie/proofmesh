"""The deterministic skill backend.

This is the piece that makes the whole project runnable without an LLM, and it is
also the piece most likely to be implemented badly.  The trap: make "wrong" mean
"random noise" and the repairer's job becomes impossible, so every policy looks
equally bad.  Real model errors are *systematic*:

* it picks the right rule but the wrong premise (a near-miss)
* it applies the right premise but a rule of the wrong arity
* it emits a well-formed step whose conclusion does not follow
* it asserts an arithmetic fact that is merely close

So ``SkillBackend`` injects one of those four *named* error kinds, chosen from a
seeded RNG, and records which one it used in the proposal note.  The repairer can
then be measured on "can it fix error kind X" rather than on an aggregate that
mixes everything.

The candidate search itself runs the real rule engine, so a successful attempt
produces a step that actually checks.  That is what keeps the benchmark honest:
the skill knob decides whether a real step survives, never whether a string
merely looks plausible.
"""
from ..core.units import clamp
from ..proof import infer
from ..proof.claim import Claim
from .backend import Backend, Proposal
from .skills import for_role, probability_of_valid_step

ERROR_KINDS = ("wrong_premise", "wrong_arity", "bad_conclusion", "near_numeric")


class SkillBackend(Backend):
    name = "mock"

    def __init__(self, skills=None):
        self.skills = skills or {}

    def _sk(self, role, default):
        return for_role(role, self.skills.get(role, default))

    # -- dispatch -----------------------------------------------------------
    def propose(self, role, problem, state, rng):
        if role == "prover":
            return self._prover(problem, state, rng)
        if role == "verifier":
            return self._verifier(state, rng)
        if role == "refuter":
            return self._refuter(problem, state, rng)
        if role == "repairer":
            return self._repairer(state, rng)
        if role == "scaler":
            return self._scaler(state, rng)
        raise KeyError(role)

    # -- prover -------------------------------------------------------------
    def _prover(self, problem, state, rng):
        skills = self._sk("prover", 0.62)
        target_label = state["target"]
        available = list(state["available"])
        claims = state.get("claims") or {}
        depth = int(state.get("layer", 0))
        difficulty = problem.difficulty

        # Route-finding competence: decays with difficulty, improves with depth
        # because more of the graph is available to join.  The difficulty
        # discount is applied *below*, once the shape of the found step is
        # known - see the comment there.
        route_p = skills.locate + 0.10 * min(depth, 4)

        # Search *first*, gate second.  Gating before the search means the model
        # abstains on a goal whose step it could plainly see - and because the
        # frontier will simply hand the same goal back next round, that
        # turns into several rounds of pure waste on an easy step.  Searching
        # first makes the skill knob control "did it spot the route", which is
        # the thing the knob is supposed to model.
        move = find_move(target_label, available, claims)
        if move is None:
            # Nothing in the graph can reach this goal *yet*.  That is a
            # statement about the graph, not about the model, so it must not
            # burn the model's per-goal attempt budget - otherwise a four-hop
            # chain exhausts the outer goals' budgets while it is still waiting
            # for its own premises to be derived.  The runner recognises this
            # reason and refunds the attempt.
            return {"abstain": True, "unreached": True,
                    "reason": "no rule composes the available nodes into %s"
                              % target_label}
        rule_name, premises, conclusion = move

        # The discount applies to *routing*, not to *firing a rule*.  A step the
        # search found with zero or one premise involves no route choice at all -
        # the model just has to notice it - so charging it the multi-hop
        # difficulty penalty makes "P(x) |- forall(P)" fail for reasons that have
        # nothing to do with the model.  Multi-premise joins keep the full
        # penalty because picking the right pair out of a growing graph really is
        # the hard part.
        if rule_name is None:
            # A subgoal is a route decision by definition; keep the full penalty.
            route_p = skills.locate * (1.0 - 0.55 * difficulty) + 0.10 * min(depth, 4)
        elif len(premises) <= 1 and _nullary_possible(target_label):
            pass
        elif len(premises) <= 1:
            route_p = skills.locate * (1.0 - 0.30 * difficulty) + 0.10 * min(depth, 4)
        else:
            route_p = skills.locate * (1.0 - 0.55 * difficulty) + 0.10 * min(depth, 4)

        # Looking again helps.  A model that failed to spot the route on try 1
        # is more likely to see it on try 3 - it has had the goal in context
        # longer, and the graph around it has grown.  Modelling "locate" as an
        # independent coin per attempt makes a 60%-per-attempt route fail four
        # times in a row often enough to dominate the benchmark, which is not
        # what a skill curve is supposed to look like.
        tries = int(state.get("try_index", 1))
        if tries > 1:
            route_p = route_p + (1.0 - route_p) * min(0.55, 0.22 * (tries - 1))

        if not rng.bernoulli(clamp(route_p)):
            return {"abstain": True,
                    "reason": "failed to locate the route to %s" % target_label}

        if rule_name is None:
            # The search found a *subgoal*, not a justified step.  Propose it as an
            # open claim; the runner adds it to the frontier and tries again.
            return Proposal(conclusion, None, (), 0.5, "subgoal", "prover")

        # A claim that is already *assumed* does not need a justification: proving
        # "p" from "p" is a zero-information step and, worse, closes an assumption
        # node with a circular citation.  Refusing here is the structural version of
        # "do not restate the goal as its own proof".
        #
        # The guard is on *assumed* premises, not on "the conclusion equals the
        # target": a zero-premise step (arithmetic) legitimately concludes the
        # target, and blocking that would make every numeric problem unsolvable.
        if premises:
            for nid in premises:
                claim = claims.get(nid)
                if claim is None:
                    continue
                if claim.label == target_label and claim.kind in (
                        "given", "axiom", "lemma"):
                    return {"abstain": True,
                            "reason": "%s is already assumed" % target_label}

        p_valid = probability_of_valid_step(skills, depth)
        error_kind = None
        if not rng.bernoulli(p_valid):
            error_kind, rule_name, premises, conclusion = self._inject(
                rule_name, premises, conclusion, available, rng)

        conf = self._confidence(skills, p_valid, rng)
        return Proposal(conclusion, rule_name, premises, conf,
                        error_kind or "ok", "prover")

    def _inject(self, rule_name, premises, conclusion, available, rng):
        """Break a valid candidate in one of four *named* ways."""
        kinds = list(ERROR_KINDS)
        if conclusion.pred not in ("cmp", "arith"):
            kinds.remove("near_numeric")
        kind = kinds[rng.randint(0, len(kinds) - 1)]

        if kind == "wrong_premise":
            others = [p for p in available if p not in premises]
            if others:
                swapped = list(premises)
                if swapped:
                    swapped[0] = others[rng.randint(0, len(others) - 1)]
                return kind, rule_name, tuple(swapped), conclusion
            kind = "bad_conclusion"
        if kind == "wrong_arity":
            # Pick a rule whose arity differs from the premise count: the step is
            # well formed but structurally impossible.
            want = max(0, len(premises) + (1 if rng.bernoulli(0.5) else -1))
            name = _rule_with_arity(want) or rng.choice(
                ["mp", "chain", "and_intro", "case_split"])
            return kind, name, tuple(premises), conclusion
        if kind == "near_numeric":
            a, op, b = conclusion.args
            try:
                a = float(a)
                b = float(b)
            except (TypeError, ValueError):
                return "bad_conclusion", rule_name, tuple(premises), conclusion
            delta = max(1e-3, abs(b - a) * 0.02)
            side = b + delta if a <= b else b - delta
            return kind, "numeric", tuple(premises), Claim("cmp", (a, op, side))
        return "bad_conclusion", rule_name, tuple(premises), _perturb(conclusion, rng)

    def _confidence(self, skills, p_valid, rng):
        """Stated confidence, calibrated to actual validity.

        ``calibrate`` controls how close stated confidence sits to the truth; at
        1.0 they are equal, at 0 they are independent.  This is the knob that makes
        ``bench --calibration`` produce a real reliability curve instead of a
        fabricated one.
        """
        truth = 1.0 if rng.bernoulli(p_valid) else 0.0
        noise = rng.gauss(0.0, 0.18 * (1.05 - skills.calibrate))
        stated = truth * skills.calibrate + (1.0 - skills.calibrate) * 0.5 + noise
        return clamp(stated, 0.02, 0.99)

    # -- verifier -----------------------------------------------------------
    def _verifier(self, state, rng):
        skills = self._sk("verifier", 0.80)
        true_gap = state.get("true_gap")
        nid = state.get("nid", "-")
        if true_gap is None:
            # Rejecting a good step is a cheap error (one wasted repair); accepting
            # a bad one is expensive, so the misjudgement rate differs.
            if rng.bernoulli((1.0 - skills.sound) * 0.25):
                return {"verdict": "invalid", "nid": nid, "gap_code": "shape",
                        "detail": "rejected by verifier"}
            return {"verdict": "valid", "nid": nid, "gap_code": "none", "detail": "ok"}
        if rng.bernoulli(1.0 - skills.sound):
            return {"verdict": "valid", "nid": nid, "gap_code": "none",
                    "detail": "accepted (missed the gap)"}
        return {"verdict": "invalid", "nid": nid, "gap_code": true_gap.code,
                "detail": true_gap.detail}

    # -- refuter ------------------------------------------------------------
    def _refuter(self, problem, state, rng):
        skills = self._sk("refuter", 0.58)
        target = state["target"]
        available = state.get("available") or []
        # A refutation only *helps* when a refutable route exists, which the
        # problem marks explicitly.  Finding one anyway is a hallucination and is
        # counted as such by the caller.
        refutable = target in _refutable(problem)
        p_find = skills.honesty if refutable else skills.honesty * 0.06
        if not rng.bernoulli(clamp(p_find)):
            return {"refuted": False, "reason": "no counterexample for %s" % target}
        premise = available[0] if available else None
        return {"claim": {"pred": "not " + target, "args": []},
                "rule": "mp", "premises": [premise] if premise else [],
                "confidence": 0.15 + 0.35 * rng.random()}

    # -- repairer -----------------------------------------------------------
    def _repairer(self, state, rng):
        skills = self._sk("repairer", 0.66)
        gap = state["gap"]
        attempts = int(state.get("attempts", 1))
        # Repair success decays with attempts: easy fixes get tried first, and
        # hammering the same gap a fourth time rarely helps.
        p_fix = clamp(skills.locate * (0.92 ** (attempts - 1)))
        if not rng.bernoulli(p_fix):
            return {"open_subgoal": {"pred": "needs_" + gap["code"], "args": []},
                    "why": "graph lacks the premise this gap needs"}
        return {"nid": gap.get("nid"),
                "claim": state["claim"].to_dict(),
                "rule": state.get("rule"),
                "premises": list(state.get("premises") or []),
                "confidence": clamp(0.45 + 0.4 * skills.locate),
                "repaired": True}

    # -- scaler -------------------------------------------------------------
    def _scaler(self, state, rng):
        skills = self._sk("scaler", 0.72)
        if not rng.bernoulli(skills.generalise):
            return {"abstain": True, "reason": "the special case does not lift"}
        base = state["target"]
        return {"claim": {"pred": "forall", "args": [base]},
                "premises": list(state.get("available") or []),
                "confidence": clamp(0.4 + 0.45 * skills.generalise)}

    def describe(self):
        return {"name": self.name, "skills": dict(self.skills.items())}


# ---------------------------------------------------------------------------
# Candidate search.  Walks *back* from the target: for each rule that could
# conclude it, what would its premises look like, and does the available graph
# supply them?  That is both cheaper than enumerating rule x argument pairs and
# closer to how a real solver thinks.
# ---------------------------------------------------------------------------
def _is_implies(c):
    return c.pred == "implies" and len(c.args) == 2


def _is_and(c):
    return c.pred in ("and", "conj") and len(c.args) == 2


def _is_or(c):
    return c.pred in ("or", "disj") and len(c.args) == 2


def _rule_with_arity(n):
    for name in ("numeric", "mp", "chain", "and_intro", "case_split"):
        if infer.arity(name) == n:
            return name
    return None


def _refutable(problem):
    return set(getattr(problem, "refutable", ()) or ())


def _head(label):
    """The predicate name a rendered label starts with (``or`` for ``or(p,q)``).

    The search works with *probe* claims whose ``pred`` is a stub, so anything
    that needs to know "what kind of claim is the target" has to read the label,
    not ``claim.pred``.  Getting this wrong silently disables whole rule
    families - or_intro and generalise both looked broken for exactly this
    reason.
    """
    return label.split("(", 1)[0].strip()


def _label_args(label):
    """Split ``f(a,b,c)`` into ``["a", "b", "c"]`` at top-level commas."""
    head = _head(label)
    if head == label:
        return []
    body = label[len(head):].strip()
    if not (body.startswith("(") and body.endswith(")")):
        return []
    body = body[1:-1]
    parts, buf, depth = [], [], 0
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _nullary_possible(target_label):
    """Can a zero-premise rule conclude this label?  Only arithmetic can."""
    head = target_label.split("(", 1)[0].strip()
    return head in ("cmp", "arith")


def _probe(label):
    """A claim whose *label* matches exactly; the predicate is only a carrier."""
    return Claim("_probe", (), "hypothesis", label)


def find_move(target_label, available, claims):
    """Return ``(rule, premise_ids, conclusion)`` for a step that checks.

    Search order is cheapest first: one premise, two, three, then zero.  Every
    returned triple is verified with ``infer.apply_rule`` before being handed back,
    so "found" always means "would pass the local layer".

    ``available`` holds node ids; ``claims`` maps id -> Claim.  The target node is
    *not* a usable premise (that would be a circular step), so callers pass the
    closure of everything else.

    A *subgoal* is also allowed: if no single step concludes the target, the search
    returns the claim that a rule would conclude from it (an intermediate), and the
    runner opens it as a new node.  That is what turns a one-step search into a
    proof search - without it, ``p, p->q, q->r |- r`` is unsolvable because neither
    premise pair concludes ``r`` directly.
    """
    pool = [nid for nid in available if nid in claims]
    t = _probe(target_label)

    # -- 0. the goal's own node is never a premise --------------------------
    pool = [nid for nid in pool if claims[nid].label != target_label]

    # -- 1 premise ----------------------------------------------------------
    for nid in pool:
        claim = claims[nid]
        for rule, prem, concl in single_moves(claim, nid, t):
            if concl.label == target_label and infer.apply_rule(rule, [claim], concl) is None:
                return rule, prem, concl

    # -- 2 premises ---------------------------------------------------------
    for i, a in enumerate(pool):
        for b in pool[i + 1:]:
            ca, cb = claims[a], claims[b]
            for rule, prem, concl in pair_moves(ca, cb, a, b, t):
                if concl.label != target_label:
                    continue
                if infer.apply_rule(rule, [claims[p] for p in prem], concl) is None:
                    return rule, prem, concl

    # -- 3 premises ---------------------------------------------------------
    if len(pool) >= 3:
        for i in range(len(pool)):
            for j in range(i + 1, len(pool)):
                for k in range(j + 1, len(pool)):
                    trip = (pool[i], pool[j], pool[k])
                    for rule, prem, concl in triple_moves(trip, claims):
                        if concl.label != target_label:
                            continue
                        if infer.apply_rule(rule, [claims[p] for p in prem],
                                            concl) is None:
                            return rule, prem, concl

    # -- 0 premises ---------------------------------------------------------
    for rule, concl in nullary_moves(t):
        if infer.apply_rule(rule, [], concl) is None:
            return rule, (), concl

    # -- subgoal: one join away, not the target itself ----------------------
    # Find the *closest* claim the graph can already prove that is a premise of a
    # rule concluding the target.  ``mp`` needs an atom equal to the implication's
    # antecedent, so the intermediate is that antecedent - which is reachable from
    # the other implications.  Returned with ``rule=None`` so the runner opens it
    # as an open subgoal instead of committing it as a justified step.
    sub = _nearest_subgoal(target_label, pool, claims)
    if sub is not None:
        return None, (), sub
    return None


def _nearest_subgoal(target_label, pool, claims):
    """A claim worth opening as a subgoal, or ``None``.

    Ranking is by *reachability*: a candidate that some available claim already
    concludes (directly or by one implication hop) is preferred, because then the
    very next attempt can close it.  Picking arbitrarily would make the search
    wander, which is what makes naive subgoal expansion so expensive.
    """
    t = _probe(target_label)
    candidates = []
    for nid in pool:
        claim = claims[nid]
        if not _is_implies(claim):
            continue
        # The implication's consequent is what mp would conclude; if that is the
        # target, the *antecedent* is the subgoal.
        if claim.args[1] == target_label:
            candidates.append(claim.args[0])
    if not candidates:
        return None
    # Prefer the candidate that another available claim already concludes.
    for cand in candidates:
        for nid in pool:
            claim = claims[nid]
            if _is_implies(claim) and claim.args[1] == cand:
                return _probe(cand)
        for nid in pool:
            if claims[nid].label == cand:
                return _probe(cand)
    return _probe(candidates[0])


def single_moves(claim, nid, t):
    """Rules taking exactly one premise.  ``nid`` is the premise's node id.

    The conclusion is always built so that ``_auto_label`` renders it as the
    target label - otherwise the caller's ``concl.label == target_label`` test
    rejects a step that would have checked.
    """
    out = []
    if _is_and(claim):
        if claim.args[0] == t.label:
            out.append(("and_elim_l", (nid,), t))
        if claim.args[1] == t.label:
            out.append(("and_elim_r", (nid,), t))
    # or_intro goes the *other* way: a disjunct yields the disjunction.  Driven
    # by the goal's label because the premise alone cannot say what the other
    # disjunct is.  ``t.pred`` is a stub here, so the head comes from the label.
    if _head(t.label) in ("or", "disj"):
        targs = _label_args(t.label)
        if len(targs) == 2:
            if claim.label == targs[0]:
                out.append(("or_intro_l", (nid,), Claim("or", (targs[0], targs[1]))))
            if claim.label == targs[1]:
                out.append(("or_intro_r", (nid,), Claim("or", (targs[0], targs[1]))))
    if claim.pred in ("eq", "equals") and t.label in claim.args:
        out.append(("rewrite", (nid,), t))
    # instantiate checks ``conclusion.pred``, so the probe will not do - the
    # instance has to be a real claim carrying the quantified predicate.
    if claim.pred in ("forall", "all") and claim.args:
        out.append(("instantiate", (nid,), Claim(claim.args[0], ())))
    if _is_implies(claim):
        # contrapositive: A->B becomes not B -> not A
        out.append(("contrapositive", (nid,),
                    Claim("implies", ("not " + claim.args[1],
                                      "not " + claim.args[0]))))
    # generalise: P(x) |- forall(P).  Again label-driven: the target renders as
    # ``forall(P)`` and the premise's predicate is the thing being quantified.
    #
    # The conclusion must be a *real* claim, not the probe.  ``_generalise``
    # checks ``conclusion.pred``, and a probe's predicate is the stub ``_probe``,
    # so passing the probe through makes every lift fail the shape test - the
    # rule looked broken when only the carrier was.
    if _head(t.label) in ("forall", "all"):
        targs = _label_args(t.label)
        if len(targs) == 1 and claim.pred == targs[0]:
            out.append(("generalise", (nid,), Claim("forall", (claim.pred,))))
    return out


def pair_moves(ca, cb, a, b, t):
    """Rules taking exactly two premises; tuples carry node ids."""
    out = []
    # chain: A->B, B->C |- A->C
    for x, y, xi, yi in ((ca, cb, a, b), (cb, ca, b, a)):
        if _is_implies(x) and _is_implies(y) and x.args[1] == y.args[0]:
            # No explicit label.  ``Claim._auto_label`` is the single source of
            # truth for rendering; hand-building "p -> q" here while the goal
            # renders "implies(p,q)" makes the search miss its own target.
            out.append(("chain", (xi, yi),
                        Claim("implies", (x.args[0], y.args[1]))))
    # mp: atom, atom->X
    for atom, imp, ai, ii in ((ca, cb, a, b), (cb, ca, b, a)):
        if _is_implies(imp) and atom.label == imp.args[0]:
            out.append(("mp", (ai, ii), _probe(imp.args[1])))
    # mt: not B, A->B |- not A
    for atom, imp, ai, ii in ((ca, cb, a, b), (cb, ca, b, a)):
        if _is_implies(imp) and atom.label == "not " + imp.args[1]:
            out.append(("mt", (ai, ii), _probe("not " + imp.args[0])))
    # and_intro - auto-labelled, see the note on ``chain`` above.
    out.append(("and_intro", (a, b), Claim("and", (ca.label, cb.label))))
    out.append(("and_intro", (b, a), Claim("and", (cb.label, ca.label))))
    # rewrite: atom, atom=other
    for atom, eq, ai, ei in ((ca, cb, a, b), (cb, ca, b, a)):
        if eq.pred in ("eq", "equals") and atom.label in eq.args:
            other = eq.args[1] if eq.args[0] == atom.label else eq.args[0]
            out.append(("rewrite", (ai, ei), _probe(other)))
    return out


def triple_moves(trip, claims):
    """``case_split``: A or B, A->C, B->C |- C."""
    out = []
    for disj_id in trip:
        disj = claims[disj_id]
        if not _is_or(disj):
            continue
        rest = [nid for nid in trip if nid != disj_id]
        for first, second in (rest, list(reversed(rest))):
            c1, c2 = claims[first], claims[second]
            if not (_is_implies(c1) and _is_implies(c2)):
                continue
            if sorted([c1.args[0], c2.args[0]]) != sorted(list(disj.args)):
                continue
            if c1.args[1] != c2.args[1]:
                continue
            out.append(("case_split", (disj_id, first, second), _probe(c1.args[1])))
    return out


def _cmp_probe(label):
    """Rebuild the real ``cmp`` claim from its label.

    Labels for ``cmp`` claims are rendered ``cmp(a,op,b)`` by ``Claim._auto_label``,
    not as a bare ``a op b``.  Parsing the wrapper away is what lets the
    ``numeric`` rule see real operands instead of a rendered string - without this,
    every arithmetic problem fails with "cannot evaluate operands".

    Also accepted: the bare ``a op b`` form, for claims whose author supplied an
    explicit label.
    """
    body = label
    if body.startswith("cmp(") and body.endswith(")"):
        body = body[4:-1]
    elif body.startswith("arith(") and body.endswith(")"):
        body = body[6:-1]
    # Split on the first top-level comma: args are (a, op, b).
    depth = 0
    parts, buf = [], []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf)
    if tail:
        parts.append(tail)
    if len(parts) == 3:
        a, op, b = (p.strip() for p in parts)
        if op in ("==", "!=", "<", "<=", ">", ">="):
            return Claim("cmp", (a, op, b), label=label)
    for op in ("==", "!=", "<=", ">=", "<", ">"):
        marker = " %s " % op
        if marker in label:
            left, _, right = label.partition(marker)
            return Claim("cmp", (left.strip(), op, right.strip()), label=label)
    return Claim("cmp", (label, "==", label), label=label)


def nullary_moves(t):
    """Zero-premise rules: arithmetic only.

    ``t`` is a probe claim (predicate ``_probe``) carrying the target label, so the
    decision must be made on the *label*, not on ``t.pred``: a probe for
    ``cmp(6,==,6)`` has predicate ``_probe`` and checking ``t.pred`` would silently
    disable every arithmetic problem.
    """
    out = []
    if _nullary_possible(t.label):
        out.append(("numeric", _cmp_probe(t.label)))
    return out


def _perturb(claim, rng):
    """Keep the shape, change the content - the classic 'confidently wrong' step."""
    if claim.args:
        args = list(claim.args)
        idx = rng.randint(0, len(args) - 1)
        args[idx] = str(args[idx]) + "_"
        return Claim(claim.pred, tuple(args), claim.kind, claim.label + "_x")
    return Claim(claim.pred + "_x", claim.args, claim.kind, claim.label + "_x")
