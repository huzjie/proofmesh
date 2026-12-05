"""CLI: every subcommand runs, exits with a documented code, and prints data.

These are smoke tests on purpose.  The interesting behaviour lives behind the
commands and is covered by the module tests; what is checked here is that the
plumbing - argument parsing, config loading, output routing - does not break,
because that is the failure a user actually sees first.
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.cli.main import main


def call(*argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(list(argv))
    return code, buf.getvalue()


class TestHelp(unittest.TestCase):
    def test_no_args_prints_usage(self):
        code, out = call()
        self.assertEqual(code, 0)
        self.assertIn("usage:", out)

    def test_every_command_listed(self):
        _, out = call("--help")
        for name in ("doctor", "plan", "run", "bench", "sweep",
                     "ablate", "report", "rules", "prompts"):
            self.assertIn(name, out)

    def test_unknown_command_fails(self):
        code, _ = call("nope")
        self.assertEqual(code, 2)


class TestSubcommands(unittest.TestCase):
    def test_doctor(self):
        code, out = call("doctor")
        self.assertEqual(code, 0)
        self.assertIn("python", out)

    def test_rules(self):
        code, out = call("rules")
        self.assertEqual(code, 0)
        self.assertIn("mp", out)

    def test_prompts(self):
        code, out = call("prompts")
        self.assertEqual(code, 0)
        self.assertGreater(len(out), 100)

    def test_run_accepted(self):
        code, out = call("run", "--problem", "imp-2")
        self.assertEqual(code, 0)
        self.assertIn("accepted", out)

    def test_run_rejected_exit_code(self):
        code, _ = call("run", "--problem", "abs-1")
        self.assertEqual(code, 1)

    def test_bench_text(self):
        code, out = call("bench", "--bundle", "core")
        self.assertEqual(code, 0)
        self.assertIn("pass@1", out)

    def test_bench_markdown(self):
        _, out = call("bench", "--bundle", "core", "--format", "markdown")
        self.assertIn("| problems |", out)

    def test_bench_json(self):
        import json
        _, out = call("bench", "--bundle", "core", "--format", "json")
        data = json.loads(out)
        self.assertIn("pass_at_1", data)

    def test_plan(self):
        code, out = call("plan", "--problem", "imp-2")
        self.assertEqual(code, 0)
        self.assertIn("nodes", out)


class TestOutputRouting(unittest.TestCase):
    def test_out_flag_writes_file(self):
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "report.md")
        code, _ = call("bench", "--bundle", "core",
                       "--format", "markdown", "--out", path)
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(path))
        with open(path, encoding="utf-8") as fh:
            self.assertIn("pass@1", fh.read())


if __name__ == "__main__":
    unittest.main()
