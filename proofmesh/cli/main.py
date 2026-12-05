"""Argument parsing and dispatch.

Hand-rolled rather than ``argparse`` for one reason: the subcommand surface is a
data table (``COMMANDS``), and ``argparse`` wants it expressed as interleaved
imperative code, which makes "what commands exist" a question you answer by
reading the whole file.  With a table, ``--help``, the docs and the dispatcher
all read the same list.
"""
import os
import sys

from ..core.config import Config
from ..core.errors import ConfigError, ProofMeshError

USAGE = """proofmesh - a reproducible multi-agent proof search harness

usage: proofmesh <command> [options]

commands:
%s
Run `proofmesh <command> --help` for the options of one command.
"""


def _load_config(argv):
    """Pull ``--config`` out of ``argv`` and return ``(Config, rest)``."""
    path = None
    rest = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--config", "-c") and i + 1 < len(argv):
            path = argv[i + 1]
            i += 2
            continue
        if arg.startswith("--config="):
            path = arg.split("=", 1)[1]
            i += 1
            continue
        rest.append(arg)
        i += 1
    if path:
        return Config.load(path), rest
    return Config.default(), rest


def _flag(args, name, default=None):
    """Read ``--name value`` or ``--name=value`` or a bare switch."""
    for i, arg in enumerate(args):
        if arg == name:
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                return args[i + 1]
            return True
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
    return default


def _positional(args):
    return [a for a in args if not a.startswith("-")]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        names = sorted(COMMANDS)
        width = max(len(n) for n in names)
        rows = ["  %-*s  %s" % (width, n, COMMANDS[n]["help"]) for n in names]
        sys.stdout.write(USAGE % chr(10).join(rows))
        return 0
    command = argv[0]
    if command not in COMMANDS:
        sys.stderr.write("unknown command %r" % (command,))
        sys.stderr.write(chr(10))
        sys.stderr.write(USAGE % "")
        return 2
    if "--help" in argv[1:] or "-h" in argv[1:]:
        spec = COMMANDS[command]
        sys.stdout.write("proofmesh %s - %s" % (command, spec["help"]))
        sys.stdout.write(chr(10) + chr(10))
        sys.stdout.write("options: " + (", ".join(spec["options"]) or "none"))
        sys.stdout.write(chr(10))
        return 0
    try:
        cfg, rest = _load_config(argv[1:])
        return COMMANDS[command]["run"](cfg, rest) or 0
    except ConfigError as exc:
        sys.stderr.write("config error: %s" % exc)
        sys.stderr.write(chr(10))
        return 2
    except ProofMeshError as exc:
        sys.stderr.write("error: %s" % exc)
        sys.stderr.write(chr(10))
        return 1


def _register():
    from . import commands
    return {
        "doctor": {"help": "check the environment and the config",
                   "options": ["--config", "--json"],
                   "run": commands.doctor},
        "plan": {"help": "show the frontier's ordering for one problem",
                 "options": ["--config", "--problem"],
                 "run": commands.plan},
        "run": {"help": "solve one problem and print the trajectory",
                "options": ["--config", "--problem", "--ledger", "--json"],
                "run": commands.run_one},
        "bench": {"help": "solve a bundle and print the four metrics",
                  "options": ["--config", "--bundle", "--format", "--out"],
                  "run": commands.bench},
        "sweep": {"help": "one config knob across many values",
                  "options": ["--config", "--axis", "--values", "--bundle"],
                  "run": commands.sweep},
        "ablate": {"help": "remove one component at a time",
                   "options": ["--config", "--bundle", "--only"],
                   "run": commands.ablate},
        "report": {"help": "re-render a stored run",
                   "options": ["--config", "--store", "--format"],
                   "run": commands.report},
        "rules": {"help": "list the rule set the engine accepts",
                  "options": ["--json"],
                  "run": commands.rules},
        "prompts": {"help": "print the prompt templates",
                    "options": ["--role"],
                    "run": commands.prompts},
        "serve": {"help": "expose the operations over HTTP",
                  "options": ["--config", "--host", "--port"],
                  "run": commands.serve},
    }


COMMANDS = _register()
