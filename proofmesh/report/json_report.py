"""JSON rendering - the one format that is not for humans.

Kept in ``report`` anyway so that ``--format json`` goes through exactly the
same aggregation path as the pretty formats.  The moment JSON gets its own
code path is the moment the README table and the machine-readable output start
to disagree, and that disagreement is always discovered by someone who trusted
the wrong one.
"""
import json


def render_json(data, indent=2):
    return json.dumps(data, indent=indent, sort_keys=True, ensure_ascii=False)
