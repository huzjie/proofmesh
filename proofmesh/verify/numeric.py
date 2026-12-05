"""Layer 2: arithmetic at an explicit tolerance.

Nobody who has debugged ``0.1 + 0.2 != 0.3`` believes a proof checker that
compares floats with ``==``.  The tolerance is a *config value* and it is
reported alongside every arithmetic verdict, because "valid" means different
things at 1e-9 and 1e-3 and the reader deserves to know which.

Operands may be arithmetic *expressions* (``"0.1 + 0.2"``), evaluated with a
tiny shunting-yard parser rather than ``eval`` - a proof file is untrusted
input and must never reach the interpreter.
"""
import re

from ..proof.infer import Gap

_TOKEN = re.compile(r"\s*(\d+\.?\d*(?:[eE][+-]?\d+)?|[-+*/()^%])")
_PREC = {"+": 1, "-": 1, "*": 2, "/": 2, "%": 2, "^": 3}

SAFE_OPS = ("<", "<=", ">", ">=", "==", "!=")


def parse(tokens):
    """Shunting-yard -> RPN.  Raises ValueError on anything unexpected."""
    out, ops = [], []
    for tok in tokens:
        if tok is None:
            continue
        if _is_number(tok):
            out.append(float(tok))
        elif tok in _PREC:
            while ops and ops[-1] in _PREC and _PREC[ops[-1]] >= _PREC[tok]:
                out.append(ops.pop())
            ops.append(tok)
        elif tok == "(":
            ops.append(tok)
        elif tok == ")":
            while ops and ops[-1] != "(":
                out.append(ops.pop())
            if not ops:
                raise ValueError("unbalanced parenthesis")
            ops.pop()
        else:
            raise ValueError("unexpected token %r" % (tok,))
    while ops:
        top = ops.pop()
        if top == "(":
            raise ValueError("unbalanced parenthesis")
        out.append(top)
    return out


def _is_number(tok):
    try:
        float(tok)
        return True
    except (TypeError, ValueError):
        return False


def evaluate_rpn(rpn):
    stack = []
    for tok in rpn:
        if isinstance(tok, float):
            stack.append(tok)
            continue
        if len(stack) < 2:
            raise ValueError("missing operand for %r" % tok)
        b = stack.pop()
        a = stack.pop()
        if tok == "+":
            stack.append(a + b)
        elif tok == "-":
            stack.append(a - b)
        elif tok == "*":
            stack.append(a * b)
        elif tok == "/":
            if b == 0:
                raise ValueError("division by zero")
            stack.append(a / b)
        elif tok == "%":
            stack.append(a % b)
        elif tok == "^":
            stack.append(a ** b)
        else:
            raise ValueError("unknown operator %r" % tok)
    if len(stack) != 1:
        raise ValueError("expression did not reduce to one value")
    return stack[0]


def value_of(text):
    """Evaluate an operand that may be a number or a small expression."""
    if isinstance(text, (int, float)):
        return float(text)
    text = str(text)
    if _is_number(text):
        return float(text)
    tokens = []
    pos = 0
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if not match:
            raise ValueError("cannot parse %r at %d" % (text, pos))
        tokens.append(match.group(1))
        pos = match.end()
    return evaluate_rpn(parse(tokens))


def numeric_check(conclusion, tol=1e-9):
    """Verify a ``cmp`` claim's operands at ``tol``."""
    if conclusion.pred not in ("cmp", "arith"):
        return None
    if len(conclusion.args) != 3:
        return Gap("shape", "cmp needs (a, op, b)", None)
    a_text, op, b_text = conclusion.args
    if op not in SAFE_OPS:
        return Gap("shape", "unknown comparison %r" % (op,), None)
    try:
        a = value_of(a_text)
        b = value_of(b_text)
    except ValueError as exc:
        return Gap("shape", "cannot evaluate: %s" % exc, None)
    if op == "==":
        ok = abs(a - b) <= tol
    elif op == "!=":
        ok = abs(a - b) > tol
    elif op == "<":
        ok = a < b
    elif op == "<=":
        ok = a <= b + tol
    elif op == ">":
        ok = a > b
    else:
        ok = a + tol >= b
    if ok:
        return None
    return Gap("numeric_false", "%r %s %r fails at tol %g" % (a, op, b, tol), None)


def relaxed_gap(conclusion, tol):
    """Report what a looser tolerance would have said - for the report."""
    gap = numeric_check(conclusion, tol)
    return gap is None


def describe():
    return {"layer": "numeric", "cost": "O(1)",
            "operators": list(SAFE_OPS),
            "note": "expressions parsed by shunting-yard, never eval()"}
