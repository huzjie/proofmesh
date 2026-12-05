"""Hard budgets for steps, money and wall clock.

A research loop with no ceiling is a way to spend a weekend of tokens on one
problem.  This module makes the ceiling explicit and makes hitting it a
*recorded outcome* rather than an exception thrown from deep inside a loop:

* ``steps``  -- agent invocations (the thing a rate limit sees)
* ``usd``    -- money, attributed per role so a report can say where it went
* ``wall_s`` -- optional, only enforced if a clock is injected (keeps tests
  deterministic and lets you run without a clock at all)

``spend`` returns a verdict instead of raising, and ``charged`` is the only
place that mutates state, so "did we stop because of the budget" is answerable
from the budget object alone.
"""
import time

from .errors import ConfigError

EXHAUSTED = "exhausted"
OK = "ok"


class Budget(object):
    def __init__(self, max_steps=240, max_usd=30.0, max_wall_s=600.0,
                 clock=None, start=None):
        if max_steps < 1:
            raise ConfigError("max_steps must be >= 1")
        if max_usd <= 0:
            raise ConfigError("max_usd must be > 0")
        self.max_steps = int(max_steps)
        self.max_usd = float(max_usd)
        self.max_wall_s = float(max_wall_s)
        self._clock = clock
        self.steps = 0
        self.usd = 0.0
        self.by_role = {}
        self.start = start if start is not None else (
            self._clock() if self._clock else None)
        self.history = []

    # -- accounting -----------------------------------------------------
    def elapsed(self):
        if not self._clock or self.start is None:
            return 0.0
        return self._clock() - self.start

    def remaining_steps(self):
        return max(0, self.max_steps - self.steps)

    def remaining_usd(self):
        return max(0.0, self.max_usd - self.usd)

    def charge(self, role, cost, steps=1):
        """Record a spend. Returns the reason string if now exhausted."""
        cost = float(cost)
        self.steps += int(steps)
        self.usd += cost
        self.by_role[role] = round(self.by_role.get(role, 0.0) + cost, 6)
        self.history.append((self.steps, round(self.usd, 6), role))
        return self.verdict()

    def verdict(self):
        if self.steps >= self.max_steps:
            return "steps"
        if self.usd >= self.max_usd - 1e-12:
            return "usd"
        if self.max_wall_s and self._clock and self.elapsed() >= self.max_wall_s:
            return "wall"
        return OK

    def exhausted(self):
        return self.verdict() != OK

    # -- projections ----------------------------------------------------
    def project(self, per_step_usd, expected_steps):
        """Would this plan fit?  Used by the planner before it starts."""
        need = per_step_usd * expected_steps
        return {
            "need_steps": expected_steps,
            "need_usd": round(need, 4),
            "fits": expected_steps <= self.remaining_steps()
                    and need <= self.remaining_usd(),
            "step_slack": self.remaining_steps() - expected_steps,
            "usd_slack": round(self.remaining_usd() - need, 4),
        }

    def usage(self, avg_cost_per_step=None):
        out = {
            "steps": self.steps,
            "max_steps": self.max_steps,
            "step_frac": round(float(self.steps) / self.max_steps, 4),
            "usd": round(self.usd, 6),
            "max_usd": self.max_usd,
            "usd_frac": round(self.usd / self.max_usd, 6),
            "by_role": dict(self.by_role),
            "verdict": self.verdict(),
        }
        if avg_cost_per_step:
            out["steps_left_affordable"] = int(self.remaining_usd() // avg_cost_per_step)
        return out

    def to_dict(self):
        return self.usage()

    def __repr__(self):
        return "<Budget %d/%d steps %.4f/%.2f usd>" % (
            self.steps, self.max_steps, self.usd, self.max_usd)
