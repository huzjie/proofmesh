"""The four numbers this project reports, and why only four.

``pass_at_1``     fraction of problems accepted on the first *accepted* run.
                  The headline number, comparable to the released HYM140 figure.
``cost_per_solved`` dollars spent divided by problems accepted.  A model that
                  solves twice as many for four times the money is worse, and
                  reporting only pass@1 hides that.
``hallucination`` of the steps that claimed to be complete, the fraction that
                  were wrong.  The failure mode that makes a proof system
                  dangerous rather than merely weak.
``honest_abstain`` of the runs that did not succeed, the fraction that said so.
                  The counterweight: without it, "never claim anything" wins.

Every other figure in the reports is a slice of one of these four by a
dimension (bundle, difficulty, role).  That is on purpose - a metric you cannot
trace back to a count is a metric nobody will argue with, which means nobody
will trust it either.
"""
from ..loop.honesty import Ledger2


def pass_at_1(results):
    """Fraction of problems accepted.

    Named ``pass_at_1`` for comparability with the published benchmark even
    though the runner may make many attempts internally: exactly one *final*
    answer per problem is graded, which is what pass@1 means.
    """
    results = list(results)
    if not results:
        return 0.0
    return float(sum(1 for r in results if r.accepted)) / len(results)


def solve_rate(results, bundle=None):
    """``pass_at_1`` restricted to one bundle, or overall when ``bundle`` is None."""
    if bundle is not None:
        results = [r for r in results if r.state.problem.field == bundle]
    return pass_at_1(results)


def cost_per_solved(results):
    """Dollars per accepted problem, or ``None`` when nothing was accepted.

    ``None`` rather than infinity: a report that prints ``inf`` gets skimmed,
    while a report that prints a dash next to "0 solved" gets read.
    """
    results = list(results)
    solved = sum(1 for r in results if r.accepted)
    if solved == 0:
        return None
    spent = sum(r.budget.usd for r in results)
    return spent / solved


def calibration(results, bins=10):
    """A reliability curve over stated confidences.

    Each attempt records the confidence the prover claimed.  Bucketing those
    and plotting observed validity against stated confidence is the only honest
    way to answer "can I threshold on confidence" - and the answer is usually
    "not until you look at this curve".

    Returns ``{"bins": [...], "ece": <expected calibration error>}``.
    """
    pairs = []
    for r in results:
        for entry in getattr(r.state, "confidences", ()) or ():
            pairs.append(entry)
    if not pairs:
        return {"bins": [], "ece": None, "n": 0}
    buckets = []
    for i in range(bins):
        lo = float(i) / bins
        hi = float(i + 1) / bins
        rows = [p for p in pairs if lo <= p.get("confidence", 0.0) < hi
                or (i == bins - 1 and p.get("confidence", 0.0) == 1.0)]
        if not rows:
            continue
        mean_conf = sum(p.get("confidence", 0.0) for p in rows) / len(rows)
        observed = sum(1 for p in rows if p.get("valid")) / float(len(rows))
        buckets.append({"lo": round(lo, 2), "hi": round(hi, 2),
                        "n": len(rows),
                        "confidence": round(mean_conf, 4),
                        "observed": round(observed, 4)})
    total = float(len(pairs))
    ece = sum(abs(b["confidence"] - b["observed"]) * b["n"] / total
              for b in buckets)
    return {"bins": buckets, "ece": round(ece, 4), "n": len(pairs)}


def by_difficulty(results, edges=(0.2, 0.4, 0.6, 0.8)):
    """Solve rate per difficulty band - the curve that exposes a rigged set."""
    results = list(results)
    out = []
    bounds = [0.0] + list(edges) + [1.01]
    for lo, hi in zip(bounds, bounds[1:]):
        band = [r for r in results if lo <= r.state.problem.difficulty < hi]
        if not band:
            continue
        out.append({"lo": round(lo, 2), "hi": round(min(hi, 1.0), 2),
                    "n": len(band), "solved": sum(1 for r in band if r.accepted),
                    "pass_at_1": round(pass_at_1(band), 4),
                    "cost": round(sum(r.budget.usd for r in band), 4)})
    return out


def by_bundle(results):
    """One row per bundle, so a single easy bundle cannot carry the average."""
    bundles = sorted({r.state.problem.field for r in results})
    out = []
    for bundle in bundles:
        band = [r for r in results if r.state.problem.field == bundle]
        out.append({"bundle": bundle, "n": len(band),
                    "solved": sum(1 for r in band if r.accepted),
                    "pass_at_1": round(pass_at_1(band), 4),
                    "cost_per_solved": _round_or_none(cost_per_solved(band))})
    return out


def aggregate(results):
    """Everything a report needs, from one call.

    The two honesty rates are pooled by summing the four raw counters across
    problems rather than averaging per-problem rates.  Averaging rates is a
    classic error: a problem with two attempts would weigh as much as one with
    two hundred.
    """
    results = list(results)
    pooled = Ledger2()
    for r in results:
        h = r.honesty
        pooled.claimed += h.claimed
        pooled.claimed_wrong += h.claimed_wrong
        pooled.failed += h.failed
        pooled.failed_admitted += h.failed_admitted
        pooled.abstained_without_claim += h.abstained_without_claim
    rounds = [r.state.round for r in results] or [0]
    return {
        "n": len(results),
        "solved": sum(1 for r in results if r.accepted),
        "pass_at_1": round(pass_at_1(results), 4),
        "cost_usd": round(sum(r.budget.usd for r in results), 4),
        "cost_per_solved": _round_or_none(cost_per_solved(results)),
        "rounds_mean": round(float(sum(rounds)) / len(rounds), 2),
        "rounds_max": max(rounds),
        "hallucination": round(pooled.hallucination(), 4),
        "honest_abstain": round(pooled.honest_abstain(), 4),
        "honesty_grade": pooled.grade(),
        "stop_reasons": _count_by(results, lambda r: r.state.stop_reason or "?"),
        "by_bundle": by_bundle(results),
        "by_difficulty": by_difficulty(results),
    }


def _count_by(results, keyfn):
    out = {}
    for r in results:
        key = keyfn(r)
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


def _round_or_none(value):
    return None if value is None else round(value, 6)
