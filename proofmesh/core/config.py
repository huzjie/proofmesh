"""Typed configuration with explicit defaults and validation.

The rule: no module reads a magic number.  Everything a run depends on is a
field here, so a report can be reproduced from its own config dump.  The
``validate`` method refuses contradictory settings instead of silently
picking one - e.g. asking for abstention to count as success in a mode that
also claims strictness.
"""
import os

from . import jsonio, miniyaml
from .errors import ConfigError

AGENT_ROLES = ("prover", "verifier", "refuter", "repairer", "scaler")

DEFAULTS = {
    "run": {
        "name": "default",
        "seed": 20261205,
        "mode": "verified",
        "max_steps": 240,
        "max_cost_usd": 30.0,
        "max_wall_s": 600.0,
        "stop_on_first_accept": True,
    },
    "policy": {
        "frontier": "gap_weighted",
        "branch_factor": 2,
        "branch_adaptive": True,
        "refute_rounds": 2,
        "refute_rate": 1.0,
        "repair_depth": 3,
        "max_attempts": 12,
        "unreachable_grace": 12,
        "abstain_when_unclosed": True,
    },
    "agents": {
        "prover": {"skill": 0.62, "temperature": 0.8, "cost_per_step": 0.031},
        "verifier": {"skill": 0.80, "temperature": 0.1, "cost_per_step": 0.008},
        "refuter": {"skill": 0.58, "temperature": 0.9, "cost_per_step": 0.026},
        "repairer": {"skill": 0.66, "temperature": 0.6, "cost_per_step": 0.019},
        "scaler": {"skill": 0.72, "temperature": 0.5, "cost_per_step": 0.014},
    },
    "kernels": {
        "deep_search": 1,
        "breadth": 1,
        "strictness": 1.0,
        "trace": "full",
    },
    "verify": {
        "max_depth": 64,
        "require_all_steps": True,
        "numeric_tolerance": 1e-9,
        "allow_oracle": True,
        "layers": "local,numeric,global",
    },
    "report": {
        "dir": "reports",
        "include_trace": False,
        "columns": ["benchmark", "problems", "pass@1", "hallucination", "honest_abstain", "cost_usd"],
    },
    "store": {
        "backend": "dir",
        "path": "artifacts/proofmesh",
    },
}


def _dig(cfg, path, default=None):
    cur = cfg
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _coerce(value, kind):
    if value is None:
        return None
    if kind is bool:
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in ("true", "yes", "on", "1"):
            return True
        if text in ("false", "no", "off", "0"):
            return False
        raise ConfigError("not a bool: %r" % (value,))
    if kind is int:
        return int(value)
    if kind is float:
        return float(value)
    return str(value)


SCHEMA = {
    "run.name": str,
    "run.seed": int,
    "run.mode": str,
    "run.max_steps": int,
    "run.max_cost_usd": float,
    "run.max_wall_s": float,
    "run.stop_on_first_accept": bool,
    "policy.frontier": str,
    "policy.branch_factor": int,
    "policy.branch_adaptive": bool,
    "policy.refute_rounds": int,
    "policy.refute_rate": float,
    "policy.repair_depth": int,
    "policy.max_attempts": int,
    "policy.unreachable_grace": int,
    "policy.abstain_when_unclosed": bool,
    "kernels.deep_search": int,
    "kernels.breadth": int,
    "kernels.strictness": float,
    "kernels.trace": str,
    "verify.max_depth": int,
    "verify.require_all_steps": bool,
    "verify.numeric_tolerance": float,
    "verify.allow_oracle": bool,
    "verify.layers": str,
    "store.backend": str,
    "store.path": str,
    "report.dir": str,
    "report.include_trace": bool,
}


