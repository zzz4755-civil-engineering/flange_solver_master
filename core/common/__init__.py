"""公共层：问题定义、材料辅助、几何等，供规范引擎与优化算法共用。"""

from .problem import (
    DesignInputs,
    MaterialSpec,
    DesignVars,
    ObjectiveWeights,
    DesignMode,
    ProblemDefinition,
)
from .material_helper import MaterialHelper
from .flange_geometry import flange_geometry_a_b

__all__ = [
    "DesignInputs",
    "MaterialSpec",
    "DesignVars",
    "ObjectiveWeights",
    "DesignMode",
    "ProblemDefinition",
    "MaterialHelper",
    "flange_geometry_a_b",
]
