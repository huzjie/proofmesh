"""A YAML subset parser, because "zero dependencies" is a promise.

Supports what the config files in this repo actually use and nothing more:

* block mappings and block sequences, arbitrarily nested by indentation
* ``- key: value`` (sequence of mappings) and plain ``- value``
* scalars: int, float, true/false/null, quoted and bare strings
* inline flow lists ``[a, b, c]`` and flow maps ``{a: 1}``
* ``#`` comments, blank lines, document start ``---``

Anything outside that raises ``ConfigError`` with the line number instead of
silently producing a half-parsed dict - which is exactly the failure mode
that makes people distrust hand-rolled parsers.
"""
import re

from .errors import ConfigError

_QUOTES = ("'", '"')
_TRUE = {"true", "yes", "on"}
_FALSE = {"false", "no", "off"}
_NULL = {"null", "~", ""}


def _strip_comment(line):
    out = []
    quote = None
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in _QUOTES:
            quote = ch
            out.append(ch)
            continue
        if ch == "#":
            break
        out.append(ch)
    return "".join(out).rstrip()


def _scalar(tok):
    tok = tok.strip()
    if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in "\"'":
        return tok[1:-1]
    low = tok.lower()
    if low in _NULL:
        return None
    if low in _TRUE:
        return True
    if low in _FALSE:
        return False
    if re.match(r"^[+-]?\d+$", tok):
        try:
            return int(tok)
        except ValueError:
            pass
    if re.match(r"^[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?$", tok):
        try:
            return float(tok)
        except ValueError:
            pass
    return tok


def _split_flow(body):
    """Split a flow-collection body on top-level commas."""
    parts, depth, buf, quote = [], 0, [], None
    for ch in body:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in _QUOTES:
            quote = ch
            buf.append(ch)
        elif ch in "[{":
            depth += 1
            buf.append(ch)
        elif ch in "]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _value(tok, lineno):
    tok = tok.strip()
    if tok.startswith("[") and tok.endswith("]"):
        return [_value(p, lineno) for p in _split_flow(tok[1:-1])]
    if tok.startswith("{") and tok.endswith("}"):
        out = {}
        for part in _split_flow(tok[1:-1]):
            if ":" not in part:
                raise ConfigError("line %d: flow map entry without ':'" % lineno)
            k, v = part.split(":", 1)
            out[_scalar(k)] = _value(v, lineno)
        return out
    return _scalar(tok)


def _tokenize(text):
    rows = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = _strip_comment(raw.replace("\t", "    "))
        if not line.strip() or line.strip() in ("---", "..."):
            continue
        indent = len(line) - len(line.lstrip(" "))
        rows.append((lineno, indent, line.strip()))
    return rows


def _parse_block(rows, pos, indent):
    if pos >= len(rows):
        return None, pos
    lineno, cur_indent, body = rows[pos]
    if cur_indent < indent:
        return None, pos
    if body.startswith("- "):
        return _parse_seq(rows, pos, cur_indent)
    if body == "-":
        return _parse_seq(rows, pos, cur_indent)
    return _parse_map(rows, pos, cur_indent)


def _parse_seq(rows, pos, indent):
    out = []
    while pos < len(rows):
        lineno, cur, body = rows[pos]
        if cur != indent or not (body == "-" or body.startswith("- ")):
            break
        rest = body[1:].strip()
        if not rest:
            pos += 1
            val, pos = _parse_block(rows, pos, indent + 1)
            out.append(val)
            continue
        if ":" in rest and not rest.startswith("[") and not rest.startswith("{"):
            # "- key: value" opens an inline mapping that continues on the
            # following lines at indent + 2.
            key, _, val = rest.partition(":")
            item = {}
            if val.strip():
                item[_scalar(key)] = _value(val, lineno)
                pos += 1
                child, pos = _parse_block(rows, pos, indent + 2)
                if isinstance(child, dict):
                    item.update(child)
            else:
                pos += 1
                child, pos = _parse_block(rows, pos, indent + 2)
                item[_scalar(key)] = child
            out.append(item)
            continue
        out.append(_value(rest, lineno))
        pos += 1
    return out, pos


def _parse_map(rows, pos, indent):
    out = {}
    while pos < len(rows):
        lineno, cur, body = rows[pos]
        if cur < indent:
            break
        if cur > indent:
            raise ConfigError("line %d: unexpected indent" % lineno)
        if body.startswith("- "):
            break
        if ":" not in body:
            raise ConfigError("line %d: expected 'key: value'" % lineno)
        key, _, val = body.partition(":")
        key = _scalar(key)
        if val.strip():
            out[key] = _value(val, lineno)
            pos += 1
        else:
            pos += 1
            child, pos = _parse_block(rows, pos, indent + 1)
            out[key] = child
    return out, pos


def loads(text):
    rows = _tokenize(text)
    if not rows:
        return {}
    value, pos = _parse_block(rows, 0, rows[0][1])
    if pos != len(rows):
        raise ConfigError("line %d: trailing content" % rows[pos][0])
    return value


def load(path):
    with open(path, "r", encoding="utf-8") as fh:
        return loads(fh.read())


def dumps(obj, indent=0):
    """Round-trip the subset above; used when writing resolved configs."""
    pad = "  " * indent
    lines = []
    if isinstance(obj, dict):
        for key in obj:
            val = obj[key]
            if isinstance(val, (dict, list)) and val:
                lines.append("%s%s:" % (pad, key))
                lines.append(dumps(val, indent + 1))
            else:
                lines.append("%s%s: %s" % (pad, key, _emit_scalar(val)))
    elif isinstance(obj, list):
        for val in obj:
            if isinstance(val, dict) and val:
                first = True
                for key in val:
                    sub = val[key]
                    prefix = "%s- " % pad if first else "%s  " % pad
                    first = False
                    if isinstance(sub, (dict, list)) and sub:
                        lines.append("%s%s:" % (prefix, key))
                        lines.append(dumps(sub, indent + 2))
                    else:
                        lines.append("%s%s: %s" % (prefix, key, _emit_scalar(sub)))
            else:
                lines.append("%s- %s" % (pad, _emit_scalar(val)))
    else:
        return pad + _emit_scalar(obj)
    return "\n".join(lines)


def _emit_scalar(val):
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return repr(val)
    text = str(val)
    if not text:
        return '""'
    if re.match(r"^[A-Za-z0-9_./+-]+$", text):
        return text
    return '"' + text.replace('"', '\\"') + '"'