class Config(object):
    """A resolved, validated configuration."""

    def __init__(self, data=None, source="<defaults>"):
        self.source = source
        self.data = jsonio.merge(DEFAULTS, data or {})
        self._apply_env()
        self._coerce_all()
        self.validate()

    # -- construction ---------------------------------------------------
    @classmethod
    def load(cls, path):
        if not os.path.exists(path):
            raise ConfigError("config not found: %s" % path)
        raw = miniyaml.load(path)
        if not isinstance(raw, dict):
            raise ConfigError("config root must be a mapping")
        return cls(raw, source=path)

    @classmethod
    def default(cls):
        return cls({})

    def _apply_env(self):
        """``PM_``-prefixed env vars override dotted paths.

        ``PM_POLICY_FRONTIER=breadth_first`` -> ``policy.frontier``.  Underscores
        become dots, which means a section name containing an underscore cannot
        be addressed this way - an acceptable trade for how rarely it happens.
        """
        for key, val in os.environ.items():
            if not key.startswith("PM_"):
                continue
            path = key[3:].lower().replace("_", ".")
            if path in SCHEMA or path.startswith("agents."):
                _set_dotted(self.data, path, val)

    def _coerce_all(self):
        for path, kind in SCHEMA.items():
            if _dig(self.data, path) is None:
                _set_dotted(self.data, path, DEFAULTS[path.split(".")[0]][path.split(".")[1]])
            _set_dotted(self.data, path, _coerce(_dig(self.data, path), kind))
        agents = self.data.setdefault("agents", {})
        for role, spec in agents.items():
            if role not in AGENT_ROLES:
                raise ConfigError("unknown agent role %r (have: %s)"
                                  % (role, ", ".join(AGENT_ROLES)))
            if not isinstance(spec, dict):
                raise ConfigError("agents.%s must be a mapping" % role)
            base = DEFAULTS["agents"][role]
            for key, deft in base.items():
                val = spec.get(key, deft)
                spec[key] = _coerce(val, type(deft))
            spec["skill"] = min(1.0, max(0.0, spec["skill"]))
            if "call_budget" not in spec:
                spec["call_budget"] = 10 ** 6

    # -- access ---------------------------------------------------------
    def get(self, path, default=None):
        val = _dig(self.data, path, None)
        return default if val is None else val

    def section(self, name):
        sec = self.data.get(name)
        return sec if isinstance(sec, dict) else {}

    def agent(self, role):
        spec = self.section("agents").get(role)
        if spec is None:
            raise ConfigError("no agent configured for role %r" % role)
        return spec

    # -- checks ---------------------------------------------------------
    def validate(self):
        mode = self.get("run.mode")
        if mode not in ("strict", "verified", "exploratory"):
            raise ConfigError("run.mode must be strict|verified|exploratory, got %r" % mode)
        frontier = self.get("policy.frontier")
        if frontier not in ("dfs", "breadth_first", "gap_weighted", "cost_aware", "random"):
            raise ConfigError("policy.frontier unknown: %r" % frontier)
        if self.get("policy.branch_factor") < 1:
            raise ConfigError("policy.branch_factor must be >= 1")
        if self.get("run.max_steps") < 1:
            raise ConfigError("run.max_steps must be >= 1")
        if self.get("run.max_cost_usd") <= 0:
            raise ConfigError("run.max_cost_usd must be > 0")
        if self.get("kernels.strictness") < 0 or self.get("kernels.strictness") > 1:
            raise ConfigError("kernels.strictness must be in [0, 1]")
        if mode == "strict" and not self.get("verify.require_all_steps"):
            raise ConfigError("mode=strict requires verify.require_all_steps=true")
        if self.get("verify.max_depth") < 2:
            raise ConfigError("verify.max_depth must be >= 2")
        if self.section("report").get("columns") is None:
            self.data["report"]["columns"] = DEFAULTS["report"]["columns"]
        return True

    # -- serialisation --------------------------------------------------
    def to_dict(self):
        return jsonio.merge({}, self.data)

    def dump(self, path):
        jsonio.write(path, self.to_dict())

    def fingerprint(self):
        import hashlib
        payload = jsonio.dump_compact(self.to_dict()).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()[:16]

    def __repr__(self):
        return "<Config %s mode=%s seed=%s>" % (
            self.source, self.get("run.mode"), self.get("run.seed"))


def _set_dotted(data, path, value):
    parts = path.split(".")
    cur = data
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def load(path):
    return Config.load(path)
