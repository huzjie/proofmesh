"""The exception hierarchy.

Everything raised on purpose inherits ``ProofMeshError`` so that a caller can
separate "the proof is wrong" from "your config is wrong" from "a bug" -
which is the difference between a report and a crash.
"""


class ProofMeshError(Exception):
    """Base for every deliberate error."""


class ConfigError(ProofMeshError):
    """Malformed or contradictory configuration."""


class SchemaError(ProofMeshError):
    """A node / edge / record failed structural validation."""


class RuleError(ProofMeshError):
    """An inference rule was applied outside its preconditions."""


class VerdictError(ProofMeshError):
    """A verdict was requested for something that cannot be graded."""


class StoreError(ProofMeshError):
    """Persistence layer failed."""


class AgentError(ProofMeshError):
    """An agent slot is missing a capability it was asked to use."""


class BudgetExceeded(ProofMeshError):
    """A hard budget (steps, dollars, wall clock) was hit."""
