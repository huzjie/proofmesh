"""proofmesh - a proof-graph runtime for multi-agent mathematical research.

Built around the shape of the Dec-2026 open release pattern (a reasoning
model, an agent collective layered on top of it, and the raw chain-of-thought
traces published next to them).  That release answered three questions badly
for anybody who has to build the same thing: how does the collective know a
proof is done, how does it know a proof is wrong without a human reading it,
and how does it stay honest when it fails.

This package answers those three as code:

1. ``graph``     -- a proof is a DAG of nodes, each node is a claim plus an
                    explicit justification, and every inference step is
                    checked against a fixed rule set.  A proof is accepted
                    only when the DAG is closed *and* every step checks.
2. ``agents``    -- prover / verifier / refuter / repairer / scaler slots,
                    all driven by one deterministic mock backend with a
                    single ``skill`` knob, so a run is reproducible.
3. ``loop``      -- the control plane: frontier selection, adaptive
                    branching, adversarial refutation, repair from a located
                    gap, and an honest-abstention ledger.

There is no LLM, no network, no GPU and no third-party dependency.  Every
number in the docs can be regenerated with ``python -m proofmesh bench``.
"""

__version__ = "1.0.0"
__all__ = ["__version__"]
