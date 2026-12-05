"""The read-only view a policy gets.

Policies must not mutate the graph or the budget - they only decide.  The
``Context`` enforces that by exposing copies and totals, not handles.  The
one exception is ``rng``, which is explicitly shared so a decision can be
random but still reproducible from the seed.
"""


class Context(object):
    __slots__ = ("problem", "graph", "budget", "ledger", "rng", "stats",
                 "attempts", "started_usd", "max_attempts")

    def __init__(self, problem, graph, budget, ledger, rng, stats,
                 attempts, started_usd=0.0, max_attempts=12):
        self.problem = problem
        self.graph = graph
        self.budget = budget
        self.ledger = ledger
        self.rng = rng
        self.stats = stats
        self.attempts = attempts
        self.started_usd = started_usd
        self.max_attempts = max_attempts

    @property
    def open_nodes(self):
        """Open *and* actionable.

        Assumptions are open in the topological sense - they carry no rule -
        but there is nothing to prove about them, so they must never enter the
        candidate set.  Leaving them in made every run spend its first handful
        of attempts trying to justify ``p``, ``implies(p,q)`` and friends,
        which is where most of the wasted budget in an early prototype goes.
        """
        return [n for n in self.graph.open_nodes()
                if not n.claim.is_asumption_kind]

    @property
    def n_open(self):
        return len(self.open_nodes)

    @property
    def depth(self):
        try:
            return self.graph.max_depth()
        except Exception:
            return 0

    @property
    def spend(self):
        return self.budget.usd - self.started_usd

    @property
    def step_frac(self):
        return self.budget.usage()["step_frac"]

    def attempts_for(self, claim_label):
        return self.attempts.get(claim_label, 0)

    def stale(self, claim_label, ceiling=None):
        """An open subgoal tried too many times is a dead end, not a task."""
        limit = self.max_attempts if ceiling is None else ceiling
        return self.attempts.get(claim_label, 0) >= limit

    def child(self, **overrides):
        data = dict(problem=self.problem, graph=self.graph,
                    budget=self.budget, ledger=self.ledger, rng=self.rng,
                    stats=self.stats, attempts=self.attempts,
                    started_usd=self.started_usd,
                    max_attempts=self.max_attempts)
        data.update(overrides)
        return Context(**data)

    def __repr__(self):
        return "<Context %s open=%d depth=%d>" % (
            self.problem.pid, self.n_open, self.depth)
