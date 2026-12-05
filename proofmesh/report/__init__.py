"""Report rendering: the same numbers, four ways.

``markdown``  for a pull request or a README.  Tables, no images.
``text``      for a terminal.  Fixed width, aligned by hand.
``html``      for a browser.  Self-contained: no CDN, no fonts, no JS.
``json``      for whatever you want to pipe it into.

All four are driven by ``eval.metrics.aggregate``, so they cannot disagree.  A
report that disagrees with its own JSON is worse than no report: it teaches
readers to distrust both.
"""
from .markdown import render_markdown
from .text import render_text
from .html import render_html
from .json_report import render_json

RENDERERS = {"markdown": render_markdown, "text": render_text,
             "html": render_html, "json": render_json}


def render(fmt, data, **kwargs):
    """Dispatch by name.  Unknown formats raise rather than falling back."""
    if fmt not in RENDERERS:
        raise KeyError("unknown report format %r (have: %s)"
                       % (fmt, ", ".join(sorted(RENDERERS))))
    return RENDERERS[fmt](data, **kwargs)


__all__ = ["render", "render_markdown", "render_text", "render_html",
           "render_json", "RENDERERS"]
