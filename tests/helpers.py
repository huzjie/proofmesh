"""Shared fixtures.

Every helper here exists because a test needed it twice.  Nothing in this file
imports from ``tests.*``, so a test module can use it without dragging in the
rest of the suite.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend          # noqa: E402
from proofmesh.core.config import Config                # noqa: E402
from proofmesh.loop.runner import Runner                # noqa: E402
from proofmesh.problems import registry                 # noqa: E402
from proofmesh.proof.claim import Claim                 # noqa: E402


def cfg(**overrides):
    """A default config with dotted-path overrides applied."""
    data = {}
    for path, value in overrides.items():
        node = data
        parts = path.split("__")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    return Config(data)


def backend(cfg_obj=None, **skills):
    if cfg_obj is not None:
        return SkillBackend()
    return SkillBackend(dict(skills))


def run(pid, cfg_obj=None):
    return Runner(cfg_obj or cfg(), SkillBackend()).run(registry.problem(pid))


def claim(pred, args=(), kind="given", label=None):
    return Claim(pred, args, kind, label)


def problem(pid):
    return registry.problem(pid)
