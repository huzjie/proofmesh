"""Plugging in a real model.

The backend contract is one method: ``propose(role, problem, state, rng)``
returns either a ``Proposal`` or a dict.  That is the entire surface a model has
to satisfy, which is why swapping the deterministic mock for a language model is
a fifty-line change rather than a rewrite.

This example ships a template you fill in.  It does **not** call a network - an
example that phones home is an example nobody runs in CI.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.backend import Backend, Proposal
from proofmesh.core.config import Config
from proofmesh.loop.runner import Runner
from proofmesh.proof.claim import Claim
from proofmesh.problems.registry import problem


class TemplateBackend(Backend):
    """Skeleton for a model-backed prover.

    The four things a real implementation has to do, in order:

    1. Render a prompt from ``state`` (``proofmesh.agents.prompts`` has the
       templates; they are four-section by design: role, state, contract,
       refusal).
    2. Call the model.
    3. Parse the reply into ``(conclusion, rule, premises)``.  Parsing is where
       real systems break, so parse strictly and return an abstention on
       anything unexpected rather than a guess.
    4. Return a ``Proposal`` with a confidence.  The confidence is what makes
       the calibration curve meaningful - a constant 0.9 is a lie the report
       will expose.
    """

    name = "template"

    def propose(self, role, problem, state, rng):
        target = state.get("target")
        if role != "prover":
            return {"abstain": True, "reason": "template handles prover only"}

        # >>> your model call goes here <<<
        # prompt = prompts.prover(problem, target, state.get("available") or [])
        # reply = your_client.complete(prompt)
        # conclusion, rule, premises = parse(reply)

        # This template always declines, which is the honest default: an
        # unimplemented backend that guesses turns every evaluation into noise.
        return {"abstain": True,
                "reason": "template backend: no model wired up for %s" % target}


def main():
    cfg = Config({"run": {"max_steps": 12}})
    res = Runner(cfg, TemplateBackend()).run(problem("imp-2"))
    print("accepted   %s (expected False - the template declines)" % res.accepted)
    print("stopped    %s" % res.state.stop_reason)
    print("abstained  %d" % res.state.abstentions)
    print()
    print("Replace the marked block with a real call and this becomes a real")
    print("backend. Everything else - verification, honesty accounting, the")
    print("report - works unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
