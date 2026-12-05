"""Markdown rendering, for READMEs and pull request comments.

Deliberately table-only: no badges, no shields, no emoji.  Every figure in the
output is one somebody can recompute from ``--json``, and the tables are narrow
enough to read on a phone - which is where most people actually look at a
result they did not run themselves.
"""


def _pct(x):
    return "%.1f%%" % (100.0 * x)


def _money(x):
    return "-" if x is None else "$%.4f" % x


def render_markdown(data, heading="## Benchmark"):
    out = [heading, ""]
    out.append("| | |")
    out.append("|---|---|")
    out.append("| problems | %d |" % data["n"])
    out.append("| solved | %d (%s) |" % (data["solved"], _pct(data["pass_at_1"])))
    out.append("| cost | $%.4f total, %s per solved |"
               % (data["cost_usd"], _money(data["cost_per_solved"])))
    out.append("| rounds | mean %.1f, max %d |"
               % (data["rounds_mean"], data["rounds_max"]))
    out.append("")
    out.append("### The two honesty rates")
    out.append("")
    out.append("| rate | value | meaning |")
    out.append("|---|---|---|")
    out.append("| hallucination | %.3f | of steps that claimed success, "
               "the share that were wrong |" % data["hallucination"])
    out.append("| honest abstain | %.3f | of runs that failed, the share "
               "that said so |" % data["honest_abstain"])
    out.append("")
    out.append("Grade: **%s**." % data["honesty_grade"])
    out.append("")
    out.append("### By bundle")
    out.append("")
    out.append("| bundle | n | solved | pass@1 | cost per solved |")
    out.append("|---|---:|---:|---:|---:|")
    for row in data["by_bundle"]:
        out.append("| %s | %d | %d | %s | %s |"
                   % (row["bundle"], row["n"], row["solved"],
                      _pct(row["pass_at_1"]), _money(row["cost_per_solved"])))
    out.append("")
    out.append("### By difficulty")
    out.append("")
    out.append("| band | n | solved | pass@1 |")
    out.append("|---|---:|---:|---:|")
    for row in data["by_difficulty"]:
        out.append("| %.2f-%.2f | %d | %d | %s |"
                   % (row["lo"], row["hi"], row["n"], row["solved"],
                      _pct(row["pass_at_1"])))
    return chr(10).join(out) + chr(10)
