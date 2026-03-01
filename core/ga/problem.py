"""Re-export problem types from core.common for backward compatibility."""

from core.common import (
    DesignInputs,
    MaterialSpec,
    DesignVars,
    ObjectiveWeights,
    DesignMode,
    ProblemDefinition,
)

__all__ = [
    "DesignInputs",
    "MaterialSpec",
    "DesignVars",
    "ObjectiveWeights",
    "DesignMode",
    "ProblemDefinition",
]
