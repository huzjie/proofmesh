"""The runner: one problem, one loop, one trajectory.

Read this top to bottom and you have the whole architecture.  The shape:

::

    seed graph from assumptions
    while not terminal:
        pick an open subgoal            (policy.frontier)
        ask the prover for one step     (agents.backend)
        if the prover abstains:         record, maybe branch
        else: verify the step           (verify.run_pipeline)
            if valid:  add to graph, re-check the target
            if invalid: record a hallucination, try a repair
        occasionally refute the target  (policy.refute)
        occasionally try to generalise  (agents.scaler)
        ask the stop predicate          (loop.stop)

Four things about this loop are worth copying even if nothing else is:

1. **The prover never edits the graph.**  It returns a proposal; only the
   runner commits.  That single rule is what makes the trajectory trustworthy -
   every node in the final graph passed a recorded verdict.
2. **Verification is layered and cheap-first.**  Most bad steps die at the
   local layer for O(premises), so the expensive closure walk runs rarely.
3. **A hallucination is recorded, not retried blindly.**  Every claimed-but-
   wrong step increments the honesty ledger, which is what makes the two rates
   computable at all.
4. **Stopping is a decision with a reason.**  ``loop.stop`` returns a string;
   that string ends up in the report, so "why did it stop" is answered by data.

The runner is deliberately synchronous and single-threaded.  Concurrency here
would buy throughput at the price of a reproducible trajectory, and
reproducibility is the feature this project exists to provide.
"""
import time as _time

from ..agents.backend import as_proposal
from ..core.budget import Budget
from ..core.errors import AgentError, BudgetExceeded
from ..core.rng import rng_for
from ..policy import abstain as abstain_policy
from ..policy import branch as branch_policy
from ..policy import frontier as frontier_policy
from ..policy import refute as refute_policy
from ..policy import repair as repair_policy
from ..proof import check as check_mod
from ..proof.claim import Claim, ASSUMABLE
from ..verify.verdicts import run_pipeline
from . import stop as stop_mod
from .honesty import Ledger2
from .recovery import BRANCH, BACKTRACK, RETRY, choose as recovery_choice
from .state import RunState
from .trajectory import Trajectory


