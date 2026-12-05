"""One function per subcommand.

Each returns an exit code and writes its own output, so the dispatcher in
``main`` stays a table lookup with no formatting logic in it.  Printed output
goes to ``sys.stdout`` directly rather than through ``print`` so that a command
can redirect itself when ``--out`` is given without the caller knowing.

The constants from ``doctor`` are load-bearing: a check has exactly three
outcomes (ok, warn, fail) and only ``fail`` changes the exit code.  Treating a
warning as a failure makes the check unusable in a pipeline, because there is
always some warning.
"""
import json
import os
import sys

from ..agents.mock import SkillBackend
from ..eval.ablation import run_ablation, summarise_ablation
from ..eval.metrics import aggregate
from ..eval.sweep import run_sweep, monotone
from ..loop.runner import Runner
from ..problems import registry
from ..proof import infer
from ..report import render
from ..store.factory import open_store


OK, WARN, FAIL = "ok", "warn", "fail"


def _emit(text, out=None):
    if out:
        with open(out, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        sys.stdout.write("wrote %s" % out)
        sys.stdout.write(chr(10))
    else:
        sys.stdout.write(text)
        if not text.endswith(chr(10)):
            sys.stdout.write(chr(10))


class _Sink(object):
    """Collect emitted lines so a multi-line command can honour ``--out``.

    ``bench`` renders one string and can write it directly, but ``sweep`` and
    ``ablate`` emit a line at a time while building tables.  Rather than
    duplicate the file logic in each, they buffer through this object: without
    ``--out`` it forwards to stdout unchanged, with ``--out`` it holds the text
    until the command is finished.  The ``--out`` path was silently ignored
    before this existed, so ``make sweep`` produced no file and no error.
    """

    def __init__(self, out=None):
        self.out = out
        self.parts = []

    def __call__(self, text=""):
        if self.out:
            self.parts.append(text)
            if not text.endswith(chr(10)):
                self.parts.append(chr(10))
        else:
            _emit(text)

    def flush(self):
        if self.out:
            _emit("".join(self.parts), self.out)


def _backend(cfg):
    """Build the mock backend from the config's per-role skill settings.

    Reading the skills out of ``cfg`` is what makes ``sweep`` and ``ablate``
    mean anything: a backend constructed with no skills falls back to the
    per-role defaults and every point on a skill curve comes out identical -
    which looks like "skill does not matter" when it actually means "the knob
    was never wired up".
    """
    skills = {}
    for role in ("prover", "verifier", "refuter", "repairer", "scaler"):
        try:
            skills[role] = float(cfg.get("agents.%s.skill" % role))
        except (TypeError, ValueError):
            continue
    return SkillBackend(skills)


# -- doctor -------------------------------------------------------------
def doctor(cfg, args):
    checks = []

    checks.append((OK, "python", "%d.%d.%d" % sys.version_info[:3]))

    try:
        cfg.validate()
        checks.append((OK, "config", cfg.source))
    except Exception as exc:                       # noqa: BLE001
        checks.append((FAIL, "config", str(exc)))

    problems = registry.load("all")
    if len(problems) >= 20:
        checks.append((OK, "problems", "%d loaded" % len(problems)))
    else:
        checks.append((WARN, "problems", "only %d loaded" % len(problems)))

    table = infer.describe()
    if table:
        checks.append((OK, "rules", "%d registered" % len(table)))
    else:
        checks.append((WARN, "rules", "rule table is empty"))

    try:
        prob = problems[0]
        res = Runner(cfg, _backend(cfg)).run(prob)
        checks.append((OK, "smoke", "%s -> %s in %d rounds"
                       % (prob.pid, res.state.stop_reason, res.state.round)))
    except Exception as exc:                       # noqa: BLE001
        checks.append((FAIL, "smoke", str(exc)))

    kind = cfg.get("store.kind", "memory")
    try:
        store = open_store(kind, cfg.get("store.root"))
        store.put("probe", {"ok": True}, rid="doctor-probe")
        store.delete("doctor-probe")
        checks.append((OK, "store", kind))
    except Exception as exc:                       # noqa: BLE001
        checks.append((FAIL, "store", str(exc)))

    if _flag(args, "--json"):
        _emit(json.dumps([{"level": l, "name": n, "detail": d}
                          for l, n, d in checks], indent=2))
    else:
        for level, name, detail in checks:
            _emit("%-4s %-8s %s" % (level.upper(), name, detail), None)
    return 1 if any(l == FAIL for l, _, _ in checks) else 0


def _flag(args, name, default=None):
    from .main import _flag as impl
    return impl(args, name, default)


def _positional(args):
    from .main import _positional as impl
    return impl(args)


# -- plan ---------------------------------------------------------------
def plan(cfg, args):
    pid = _flag(args, "--problem") or "imp-3"
    problem = registry.problem(pid)
    runner = Runner(cfg, _backend(cfg))
    res = runner.run(problem)
    rows = []
    for node in sorted(res.state.graph, key=lambda n: n.nid):
        rows.append("%-5s %-24s %-10s %-10s tries=%d open=%s"
                    % (node.nid, node.claim.label, node.claim.kind,
                       node.rule or "-",
                       res.state.attempts.get(node.claim.label, 0),
                       node.is_open))
    _emit("problem %s  target=%s  difficulty=%.2f"
          % (problem.pid, problem.target.label, problem.difficulty))
    _emit("%d nodes, stopped on %s after %d rounds"
          % (len(res.state.graph), res.state.stop_reason, res.state.round))
    _emit("")
    _emit(chr(10).join(rows))
    return 0


# -- run ----------------------------------------------------------------
def run_one(cfg, args):
    pid = _flag(args, "--problem") or "imp-3"
    problem = registry.problem(pid)
    res = Runner(cfg, _backend(cfg)).run(problem)
    if _flag(args, "--json"):
        _emit(json.dumps(res.to_dict(), indent=2))
        return 0
    _emit("%s  target=%s" % (problem.pid, problem.target.label))
    _emit("accepted   %s" % res.accepted)
    _emit("stopped    %s after %d rounds" % (res.state.stop_reason, res.state.round))
    _emit("nodes      %d (%d still open)"
          % (len(res.state.graph), len(res.state.graph.open_nodes())))
    _emit("cost       $%.4f" % res.budget.usd)
    _emit("honesty    %s" % json.dumps(res.honesty.as_dict()))
    _emit("")
    for node in sorted(res.state.graph, key=lambda n: n.nid):
        _emit("%-5s %-24s %-10s %-10s %s"
              % (node.nid, node.claim.label, node.claim.kind,
                 node.rule or "-", ",".join(node.premises)))
    if _flag(args, "--ledger"):
        _emit("")
        _emit("ledger")
        for entry in res.state.ledger.window(60):
            _emit("  %s" % (entry,))
    return 0 if res.accepted else 1


# -- bench --------------------------------------------------------------
def bench(cfg, args):
    bundle = _flag(args, "--bundle") or "all"
    fmt = _flag(args, "--format") or "text"
    out = _flag(args, "--out")
    problems = registry.load(bundle)
    backend = _backend(cfg)
    runner = Runner(cfg, backend)
    results = []
    for prob in problems:
        results.append(runner.run(prob))
    data = aggregate(results)
    kind = cfg.get("store.kind", "memory")
    if kind != "memory":
        try:
            store = open_store(kind, cfg.get("store.root"))
            store.put("bench", data)
        except Exception:                          # noqa: BLE001
            pass
    _emit(render(fmt, data), out if out and out is not True else None)
    return 0


# -- sweep --------------------------------------------------------------
def sweep(cfg, args):
    axis = _flag(args, "--axis") or "agents.prover.skill"
    raw = _flag(args, "--values") or "0.3,0.45,0.6,0.75,0.9"
    values = _parse_values(raw)
    bundle = _flag(args, "--bundle") or "core"
    out = _flag(args, "--out")
    problems = registry.load(bundle)
    result = run_sweep(axis, values, problems, cfg, _backend)
    say = _Sink(out if out and out is not True else None)
    say("sweep %s over %s" % (axis, values))
    say("%-8s %8s %8s %8s %8s"
        % ("value", "solved", "pass@1", "halluc", "honest"))
    for point in result.points:
        say("%-8s %3d/%-4d %8.3f %8.3f %8.3f"
            % (point["value"], point["solved"], point["n"],
               point["pass_at_1"], point["hallucination"],
               point["honest_abstain"]))
    say("")
    say("monotone in pass@1: %s" % monotone(result))
    say.flush()
    return 0


def _parse_values(raw):
    out = []
    for piece in str(raw).split(","):
        piece = piece.strip()
        if not piece:
            continue
        try:
            out.append(int(piece))
        except ValueError:
            out.append(float(piece))
    return out


# -- ablate -------------------------------------------------------------
def ablate(cfg, args):
    bundle = _flag(args, "--bundle") or "all"
    only = _flag(args, "--only")
    out = _flag(args, "--out")
    names = only.split(",") if isinstance(only, str) else None
    problems = registry.load(bundle)
    rows = run_ablation(problems, cfg, _backend, names=names)
    summary = summarise_ablation(rows)
    say = _Sink(out if out and out is not True else None)
    say("%-18s %8s %9s %9s %9s"
        % ("ablation", "pass@1", "delta_pp", "d_halluc", "d_honest"))
    for row in summary:
        say("%-18s %8.3f %+9.2f %+9.3f %+9.3f"
            % (row["name"], row["pass_at_1"], row["delta_pp"],
               row["delta_hallucination"], row["delta_honest"]))
    say("")
    for row in summary:
        say("  %-18s %s" % (row["name"], row["desc"]))
    say.flush()
    return 0


# -- report -------------------------------------------------------------
def report(cfg, args):
    fmt = _flag(args, "--format") or "markdown"
    kind = cfg.get("store.kind", "memory")
    store = open_store(kind, cfg.get("store.root"))
    rows = store.list(kind="bench", limit=1)
    if not rows:
        sys.stderr.write("no stored benchmark; run `proofmesh bench` first")
        sys.stderr.write(chr(10))
        return 1
    _emit(render(fmt, rows[-1].body))
    return 0


# -- rules --------------------------------------------------------------
def rules(cfg, args):
    table = infer.describe()
    if _flag(args, "--json"):
        _emit(json.dumps(table, indent=2))
        return 0
    _emit("%-16s %5s  %s" % ("rule", "arity", "doc"))
    for spec in table:
        _emit("%-16s %5s  %s" % (spec["name"], spec["arity"],
                                 (spec.get("doc") or "").strip().split(chr(10))[0]))
    return 0


# -- prompts ------------------------------------------------------------
ROLE_NAMES = ("prover", "verifier", "refuter", "repairer", "scaler")


def prompts(cfg, args):
    """Print the prompt templates, one block per role.

    The role list is spelled out here rather than imported: the prompts module
    exports one function per role and no registry, and deriving the list with
    ``dir()`` would pick up the helpers too.
    """
    from ..agents import prompts as prompt_mod
    role = _flag(args, "--role")
    rendered = prompt_mod.preview_all()
    roles = [role] if role else list(ROLE_NAMES)
    for name in roles:
        if name not in rendered:
            sys.stderr.write("no prompt for role %r" % (name,))
            sys.stderr.write(chr(10))
            return 2
        _emit("=" * 60)
        _emit(name)
        _emit("=" * 60)
        _emit(rendered[name])
        _emit("")
    return 0


# -- serve --------------------------------------------------------------
def serve(cfg, args):
    from ..serve.server import serve_forever
    host = _flag(args, "--host") or "127.0.0.1"
    port = int(_flag(args, "--port") or 8000)
    return serve_forever(cfg, host=host, port=port)
