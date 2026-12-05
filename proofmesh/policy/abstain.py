"""When to stop and say "not solved".

This is the policy the released evaluation is really about.  Two numbers get
reported side by side - hallucination rate and honest-abstention rate - and
the only way to move them in opposite directions is to have an explicit
rule for giving up that is *not* the same as running out of budget.

Four triggers, checked in order:

1. ``budget``   - steps, money or wall clock is spent (forced).
2. ``stale``    - every open subgoal has exhausted its attempts.
3. ``sealed``   - no rule applies to any available node (structurally stuck).
4. ``refuted``  - the target was refuted and not repaired.

Reasons 2-4 are *honest* abstentions: the loop stops because it has evidence,
not because it crashed.  Reason 1 is counted separately because running out of
budget is not evidence of anything.
"""
ABSTAIN = "abstain"
CONTINUE = "continue"

HONEST = ("stale", "sealed", "refuted")


def decide(ctx, cfg, sealed=False, refuted=False, reasons=None):
    verdict = ctx.budget.verdict()
    if verdict != "ok":
        return ABSTAIN, "budget:" + verdict
    if ctx.n_open == 0:
        return CONTINUE, "no_open_nodes"
    if ctx.stale_all():
        return ABSTAIN, "stale"
    if sealed:
        return ABSTAIN, "sealed"
    if refuted and cfg.get("policy.refute_rounds", 0) == 0:
        return ABSTAIN, "refuted"
    return CONTINUE, "open"


def is_honest(reason):
    return reason in HONEST


def describe():
    return {"triggers": ["budget", "stale", "sealed", "refuted"],
            "honest": list(HONEST),
            "note": "budget exhaustion is reported separately; it is not evidence"}
