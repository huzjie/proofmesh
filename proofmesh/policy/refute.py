"""Adversarial refutation policy.

Refutation is cheap relative to repair and catches a class of error that
verification structurally cannot: a proof can be *locally* correct at every
step and still be wrong because an assumption was misread.  A refuter attacking
the target from the assumptions is looking for exactly that.

Two knobs:

``rounds``  how many refutation rounds per subgoal (default 2 - a third round
            almost never pays for itself)
``rate``    fraction of subgoals worth attacking.  Set to 0.0 to measure the
            loop without refutation; the bench ablation does exactly that.
"""
def should_refute(node, ctx, rounds_done, cfg_rounds=2, rate=1.0):
    if rounds_done >= cfg_rounds:
        return False
    if rate <= 0:
        return False
    if rate >= 1.0:
        return True
    return ctx.rng.random() < rate


def target_of(claim):
    """What a refuter attacks: the claim itself, negated."""
    return claim.negated()


def cost(rounds, per_round=0.026):
    return rounds * per_round


def describe():
    return {"rounds_default": 2, "rate_default": 1.0,
            "why": "catches misread assumptions that local verification passes"}
