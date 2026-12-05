# Changelog

All notable changes to proofmesh are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Because proofmesh is a **measurement harness first**, a change that can move
a published number is called out explicitly under "Numbers". A refactor that
keeps every number identical is not.

## [1.0.0] — 2026-12-05

First release. The point of this version is a harness you can point at a
model and get two honest numbers out of, plus the trace needed to debug why a
number is what it is.

### Numbers

- Baseline on the bundled three-bundle set (31 problems, seed `20261205`,
  `configs/default.yaml`): `pass@1` 0.7097 overall, hallucination rate
  0.3556, honest-abstain rate 1.000, `cost_per_solved` $0.502.
- `core` reaches 13/13 at `skill >= 0.55`; hallucination rate falls
  0.620 → 0.050 across the skill sweep while honest-abstain stays flat at
  1.000.
- `abstain` scores 0/8 solved by design. That zero is the passing case: the
  correct behaviour on an unsolvable problem is to refuse, and the harness
  counts refusals in a separate column rather than folding them into
  accuracy.

### Added

- `proofmesh/proof` — claim / graph / inference core. Fifteen inference
  rules with structural checks, a DAG with cycle detection, self-reference
  rejection and topological layering.
- `proofmesh/verify` — three verification layers (local, numeric, global),
  individually skippable via `verify.layers`, so you can measure which layer
  is actually doing the rejecting.
- `proofmesh/loop` — the search loop: frontier, attempt accounting, honesty
  bookkeeping, an unreachable-refund policy, and a stop condition that
  distinguishes "done", "stuck" and "out of budget".
- `proofmesh/agents` — a backend contract plus a deterministic mock driven by
  a single `skill` knob and four named error kinds.
- `proofmesh/eval` — metrics (pass@1, hallucination, honest abstain,
  calibration, cost per solved), seven ablations, and a sweep driver.
- `proofmesh/report` — text / markdown / HTML / JSON renderers. HTML is
  self-contained: inline CSS, no JS, no network fonts.
- `proofmesh/store` — memory and filesystem record stores with atomic writes
  and corrupt-file skipping.
- `proofmesh/cli` — ten subcommands: `doctor`, `plan`, `run-one`, `bench`,
  `sweep`, `ablate`, `report`, `rules`, `prompts`, `serve`.
- `proofmesh/serve` — a small read-only HTTP surface for `/health`,
  `/problems`, `/run`, `/bench`.
- 31 problems across three bundles (`core`, `math`, `abstain`) with a
  registry that can load a named subset.
- 140 unit tests, 9 runnable examples, 5 configs, 5 prompt templates,
  4 recipes, 6 ADRs.
- CI on Python 3.9 / 3.11 / 3.12 including a reproducibility job that runs
  the bench twice and diffs the JSON.

### Known limits

- The bundled backend is a mock. It is deterministic and its numbers are
  reproducible, but they describe *the harness*, not any real model. See
  `docs/writing-a-backend.md` for the swap.
- The `no_verify_global` ablation reports a 0.00 delta on the bundled set.
  This is a real finding rather than a broken switch: global verification
  guards against wrongly *accepting* a finished proof, and the bundled
  problems contain no sample of that failure, so removing the guard costs
  nothing here. Add such a problem before reading anything into the row.
- Scaling `sweep` beyond a few hundred problems is single-process and
  serial by design; the harness is meant to be cheap to re-run, not fast.
