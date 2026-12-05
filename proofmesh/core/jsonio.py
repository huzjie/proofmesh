"""Canonical JSON read/write.

Two properties matter more than speed here: keys are sorted and no
whitespace is invented, so a proof artefact hashes the same on every
machine.  ``dumps`` is what every digest in ``store`` is computed over.
"""
import json
import os
import tempfile

from .errors import ConfigError


def dumps(obj, indent=2):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=indent,
                      separators=(",", ": ") if indent else (",", ":"))


def dump_compact(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def loads(text):
    try:
        return json.loads(text)
    except ValueError as exc:
        raise ConfigError("bad json: %s" % exc)


def read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return loads(fh.read())


def write(path, obj, indent=2):
    """Atomic write: temp file in the same dir, then rename."""
    directory = os.path.dirname(os.path.abspath(path))
    if directory and not os.path.isdir(directory):
        os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory or ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(dumps(obj, indent=indent))
            fh.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def merge(base, override):
    """Recursive dict merge, ``override`` wins."""
    out = dict(base)
    for key, val in (override or {}).items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], val)
        else:
            out[key] = val
    return out
