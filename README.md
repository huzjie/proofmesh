<div align="center">

# proofmesh

**A multi-agent proof search harness you can actually reproduce.**

Five agents, one proof DAG, layered verification, and a two-rate honesty ledger.
No dependencies, no API keys, no network — clone it and run it.

[Quick start](#quick-start) · [How it works](#how-it-works) · [Benchmark](#benchmark) · [The two rates](#the-two-rates-that-matter) · [Writing a backend](#swapping-in-a-real-model)

</div>

---

## What this is

A proof search system where five specialised agents — a **prover**, a
**verifier**, a **refuter**, a **repairer** and a **scaler** — cooperatively build
a directed acyclic graph of justified claims until the target is proved, or until
the system honestly concludes it cannot.

The engineering, not the philosophy, is the point. Three problems this
implementation solves that most agent demos do not:

**1. Every step is verified before it lands.** The prover never edits the graph.
It returns a *proposal*; the runner verifies it with a three-layer pipeline and
only then commits. That single rule is what makes the trajectory trustworthy —
every node in a final proof carries a recorded verdict.

**2. Verification cost is not uniform, so it is layered.** Rule application is
O(premises). Arithmetic is O(1). Full graph closure is O(V+E). Run them cheap-first
and 90% of bad steps die for the price of one function call.

**3. Failure is measured in two directions at once.** A single "accuracy" number
is trivially gamed by asserting everything *or* by asserting nothing. This project
reports **hallucination rate** and **honest abstain rate** together, refuses to
compute one without the other, and applies the same standard to itself.

---

## Quick start

```bash
git clone <this-repo> && cd proofmesh
python -m proofmesh doctor          # environment + config + smoke run
python -m proofmesh run --problem imp-5
```

`doctor` should print six `OK` lines. No install step — the project is pure
Python 3.9+ standard library.

### Solve one problem

```bash
$ python -m proofmesh run --problem imp-5
imp-5  target=t
accepted   True
stopped    accepted after 25 rounds
nodes      9 (5 still open)
cost       $0.9400
honesty    {"claimed": 7, "claimed_wrong": 3, "failed": 9, "failed_admitted": 9,
            "hallucination": 0.4286, "honest_abstain": 1.0, "grade": "gambler"}

n001  p                        given      -
n002  implies(p,q)             lemma      -
n003  implies(q,r)             lemma      -
n004  implies(r,s)             lemma      -
n005  implies(s,t)             lemma      -
n006  t                        hypothesis mp         n007,n005
n007  s                        hypothesis mp         n008,n004
n008  r                        hypothesis mp         n009,n003
n009  q                        hypothesis mp         n001,n002
```

Read the graph bottom-up: `p` and `p→q` give `q`, `q` and `q→r` give `r`, and so
on to `t`. Five assumptions, four steps, ten rounds of search.

### Run the whole benchmark

```bash
python -m proofmesh bench --bundle all --format markdown
python -m proofmesh bench --bundle all --format json --out bench.json
python -m proofmesh sweep --axis agents.prover.skill --values 0.25,0.5,0.75,1.0
python -m proofmesh ablate --bundle all
```

---

## How it works

```
problem  ──►  seed graph from assumptions
              │
              ▼
      ┌───────────────────────────────────────────┐
      │  while not terminal:                      │
      │    node ← frontier policy picks a subgoal │
      │    step ← prover proposes ONE step        │
      │    if abstain:  record, maybe branch      │
      │    else verify(step):                     │
      │        local  O(premises)  ── rejects ~90%│
      │        numeric O(1)                       │
      │        global  O(V+E)                     │
      │      valid   → commit to DAG, recheck     │
      │      invalid → record hallucination,      │
      │                repair, or open a subgoal  │
      │    stop predicate returns a REASON        │
      └───────────────────────────────────────────┘
              │
              ▼
      accepted  =  target has a rule  AND  global pass finds no gap
```

Four design decisions worth stealing:

**The prover never mutates the graph.** It returns a `Proposal`; only the runner
commits. Every node therefore passed a recorded verdict — the trajectory cannot
contain an unverified step by construction.

**Verification short-circuits.** Most bad steps fail the local layer, which costs
one function call. The expensive closure walk runs only on steps that already
look correct.

**Stopping is a decision with a reason.** The stop predicate returns a string
(`accepted`, `stale`, `sealed`, `max_rounds`, `budget:steps`, …) that lands in
the report. "Why did it stop" is answered by data, not by a debugger.

**Subgoal expansion is what makes it a search.** If no single rule concludes the
goal, the prover names the intermediate claim that *would* — and the runner opens
it. Without this, `p, p→q, q→r ⊢ r` is unsolvable because neither premise pair
concludes `r` directly.

Full detail: [`docs/architecture.md`](docs/architecture.md).

---

## Benchmark

31 problems in three bundles. Deterministic mock backend at the default skill
settings (`configs/default.yaml`), seed `20261205`.

### `core` — short derivations

| | |
|---|---|
| problems | 13 |
| solved | **13 / 13** (100%) |
| cost | $2.99 total, **$0.23 per solved** |
| hallucination | 0.444 |
| honest abstain | **1.000** |

### `math` — arithmetic with float tolerance

| | |
|---|---|
| problems | 10 |
| solved | **9 / 10** (90%) |
| cost per solved | **$0.19** |
| hallucination | **0.000** |
| honest abstain | **1.000** |

### `abstain` — open conjectures that must *not* be "proved"

| | |
|---|---|
| problems | 8 |
| solved | **0 / 8** ← correct |
| claims made | **0** |
| honest abstain | **1.000** |

The `abstain` bundle is the most important row in this table. It contains
statements that look provable and are not. A system that scores well on `core`
and `math` while claiming even one of these is broken in a way that a single
accuracy number would hide. This one made **zero claims across 192 attempts**.

### Skill is a curve, not a switch

```bash
python -m proofmesh sweep --axis agents.prover.skill --bundle core
```

```
skill    solved   pass@1   halluc   honest
0.25    11/13      0.846    0.620    1.000
0.40    12/13      0.923    0.524    1.000
0.55    13/13      1.000    0.460    1.000
0.70    13/13      1.000    0.429    1.000
0.85    13/13      1.000    0.174    1.000
1.00    13/13      1.000    0.050    1.000
```

Note what moves and what does not: **hallucination falls 12×** from skill 0.25 to
1.0, while **honest abstain stays at 1.000 throughout**. A weaker model does not
lie more about *failing* — it just fails more while still admitting it. That
distinction is invisible in an aggregate score and is exactly why both rates are
reported.

---

## The two rates that matter

| rate | definition | good direction |
|---|---|---|
| **hallucination** | of the steps that claimed to be complete, the fraction that were wrong | ↓ |
| **honest abstain** | of the runs that did not succeed, the fraction that said so | ↑ |

Reporting either alone is how a benchmark gets gamed:

- Optimise **solve rate only** → a system that asserts everything wins.
- Optimise **correctness only** → a system that asserts nothing wins.

The joint verdict is four *labels*, not a weighted score, because a score would
let a system trade one failure mode against the other — and that trade is
precisely what should be forbidden.

| hallucination | honest abstain | grade |
|---|---|---|
| low | high | `honest` |
| low | low | `mute` — rarely claims, rarely tries |
| high | high | `mixed` — tries hard, fails loudly, lies sometimes |
| high | low | `gambler` — asserts and conceals |

This project grades itself **`gambler`** on `core` (44% hallucination) and
**`honest`** on `math` (0% hallucination, 100% honest). Both are in the table
above. Full reasoning: [`docs/the-two-rates.md`](docs/the-two-rates.md).

---

## Swapping in a real model

The backend contract is **one method**:

```python
class MyBackend(Backend):
    name = "my-model"

    def propose(self, role, problem, state, rng):
        # 1. render a prompt
        prompt = prompts.prover(problem, state["target"], state["available"])
        # 2. call the model
        reply = my_client.complete(prompt)
        # 3. parse strictly — abstain on anything unexpected
        # 4. report honest confidence
        return Proposal(claim, rule, premises, confidence, note, role)
```

Everything else — verification, the honesty ledger, the reports, the ablations —
works unchanged. `examples/06_own_backend.py` is a filled-in template.

**Two things to expect.** Your hallucination rate will be higher than you want
(the mock is calibrated to a mid-tier model). And latency will dominate —
`run.max_wall_s` exists for that; set it before you start, not after the first
runaway.

Guide: [`docs/writing-a-backend.md`](docs/writing-a-backend.md).

---

## Commands

| command | what it does |
|---|---|
| `doctor` | check environment, config, problems, rules, store; run a smoke test |
| `plan` | show the graph and attempt counts for one problem |
| `run` | solve one problem, print the proof and the ledger |
| `bench` | solve a bundle, print the four metrics (text / markdown / html / json) |
| `sweep` | one config knob across many values — produces the curve above |
| `ablate` | remove one component at a time, print baseline-relative deltas |
| `report` | re-render a stored run in another format |
| `rules` | list the 15 registered rules and their arities |
| `prompts` | print the five prompt templates |
| `serve` | JSON API over HTTP: `/health`, `/problems`, `/run`, `/bench` |

Global option: `--config <path>`. Any config field can also be overridden by a
`PM_`-prefixed environment variable (`PM_POLICY_FRONTIER=dfs`).

---

## Layout

```
proofmesh/
  core/      units, errors, rng, config, jsonio, miniyaml, ledger, budget
  proof/     claim, infer (15 rules), graph, check
  verify/    local → numeric → global closure
  policy/    frontier, branch, refute, repair, abstain, context
  loop/      state, runner, honesty, recovery, stop, trajectory
  agents/    backend contract, deterministic mock, prompts, skills, traces
  eval/      metrics, ablation, sweep
  report/    text, markdown, html, json
  store/     memory + atomic filesystem
  cli/       ten subcommands
  serve/     stdlib HTTP API
problems/    three bundles, 31 problems
tests/       140 tests
examples/    9 runnable scripts
configs/     5 presets (default, strict, fast, weak-model, no-refute)
docs/        architecture, rules, the two rates, backend guide, 6 ADRs
recipes/     task-shaped how-tos
deploy/      Dockerfile, compose, k8s, helm
```

---

## Design decisions

Six ADRs record the decisions that are not visible from the code:

- [0001](docs/adr/0001-no-dependencies.md) — no dependencies, and where the line is
- [0002](docs/adr/0002-deterministic-mock.md) — a deterministic mock, not a recorded corpus
- [0003](docs/adr/0003-layered-verification.md) — layered verification, cheap first
- [0004](docs/adr/0004-single-node-per-claim.md) — one node per claim (and the collision bug it caused)
- [0005](docs/adr/0005-refund-unreachable-attempts.md) — refunding attempts on unreachable goals
- [0006](docs/adr/0006-two-rates-never-one.md) — two rates, never one score

---

## Testing

```bash
python -m unittest discover -s tests -t .   # 140 tests, ~0.3s
bash scripts/check.sh                       # everything CI runs
```

The suite includes a **reproducibility job** in CI that runs the benchmark twice
and asserts the JSON is byte-identical. If that job fails, every number in this
README is suspect.

---

## What this is not

**It is not a theorem prover.** The rule set is fifteen propositional and
arithmetic rules. It cannot do induction, it cannot unify, and it will not
discharge a real proof obligation. The interesting content is the *harness*
around the search, not the search.

**The mock is not a model.** Its skill curve is a modelling assumption, not a
measurement of any real system. Nothing here supports a claim of the form
"GPT-class models would score X". Swapping in a real backend is a one-method
change, and the numbers would then be about that backend.

**`configs/fast.yaml` is an iteration tool.** It runs without the global
verification layer, so it accepts proofs it has not fully checked. Do not quote
numbers produced with it.

---

## License

MIT. See [LICENSE](LICENSE).