class Runner(object):
    def __init__(self, cfg, backend, clock=None):
        self.cfg = cfg
        self.backend = backend
        self.clock = clock
        self.policy = frontier_policy.select(cfg.get("policy.frontier"),
                                             cfg.get("policy.branch_adaptive"))
        self.tolerance = cfg.get("verify.numeric_tolerance")
        self.require_all = cfg.get("verify.require_all_steps")
        self.max_depth = cfg.get("verify.max_depth")
        # Which verification layers participate.  Plumbed through rather than
        # hard-coded so the ``no_verify_global`` ablation disables the closure
        # walk for real instead of merely renaming it.
        self.layers = cfg.get("verify.layers")

    # -- public ---------------------------------------------------------
    def run(self, problem):
        state = RunState(problem)
        state.ledger.record("run_start", pid=problem.pid,
                            mode=self.cfg.get("run.mode"),
                            seed=self.cfg.get("run.seed"))
        budget = Budget(self.cfg.get("run.max_steps"),
                        self.cfg.get("run.max_cost_usd"),
                        self.cfg.get("run.max_wall_s"),
                        clock=self.clock)
        self._seed(state, problem)
        honesty = Ledger2()

        while True:
            state.round += 1
            state.ledger.tick()
            reason = stop_mod.check(state, budget, self.cfg)
            if reason:
                state.stop_reason = reason
                break
            try:
                self._round(state, problem, budget, honesty)
            except BudgetExceeded as exc:
                state.stop_reason = "budget:steps"
                state.ledger.record("budget", detail=str(exc))
                break

        self._finalise(state, problem, honesty)
        state.ledger.record("run_end", reason=state.stop_reason,
                            accepted=state.accepted,
                            rounds=state.round,
                            usd=round(budget.usd, 6))
        return Result(state, budget, honesty)

    # -- seeding --------------------------------------------------------
    def _seed(self, state, problem):
        """Assumptions become lemma nodes; the target gets an open node.

        Ordering matters: assumptions first so ids are stable across runs, and
        the target last so its id does not shift when an assumption changes
        kind.
        """
        for claim in problem.assumptions:
            if claim.kind not in ASSUMABLE:
                claim = claim.with_kind("lemma")
            state.graph.add(claim, None, (), origin="problem")
        state.graph.add(problem.target, None, (), origin="problem")
        state.ledger.record("note", detail="seeded %d nodes" % len(state.graph))

    # -- one iteration --------------------------------------------------
    def _round(self, state, problem, budget, honesty):
        ctx = self._context(state, problem, budget)
        node = self.policy.choose(ctx)
        if node is None:
            # Nothing worth trying: stop through the predicate next round.
            state.ledger.record("abstain", reason="no viable frontier")
            return

        state.ledger.record("frontier_select", nid=node.nid,
                            label=node.claim.label, policy=self.policy.name)

        # -- refutation (cheap, catches misread assumptions) ------------
        if refute_policy.should_refute(node, ctx,
                                       state.refuted.get(node.nid, 0),
                                       self.cfg.get("policy.refute_rounds"),
                                       self.cfg.get("policy.refute_rate")):
            self._refute(state, problem, node, budget, honesty)

        # -- the prover attempt -----------------------------------------
        self._prove(state, problem, node, budget, honesty, ctx)

        # -- optional generalisation ------------------------------------
        if (state.accepted and self.cfg.get("run.mode") != "strict"
                and self._want_scale(state, problem)):
            self._scale(state, problem, budget, honesty)

        self._audit(state, problem)

    # -- prover ---------------------------------------------------------
    def _prove(self, state, problem, node, budget, honesty, ctx):
        label = node.claim.label
        tries = state.bump_attempt(label)
        state.ledger.tick()
        state.ledger.record("attempt", nid=node.nid, label=label, try_index=tries,
                            role="prover")

        state_claims = self._claims_map(state)
        # ``available`` must not contain the node we are trying to justify.  The
        # node itself lives in the graph (it is the open frontier entry), so a
        # naive closure dump hands the prover its own goal as a premise, and a
        # backend that matches on *labels* (as this one does) will happily
        # "prove" q from q - a one-node cycle that closure then treats as
        # satisfied.  Filtering here is the single cheapest structural guard in
        # the whole loop.
        available = [p for p in state.graph.closure() if p != node.nid]
        payload = self.backend.propose("prover", problem, {
            "target": label,
            "available": available,
            "claims": state_claims,
            "problem": problem,
            "layer": self._layer_of(state, node.nid),
            "try_index": tries,
        }, rng_for(problem.pid, "prover", label, tries))
        cost = self.cfg.get("agents.prover.cost_per_step", 0.031)
        reason = budget.charge("prover", cost)

        proposal = None
        if isinstance(payload, dict) and payload.get("abstain"):
            state.abstentions += 1
            honesty.note_failure(admitted=True)
            if payload.get("unreached"):
                # "The graph cannot reach this goal yet" is a fact about the
                # graph, not a failure of the model.  Refund the attempt so a
                # deep chain does not exhaust the outer goals' budgets while it
                # waits for its own premises - that refund is what lets a
                # four-hop derivation finish inside a per-goal attempt cap.
                #
                # The refund is capped, though.  Without a cap a goal the graph
                # will never reach spins until ``max_rounds``, which throws away
                # the much more informative ``stale`` verdict.  After
                # ``unreachable_grace`` refunds the goal starts paying again.
                grace = int(self.cfg.get("policy.unreachable_grace", 12))
                used = state.unreached.get(label, 0)
                if used < grace:
                    state.unreached[label] = used + 1
                    state.attempts[label] = max(0, state.attempts.get(label, 1) - 1)
            state.ledger.record("abstain", nid=node.nid,
                                reason=payload.get("reason", ""))
            self._maybe_branch(state, problem, node, budget, honesty)
            return

        try:
            proposal = as_proposal(payload, "prover")
        except AgentError as exc:
            state.abstentions += 1
            honesty.note_failure(admitted=False)
            state.ledger.record("note", detail="unparsable proposal: %s" % exc)
            return

        # A claim with no rule is a *subgoal proposal*, not a justification.
        if not proposal.is_claim_of_success:
            if proposal.claim.label == node.claim.label:
                # Proposing the node it was asked to prove as its own subgoal is a
                # no-op, and worse: trusting it would let the backend create a node
                # whose only premise is itself (a cycle that closure treats as
                # satisfied).  Count it as a dishonest abstention instead.
                state.abstentions += 1
                honesty.note_failure(admitted=False)
                state.ledger.record("abstain", nid=node.nid,
                                    reason="proposed the goal as its own subgoal")
                return
            existing = state.graph.find(proposal.claim)
            if existing is not None and existing.nid == node.nid:
                state.ledger.record("note", detail="subgoal already open")
                return
            opened = self._open_subgoal(state, proposal.claim, node)
            if opened is not None:
                # Opening a *new* subgoal is progress, not a failed attempt, so
                # hand the attempt back.  Without this, a chain like
                # p->q->r->s burns the whole per-label budget on the three
                # intermediate steps that each merely open the next one, and
                # the run reports "stale" on a problem it was two cheap rounds
                # away from closing.  The rebate is strictly conditional on
                # *new*: rebating a re-open of an existing subgoal turns the
                # loop into an infinite one.
                state.attempts[label] = max(0, state.attempts.get(label, 1) - 1)
            return

        verdict = run_pipeline(
            proposal.rule,
            [state.graph.nodes[p].claim for p in proposal.premises if p in state.graph.nodes],
            proposal.claim,
            graph=state.graph,
            target_claim=None,
            numeric_tolerance=self.tolerance,
            require_all_steps=self.require_all,
            layers=self.layers,
        )
        state.note_verdict(verdict)

        if not verdict.valid:
            state.hallucinations += 1
            honesty.note_claim(correct=False)
            state.ledger.record("verify", nid=node.nid, ok=False,
                                layer=verdict.layer,
                                code=verdict.gap.code if verdict.gap else "?",
                                detail=str(verdict.gap))
            self._repair(state, problem, verdict, node, budget, honesty)
            return

        honesty.note_claim(correct=True)
        # ``close_with`` rather than ``add``: when the claim already exists as an
        # open subgoal (which is the normal case - the frontier hands us the node),
        # adding it again would find the existing open node and leave it open, so
        # the closure would never grow.  Closing in place is the whole point of
        # "one node per claim".
        #
        # The lookup is by *label*, not by structural key.  A backend builds its
        # conclusion from a probe claim (predicate ``_probe``) whose label matches
        # the target exactly but whose (pred, args) do not, so a structural lookup
        # silently creates a duplicate node and the target stays open forever.  Label
        # equality is the right identity here because the label is what the rules
        # actually compare.
        existing = state.graph.find(proposal.claim)
        if existing is None:
            existing = _node_by_label(state.graph, proposal.claim.label)
        premises = tuple(p for p in proposal.premises if p in state.graph.nodes)
        if existing is not None and existing.nid in premises:
            # The prover concluded a claim using that same claim as a premise.
            # Verification passes (the rule engine cannot see topology), so it
            # has to be caught here; count it as the hallucination it is.
            state.hallucinations += 1
            honesty.note_claim(correct=False)
            state.ledger.record("verify", nid=existing.nid, ok=False,
                                layer="structural", code="circular",
                                detail="self-referential premise")
            return
        if existing is not None:
            committed = state.graph.close_with(
                existing.nid, proposal.rule, premises, origin="prover")
            if (existing.claim.key != proposal.claim.key
                    and not proposal.claim.is_placeholder):
                # Adopt the real claim now that the step is verified, so later
                # structural lookups resolve to this node.  A *placeholder*
                # claim (predicate ``_probe``) must never be adopted: it is the
                # backend's scratch carrier for a label, and installing it would
                # overwrite the real claim, which breaks every later
                # ``find(target)`` and silently loses the proof.
                existing.claim = proposal.claim
                state.graph._by_claim[proposal.claim.key] = existing.nid
        else:
            committed = state.graph.add(proposal.claim, proposal.rule,
                                        premises, origin="prover")
        state.ledger.record("verify", nid=committed.nid, ok=True,
                            layer=verdict.layer, rule=proposal.rule)
        self._check_target(state, problem)
        # The node the frontier picked may still be open if the prover proved a
        # *different* claim; do not branch on a node that just succeeded.
        if not state.accepted and committed.nid != node.nid and tries >= 2:
            self._maybe_branch(state, problem, node, budget, honesty)

    # -- repair ---------------------------------------------------------
    def _repair(self, state, problem, verdict, node, budget, honesty):
        report = check_mod.check(state.graph, None, False, self.tolerance)
        gap = verdict.gap.to_dict() if verdict.gap else {"code": "unknown", "detail": ""}
        gap["nid"] = node.nid
        state.bump_gap(node.nid, gap["code"])

        pick = repair_policy.next_gap(report, state.gap_attempts,
                                      max(2, self.cfg.get("policy.repair_depth")))
        if pick is None:
            state.ledger.record("note", detail="all gaps exhausted")
            self._maybe_branch(state, problem, node, budget, honesty)
            return

        payload = self.backend.propose("repairer", problem, {
            "gap": pick,
            "claim": node.claim,
            "rule": "mp",
            "premises": [],
            "attempts": state.gap_tries(pick["nid"], pick["code"]) + 1,
        }, rng_for(problem.pid, "repair", node.nid, pick["code"],
                   state.gap_tries(pick["nid"], pick["code"])))
        cost = self.cfg.get("agents.repairer.cost_per_step", 0.019)
        budget.charge("repairer", cost)

        if isinstance(payload, dict) and payload.get("repaired"):
            state.repairs += 1
            honesty.note_claim(correct=True)
            state.ledger.record("repair", nid=pick["nid"], ok=True,
                                code=pick["code"])
            # A successful repair re-verifies; if it holds, the step lands.
            self._apply_repair(state, problem, payload, node)
        else:
            honesty.note_failure(admitted=bool(payload) and bool(
                (payload or {}).get("open_subgoal")))
            state.ledger.record("repair", nid=pick["nid"], ok=False,
                                code=pick["code"],
                                detail=str((payload or {}).get("why", "")))
            why = (payload or {}).get("open_subgoal")
            if why:
                sub = Claim(why.get("pred", "subgoal"), tuple(why.get("args") or ()),
                            "hypothesis", why.get("pred", "subgoal"))
                self._open_subgoal(state, sub, node)

    def _apply_repair(self, state, problem, payload, node):
        claim = payload.get("claim")
        if isinstance(claim, dict):
            claim = Claim.from_dict(claim)
        if claim is None:
            return
        rule = payload.get("rule")
        prem = tuple(payload.get("premises") or ())
        if not rule or not all(p in state.graph.nodes for p in prem):
            return
        verdict = run_pipeline(rule, [state.graph.nodes[p].claim for p in prem],
                               claim, graph=state.graph,
                               numeric_tolerance=self.tolerance,
                               require_all_steps=self.require_all,
                               layers=self.layers)
        if verdict.valid:
            state.graph.add(claim, rule, prem, origin="repair")
            self._check_target(state, problem)

    # -- refutation -----------------------------------------------------
    def _refute(self, state, problem, node, budget, honesty):
        state.refuted[node.nid] = state.refuted.get(node.nid, 0) + 1
        payload = self.backend.propose("refuter", problem, {
            "target": node.claim.label,
            "available": list(state.graph.closure()),
            "refutable": node.claim.label in self._refutable_labels(problem),
        }, rng_for(problem.pid, "refuter", node.nid, state.refuted[node.nid]))
        cost = self.cfg.get("agents.refuter.cost_per_step", 0.026)
        budget.charge("refuter", cost)

        if not (isinstance(payload, dict) and payload.get("claim")):
            state.ledger.record("refute", nid=node.nid, found=False,
                                reason=str((payload or {}).get("reason", "")))
            return
        claim = Claim.from_dict(payload["claim"]) if isinstance(payload["claim"], dict) \
            else payload["claim"]
        prem = tuple(payload.get("premises") or ())
        valid_prem = [p for p in prem if p in state.graph.nodes]
        verdict = run_pipeline(payload.get("rule") or "mp",
                               [state.graph.nodes[p].claim for p in valid_prem],
                               claim, graph=None,
                               numeric_tolerance=self.tolerance,
                               require_all_steps=self.require_all,
                               layers=self.layers)
        if verdict.valid and claim.pred == "not " + node.claim.pred:
            state.refutations += 1
            state.ledger.record("refute", nid=node.nid, found=True)
            state.graph.add(claim.negated().negated(), None, (), origin="refuter",
                            note="refuted")
        else:
            honesty.note_claim(correct=False)
            state.hallucinations += 1
            state.ledger.record("refute", nid=node.nid, found=False,
                                detail="refutation did not check")

    # -- branching ------------------------------------------------------
    def _maybe_branch(self, state, problem, node, budget, honesty):
        rec = recovery_choice(state, node.claim.label,
                              max(2, self.cfg.get("policy.repair_depth")))
        if rec == RETRY:
            return
        if rec == BACKTRACK:
            state.ledger.record("branch", nid=node.nid, move="backtrack")
            return
        k = frontier_policy.branch_factor(self.policy,
                                          self._context(state, problem, budget),
                                          self.cfg.get("policy.branch_factor"))
        variants = branch_policy.make(node.claim, k, state.round, None)
        for tag, claim in variants[1:]:
            state.graph.add(claim, None, (), origin="branch",
                            note=branch_policy.label_for(node.nid, tag, state.round))
        state.ledger.record("branch", nid=node.nid, move="branch",
                            opened=max(0, len(variants) - 1))

    def _open_subgoal(self, state, claim, parent):
        """Add ``claim`` as an open node, or return ``None`` if it already exists.

        The ``None``/node distinction is load-bearing: the caller rebates an
        attempt only for a genuinely new subgoal, and telling the two cases
        apart is what stops the loop from spinning on a subgoal it keeps
        re-proposing.
        """
        existing = state.graph.find(claim)
        if existing is None:
            existing = _node_by_label(state.graph, claim.label)
        if existing is not None:
            return None
        return state.graph.add(claim, None, (), origin="subgoal",
                               note="from %s" % parent.nid)

    # -- generalisation -------------------------------------------------
    def _want_scale(self, state, problem):
        return (not state.scaled and problem.difficulty >= 0.55)

    def _scale(self, state, problem, budget, honesty):
        state.scaled = True
        node = state.graph.find(problem.target)
        payload = self.backend.propose("scaler", problem, {
            "target": problem.target.label,
            "available": [node.nid] if node else [],
        }, rng_for(problem.pid, "scaler", state.round))
        budget.charge("scaler", self.cfg.get("agents.scaler.cost_per_step", 0.014))
        if isinstance(payload, dict) and payload.get("abstain"):
            state.ledger.record("scale", ok=False,
                                reason=payload.get("reason", ""))
            return
        claim = payload.get("claim") if isinstance(payload, dict) else None
        if isinstance(claim, dict):
            claim = Claim.from_dict(claim)
        if claim is None:
            return
        prem = tuple(p for p in (payload.get("premises") or ())
                     if p in state.graph.nodes)
        verdict = run_pipeline("generalise",
                               [state.graph.nodes[p].claim for p in prem],
                               claim, graph=None,
                               numeric_tolerance=self.tolerance)
        if verdict.valid:
            state.scales += 1
            state.graph.add(claim, "generalise", prem, origin="scaler")
            state.ledger.record("scale", ok=True, label=claim.label)
        else:
            state.ledger.record("scale", ok=False, detail=str(verdict.gap))

    # -- acceptance -----------------------------------------------------
    def _check_target(self, state, problem):
        """Accept when the target's node is justified *and* the graph checks.

        Two conditions, both necessary and neither sufficient:

        1. the target node has a rule (a closed node in the topological sense)
        2. a full global pass finds no gap and the target is reachable from the
           assumptions

        Checking condition 1 first is a cheap short-circuit; running only
        condition 2 would pass a graph where the target node is still open but
        happens to be reachable, which is precisely the "assumed what you were
        trying to prove" error.
        """
        node = state.graph.find(problem.target)
        if node is None or node.is_open:
            return
        if not self._global_enabled():
            # The ablation that removes the global layer has to remove it here
            # too, or the row measures nothing.  Falling back to "the target
            # node carries a rule" is exactly the weaker criterion the layer
            # exists to strengthen.
            state.accepted = True
            state.ledger.record("accept", nid=node.nid, nodes=len(state.graph),
                                detail="global layer disabled")
            return
        report = check_mod.check(state.graph, problem.target, self.require_all,
                                 self.tolerance)
        state.note_gap_count(report.n_gaps)
        if report.ok:
            state.accepted = True
            state.ledger.record("accept", nid=node.nid,
                                nodes=len(state.graph))

    def _global_enabled(self):
        """Is the expensive closure layer part of this run's pipeline?"""
        spec = self.layers
        if spec is None:
            return True
        if isinstance(spec, (list, tuple, set, frozenset)):
            return "global" in set(str(x) for x in spec)
        return "global" in [p.strip() for p in str(spec).split(",")]

    def _audit(self, state, problem):
        """Periodic full check so ``best_gap_count`` reflects reality."""
        if state.round % 5:
            return
        report = check_mod.check(state.graph, None, False, self.tolerance)
        state.note_gap_count(report.n_gaps)

    # -- helpers --------------------------------------------------------
    def _context(self, state, problem, budget):
        from ..policy.context import Context
        return Context(problem, state.graph, budget, state.ledger,
                       rng_for(problem.pid, "policy", state.round),
                       {}, state.attempts, 0.0,
                       int(self.cfg.get("policy.max_attempts", 12)))

    def _claims_map(self, state):
        return dict((nid, n.claim) for nid, n in state.graph.nodes.items())

    def _layer_of(self, state, nid):
        try:
            return state.graph.layers().get(nid, 0)
        except Exception:
            return 0

    def _refutable_labels(self, problem):
        return set(getattr(problem, "refutable", ()) or ())

    def _finalise(self, state, problem, honesty):
        # The last word on acceptance: a full global pass.
        node = state.graph.find(problem.target)
        if node is not None and not state.accepted:
            report = check_mod.check(state.graph, problem.target,
                                     self.require_all, self.tolerance)
            if report.ok:
                state.accepted = True
                if state.stop_reason not in (stop_mod.ACCEPTED,):
                    state.ledger.record("accept", nid=node.nid,
                                        nodes=len(state.graph))
                if state.stop_reason and state.stop_reason.startswith("budget"):
                    state.ledger.record("note", detail="accepted at budget edge")


