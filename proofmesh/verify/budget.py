"""Layer 4: quota for expensive checks.

A full closure walk on a 10k-node graph is cheap once and expensive ten
thousand times.  This gate caps how many *global* audits a run may perform, and
- more importantly - records when a verdict was taken on the cheap layers only.
A report that silently downgrades verification is worse than one that says
"verified locally, global audit skipped due to quota".
"""
DEFAULT_QUOTA = 4096


class Quota(object):
    def __init__(self, quota=DEFAULT_QUOTA):
        self.quota = int(quota)
        self.used = 0
        self.skipped = 0

    def take(self):
        if self.used >= self.quota:
            self.skipped += 1
            return False
        self.used += 1
        return True

    def report(self):
        return {"quota": self.quota, "used": self.used, "skipped": self.skipped,
                "downgraded": self.skipped > 0}

    def __repr__(self):
        return "<Quota %d/%d skipped=%d>" % (self.used, self.quota, self.skipped)


def budget_gate(quota):
    """Return True when a global audit may run."""
    return quota.take()


def describe():
    return {"layer": "budget", "cost": "O(1)",
            "note": "skips are recorded, never silent"}
