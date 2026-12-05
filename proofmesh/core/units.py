"""Human-readable formatting plus the rate/percent helpers used everywhere.

A research report is read by people, and a number like 0.264 reads far worse
than ``26.4%`` when the point is a pass rate.  Every formatter here is
deterministic (no locale) so that generated reports are byte-identical
across machines - which is what makes ``bench`` diffable in CI.
"""
from decimal import Decimal, ROUND_HALF_UP


def fmt_int(n):
    return "{:,}".format(int(n))


def fmt_float(x, nd=2):
    q = Decimal(1).scaleb(-nd)
    return str(Decimal(repr(float(x))).quantize(q, rounding=ROUND_HALF_UP))


def fmt_pct(x, nd=1):
    return fmt_float(float(x) * 100.0, nd) + "%"


def fmt_money(x, nd=2):
    return "$" + fmt_float(x, nd)


def fmt_ratio(a, b, nd=2):
    if not b:
        return "n/a"
    return fmt_float(float(a) / float(b), nd)


def safe_div(a, b, default=0.0):
    try:
        if b == 0:
            return default
        return float(a) / float(b)
    except (TypeError, ZeroDivisionError):
        return default


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)


def mean(xs):
    xs = list(xs)
    if not xs:
        return 0.0
    return sum(xs) / float(len(xs))


def std(xs):
    xs = list(xs)
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    var = sum((x - m) ** 2 for x in xs) / float(len(xs) - 1)
    return var ** 0.5


def fmt_signed(x, nd=3):
    s = fmt_float(x, nd)
    return ("+" + s) if float(x) > 0 else s
