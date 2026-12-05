# Producing a figure you can defend

## The rules

1. **One config, one file.**  Never report a number produced by flags you did
   not record.  `configs/` exists for this.

2. **Report both rates.**  A pass@1 without a hallucination rate is a claim that
   the system is good, not a measurement of what it does wrong.

3. **Report cost.**  `cost_per_solved` is in every aggregate for the same
   reason: a system that solves twice as many for five times the money is a
   different system, not a better one.

4. **Report the denominator.**  "pass@1 = 0.85" means nothing; "11 of 13" means
   something.

## The procedure

```
python -m proofmesh bench --bundle all --format markdown --out reports/bench.md
python -m proofmesh bench --bundle all --format json     --out reports/bench.json
python -m proofmesh sweep --axis agents.prover.skill --values 0.25,0.4,0.55,0.7,0.85,1.0
python -m proofmesh ablate --bundle all
```

Commit all four outputs.  When a number moves after a code change, the diff
tells you which one and by how much - which is what makes the table worth having.

## What not to do

Do not report a number from `configs/fast.yaml` as a result.  It runs without the
global verification layer, so it accepts proofs it has not fully checked.  It is
an iteration tool, and the file says so for a reason.
