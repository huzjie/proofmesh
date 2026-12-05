"""Proof objects: claims, justifications, the DAG, and the checker.

The layering is deliberate and worth copying:

* ``claim``  -- what is being asserted, and whether it is a hypothesis (open)
  or a statement the run is allowed to use (given / lemma / axiom).
* ``infer``  -- the rule set.  A rule is a named function with declared arity
  and preconditions; applying it produces a step that *can be checked*.
* ``graph``  -- the DAG.  Nothing about rules; only topology, cycles, and
  reachability, so it can be reused for any formal system.
* ``check``  -- the checker.  Walks the DAG and returns located gaps, never
  a boolean, because "false" is useless to a repairer and "false because
  step 7 used modus ponens on a non-implication" is actionable.
"""
