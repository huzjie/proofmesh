# 1. No dependencies

**Status:** accepted

## Context

The project needs YAML-ish config parsing, a deterministic PRNG, JSON I/O and a
small HTTP server.  Every one of those has a well-known library.

## Decision

Implement all four in-tree, standard library only.

## Consequences

**Good.** `git clone && python -m proofmesh doctor` works on any machine with
Python 3.8+, including an air-gapped one.  There is no lockfile to rot, no
supply-chain surface, and no "works on my machine" class of failure in the
install step.

**Bad.** `miniyaml.py` supports fewer than 40 lines of YAML and rejects anything
clever.  The PRNG is 100 lines that a mature library would do better.  Both are
documented as limited rather than pretending otherwise.

**The line we did not cross.** When the limitation actually hurt - the YAML
parser could not express nested lists and somebody needed them - the fix was to
document the restriction and use a flat structure, not to add `pyyaml`.  The
constraint is only useful if it is held.
