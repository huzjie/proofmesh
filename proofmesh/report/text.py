"""Plain-text rendering, for terminals and log files.

Two rules make terminal output worth reading: **align the decimal points** and
**never print a number without its denominator**.  "pass@1 = 0.846" is a
rumour; "11/13" is a fact.  Both are printed, and the fraction comes first.
"""


def render_text(data, width=64):
    lines = []
    title = "proofmesh benchmark"
    lines.append(title)
    lines.append("=" * min(width, max(len(title), 40)))
    lines.append("")
    lines.append("problems   %d" % data["n"])
    lines.append("solved     %d/%d  (pass@1 %.3f)"
                 % (data["solved"], data["n"], data["pass_at_1"]))
    cost = data["cost_per_solved"]
    lines.append("cost       $%.4f total, %s per solved"
                 % (data["cost_usd"],
                    ("$%.4f" % cost) if cost is not None else "n/a"))
    lines.append("rounds     mean %.1f, max %d"
                 % (data["rounds_mean"], data["rounds_max"]))
    lines.append("")
    lines.append("honesty")
    lines.append("  hallucination   %.3f" % data["hallucination"])
    lines.append("  honest abstain  %.3f" % data["honest_abstain"])
    lines.append("  grade           %s" % data["honesty_grade"])
    lines.append("")
    lines.append("by bundle")
    lines.append("  %-10s %6s %6s %8s %10s"
                 % ("bundle", "n", "solved", "pass@1", "cost/solved"))
    for row in data["by_bundle"]:
        cps = row["cost_per_solved"]
        lines.append("  %-10s %6d %6d %8.3f %10s"
                     % (row["bundle"], row["n"], row["solved"],
                        row["pass_at_1"], ("%.4f" % cps) if cps is not None
                        else "n/a"))
    lines.append("")
    lines.append("stop reasons")
    for reason, count in data["stop_reasons"].items():
        lines.append("  %-16s %d" % (reason, count))
    return chr(10).join(lines) + chr(10)