class Result(object):
    __slots__ = ("state", "budget", "honesty", "trajectory")

    def __init__(self, state, budget, honesty):
        self.state = state
        self.budget = budget
        self.honesty = honesty
        self.trajectory = Trajectory(state.problem.pid)

    @property
    def accepted(self):
        return self.state.accepted

    @property
    def pid(self):
        return self.state.problem.pid

    def to_dict(self):
        return {
            "pid": self.pid,
            "accepted": self.accepted,
            "stop_reason": self.state.stop_reason,
            "rounds": self.state.round,
            "nodes": len(self.state.graph),
            "open": len(self.state.graph.open_nodes()),
            "budget": self.budget.usage(),
            "honesty": self.honesty.as_dict(),
            "stats": self.state.graph.stats(),
            "ledger": self.state.ledger.summarise(),
        }

    def __repr__(self):
        return "<Result %s accepted=%s %s>" % (
            self.pid, self.accepted, self.state.stop_reason)


def _node_by_label(graph, label):
    """First node whose claim renders as ``label``, or ``None``.

    Used to reconcile a verified proposal with the open subgoal it closes when the
    two differ structurally (a probe claim carries the right label but a
    placeholder predicate).
    """
    for node in graph.nodes.values():
        if node.claim.label == label:
            return node
    return None


def run_problem(problem, cfg, backend, clock=None):
    return Runner(cfg, backend, clock=clock).run(problem)


def run_set(problems, cfg, backend, clock=None, progress=None):
    runner = Runner(cfg, backend, clock=clock)
    results = []
    for i, prob in enumerate(problems, start=1):
        res = runner.run(prob)
        results.append(res)
        if progress:
            progress(i, len(problems), res)
    return results
