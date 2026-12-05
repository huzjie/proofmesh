# Contributing to proofmesh

proofmesh has one unusual rule that shapes everything else: **a change is
only correct if it explains what it does to the numbers.** If your patch
moves a published figure, say so and say why. If it does not move anything,
say that too — "no numeric change" is a legitimate and useful commit note.

## Ground rules

1. **No third-party runtime dependencies.** Not `numpy`, not `pyyaml`, not
   `requests`, not `pytest`. The package must import and run on a bare
   CPython 3.9+. This is recorded in `docs/adr/0001-no-dependencies.md`; if
   you think you need a dependency, the ADR is the thing to argue with.
2. **Determinism is a feature, not a nice-to-have.** Same seed, same config,
   same bytes out. The CI reproducibility job diffs two bench runs; a
   non-deterministic change will be caught there and it is not flaky — it is
   you.
3. **No `eval`.** Arithmetic in claims goes through the shunting-yard parser
   in `proofmesh/proof/infer.py`. A proof checker that calls `eval` on model
   output is not a proof checker.
4. **Failures are data.** Do not swallow exceptions to make a run look
   clean. If the harness cannot decide something, record the undecided state
   and let the report render it.

## Getting set up

```bash
git clone https://github.com/huzjie/proofmesh
cd proofmesh
python -m proofmesh doctor          # should print six OK lines
python -m unittest discover -s tests -t . -q
```

Nothing to install. If `doctor` complains, read the line it complains about
— it names the exact check that failed.

## Making a change

```bash
# 1. reproduce a baseline first, so you can diff against it
python -m proofmesh bench --config configs/default.yaml --format json \
    --out /tmp/before.json

# 2. make your change

# 3. same command, different file
python -m proofmesh bench --config configs/default.yaml --format json \
    --out /tmp/after.json

# 4. see exactly what moved
diff <(python -m json.tool /tmp/before.json) \
     <(python -m json.tool /tmp/after.json)
```

Anything in that diff needs a sentence in your commit message. "skill sweep
monotone flag flipped from true to false" is exactly the kind of sentence
we mean.

## Where things live

| You want to change | Edit |
| --- | --- |
| An inference rule | `proofmesh/proof/infer.py` + `docs/rules.md` |
| What "verified" means | `proofmesh/verify/` |
| How the search picks its next move | `proofmesh/policy/frontier.py` |
| When the loop gives up | `proofmesh/loop/stop.py` |
| What the model is asked | `proofmesh/agents/prompts.py` + `prompts/` |
| A published metric | `proofmesh/eval/metrics.py` — and expect review |
| A problem | `proofmesh/problems/bundle_*.py` + `recipes/add-a-problem.md` |

## Adding a problem

Read `recipes/add-a-problem.md` first; it walks through the shape of a
problem, what a `given`/`axiom`/`lemma` distinction means for the search, and
how to check that your new problem is *solvable* rather than merely *not
rejected*. A problem the engine can only refuse is worse than no problem.

Then run:

```bash
python scripts/new_problem.py --id my-1 --field logic
python -m proofmesh plan --problem my-1
python -m proofmesh run-one --problem my-1 --verbose
```

If `run-one` refuses on a problem you believe is provable, that is a bug in
either your problem or the rule set. Open an issue with the trace from
`run-one`, not just the verdict — `recipes/read-a-failure.md` explains what
part of the trace actually tells you which.

## Adding a backend

`docs/writing-a-backend.md` is the contract. The short version: implement
four methods, keep them pure, and do not let the backend see the ground
truth. A backend that peeks at `Problem.answer` makes every number in the
report a lie, and it will not be obvious from the output.

`examples/06_own_backend.py` is a working 40-line backend you can copy.

## Tests

Tests use `unittest` from the standard library. Run them with:

```bash
python -m unittest discover -s tests -t . -v
```

When you fix a bug, add a test that fails before your fix. When you change
behaviour deliberately, change the test *and* leave a comment saying what the
old expectation was — the comment is what stops the next person from
"fixing" it back.

## Style

- Python 3.9-compatible syntax. No `match`, no `X | Y` type unions at
  runtime, no `dict |` merge.
- Type hints where they help a reader, not everywhere. This is a harness, not
  a library with an ABI.
- Docstrings explain *why*. The code already says what.
- Line length 79. `scripts/check.sh` will tell you where you drifted.

## Commits and PRs

```
<area>: <what changed>

Why: <the reason a reader would not infer from the diff>
Numbers: <"unchanged" | the specific figure that moved and by how much>
```

PRs that touch `eval/metrics.py` or `report/` need the before/after bench
JSON pasted into the description. That is the whole review process for those
files.

## Reporting a wrong number

If you believe a published figure is wrong, open an issue with:

1. the exact command you ran,
2. the config file contents,
3. the generated `reports/bench.json`,
4. which figure you think is wrong and what you expected instead.

A wrong number in a measurement harness is the most serious kind of bug
here — worse than a crash, because a crash is visible.
