"""Config: defaults, coercion, env override, validation.

The env-override test is the one that catches a real class of bug: a CI run
silently picking up a developer's shell export and reporting different numbers
than the README.
"""
import os
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.core.config import Config, DEFAULTS
from proofmesh.core.errors import ConfigError


class TestDefaults(unittest.TestCase):
    def test_default_loads(self):
        cfg_obj = Config.default()
        self.assertEqual(cfg_obj.get("run.mode"), "verified")

    def test_fingerprint_is_stable(self):
        self.assertEqual(Config.default().fingerprint(),
                         Config.default().fingerprint())

    def test_fingerprint_changes_with_data(self):
        a = Config.default().fingerprint()
        b = Config({"run": {"mode": "strict"}}).fingerprint()
        self.assertNotEqual(a, b)

    def test_all_schema_paths_resolve(self):
        cfg_obj = Config.default()
        from proofmesh.core.config import SCHEMA
        for path in SCHEMA:
            self.assertIsNotNone(cfg_obj.get(path), path)


class TestCoercion(unittest.TestCase):
    def test_string_to_int(self):
        self.assertEqual(Config({"run": {"max_steps": "77"}}).get("run.max_steps"), 77)

    def test_string_to_float(self):
        value = Config({"verify": {"numeric_tolerance": "0.001"}}).get(
            "verify.numeric_tolerance")
        self.assertAlmostEqual(value, 0.001)

    def test_string_to_bool(self):
        self.assertTrue(Config({"run": {"stop_on_first_accept": "true"}}).get(
            "run.stop_on_first_accept"))

    def test_skill_is_clamped(self):
        cfg_obj = Config({"agents": {"prover": {"skill": 1.7}}})
        self.assertEqual(cfg_obj.get("agents.prover.skill"), 1.0)


class TestValidation(unittest.TestCase):
    def test_bad_mode_rejected(self):
        with self.assertRaises(ConfigError):
            Config({"run": {"mode": "whatever"}})

    def test_unknown_agent_role_rejected(self):
        with self.assertRaises(ConfigError):
            Config({"agents": {"wizard": {"skill": 0.5}}})

    def test_zero_steps_rejected(self):
        with self.assertRaises(ConfigError):
            Config({"run": {"max_steps": 0}})


class TestEnvOverride(unittest.TestCase):
    def test_pm_prefix_addresses_dotted_path(self):
        os.environ["PM_POLICY_FRONTIER"] = "dfs"
        try:
            self.assertEqual(Config.default().get("policy.frontier"), "dfs")
        finally:
            del os.environ["PM_POLICY_FRONTIER"]

    def test_unrelated_env_ignored(self):
        os.environ["NOT_A_PROOFMESH_VAR"] = "1"
        try:
            self.assertEqual(Config.default().get("policy.frontier"),
                             DEFAULTS["policy"]["frontier"])
        finally:
            del os.environ["NOT_A_PROOFMESH_VAR"]


if __name__ == "__main__":
    unittest.main()
