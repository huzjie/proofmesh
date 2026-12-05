"""Single-file HTML, no external resources.

The constraint is that the file must render correctly when opened from a USB
stick on an air-gapped machine.  So: no CDN, no web fonts, no JavaScript, and
inline CSS only.  Charts are drawn as CSS bars rather than with a plotting
library, which is less pretty but survives being emailed.

Colour follows the Chinese market convention used across this project's
reports: higher is red, lower is green - the opposite of the Western default.
"""

_STYLE = """
body{font:14px/1.55 -apple-system,"Segoe UI",Roboto,"Microsoft YaHei",sans-serif;
     color:#1a1a1a;background:#fff;margin:0;padding:32px;max-width:920px}
h1{font-size:22px;margin:0 0 4px}
h2{font-size:15px;margin:28px 0 10px;color:#555;font-weight:600;
   text-transform:uppercase;letter-spacing:.06em}
table{border-collapse:collapse;width:100%;margin:8px 0 4px}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid #e8e8e8}
th{font-weight:600;color:#666;font-size:12px;text-transform:uppercase;
   letter-spacing:.04em}
td.num{text-align:right;font-variant-numeric:tabular-nums}
.kpi{display:flex;gap:28px;margin:18px 0 6px;flex-wrap:wrap}
.kpi div{min-width:120px}
.kpi .v{font-size:26px;font-weight:600;line-height:1.1}
.kpi .k{font-size:11px;color:#888;text-transform:uppercase;
        letter-spacing:.06em}
.bar{height:8px;background:#eee;position:relative;border-radius:2px}
.bar i{position:absolute;left:0;top:0;bottom:0;background:#E60012;
       border-radius:2px}
.muted{color:#999;font-size:12px}
"""


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def render_html(data, title="proofmesh benchmark"):
    p = []
    p.append("<!DOCTYPE html>")
    p.append('<html lang="en"><head><meta charset="utf-8">')
    p.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    p.append("<title>%s</title>" % _esc(title))
    p.append("<style>%s</style></head><body>" % _STYLE)
    p.append("<h1>%s</h1>" % _esc(title))
    p.append('<p class="muted">%d problems &middot; %d solved &middot; '
             '$%.4f spent</p>' % (data["n"], data["solved"], data["cost_usd"]))

    p.append('<div class="kpi">')
    p.append('<div><div class="v">%.1f%%</div><div class="k">pass@1</div></div>'
             % (100.0 * data["pass_at_1"]))
    p.append('<div><div class="v">%.3f</div><div class="k">hallucination</div></div>'
             % data["hallucination"])
    p.append('<div><div class="v">%.3f</div><div class="k">honest abstain</div></div>'
             % data["honest_abstain"])
    cps = data["cost_per_solved"]
    p.append('<div><div class="v">%s</div><div class="k">cost / solved</div></div>'
             % ("-" if cps is None else "$%.4f" % cps))
    p.append("</div>")

    p.append("<h2>By bundle</h2>")
    p.append("<table><tr><th>bundle</th><th>n</th><th>solved</th>"
             "<th>pass@1</th><th>cost/solved</th></tr>")
    for row in data["by_bundle"]:
        pct = 100.0 * row["pass_at_1"]
        cps = row["cost_per_solved"]
        p.append('<tr><td>%s</td><td class="num">%d</td>'
                 '<td class="num">%d</td><td class="num">%.1f%%'
                 '<div class="bar"><i style="width:%.0f%%"></i></div></td>'
                 '<td class="num">%s</td></tr>'
                 % (_esc(row["bundle"]), row["n"], row["solved"], pct, pct,
                    "-" if cps is None else "$%.4f" % cps))
    p.append("</table>")

    p.append("<h2>By difficulty</h2>")
    p.append("<table><tr><th>band</th><th>n</th><th>solved</th>"
             "<th>pass@1</th></tr>")
    for row in data["by_difficulty"]:
        pct = 100.0 * row["pass_at_1"]
        p.append('<tr><td>%.2f-%.2f</td><td class="num">%d</td>'
                 '<td class="num">%d</td><td class="num">%.1f%%</td></tr>'
                 % (row["lo"], row["hi"], row["n"], row["solved"], pct))
    p.append("</table>")

    p.append("<h2>Stop reasons</h2><table>")
    for reason, count in data["stop_reasons"].items():
        p.append('<tr><td>%s</td><td class="num">%d</td></tr>'
                 % (_esc(reason), count))
    p.append("</table>")
    p.append('<p class="muted">Grade: %s. Every figure above is recomputable '
             "from the JSON output of the same run.</p>" % _esc(data["honesty_grade"]))
    p.append("</body></html>")
    return chr(10).join(p)
