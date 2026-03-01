"""遗传算法优化框架（面向刚性法兰盘：给定M、N，按构造/规范约束优化设计变量）。

Re-exports from core.common and core.solvers for backward compatibility.
"""

from core.common import (
    DesignInputs,
    MaterialSpec,
    DesignVars,
    ObjectiveWeights,
    DesignMode,
    ProblemDefinition,
    MaterialHelper,
)
from core.solvers import (
    ConstraintViolation,
    ConstraintChecker,
    BasicRuleChecker,
    BoltStrengthChecker,
    FlangeBendingChecker,
    StiffeningPlateChecker,
    Objective,
    ObjectiveBreakdown,
    InitialSampler,
    GAConfig,
    GAEngine,
    GAResult,
    DEConfig,
    DEEngine,
    FlangeRibWeightEvaluator,
    PlaceholderUtilizationEvaluator,
    PlaceholderWeightEvaluator,
    PlaceholderStrengthAsConstraint,
)

__all__ = [
    "DesignInputs",
    "MaterialSpec",
    "DesignVars",
    "ObjectiveWeights",
    "DesignMode",
    "ProblemDefinition",
    "ConstraintViolation",
    "ConstraintChecker",
    "BasicRuleChecker",
    "BoltStrengthChecker",
    "FlangeBendingChecker",
    "StiffeningPlateChecker",
    "Objective",
    "ObjectiveBreakdown",
    "InitialSampler",
    "GAConfig",
    "GAEngine",
    "GAResult",
    "DEConfig",
    "DEEngine",
    "MaterialHelper",
    "FlangeRibWeightEvaluator",
    "PlaceholderUtilizationEvaluator",
    "PlaceholderWeightEvaluator",
    "PlaceholderStrengthAsConstraint",
]
