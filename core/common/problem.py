"""优化问题数据结构：输入、材料、设计变量、模式/权重。"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


@dataclass(frozen=True)
class DesignInputs:
    """用户给定的设计工况输入。"""

    design_bending_moment: float  # M (N·mm)
    design_axial_force: float  # N (N)


@dataclass(frozen=True)
class MaterialSpec:
    """材料与等级（映射到GB 50017材料库）。"""

    bolt_grade: str
    steel_grade: str

    def get_steel_thickness(self) -> float:
        return 16.0


@dataclass
class DesignVars:
    """6个设计变量。"""

    n: int
    d: float
    R: int
    R1: int
    h: int
    t: int


class DesignMode(str, Enum):
    SAFETY = "safety"
    ECONOMY = "economy"


@dataclass(frozen=True)
class ObjectiveWeights:
    w_util: float = 1.0
    w_weight: float = 1.0
    w_center: float = 0.0

    @staticmethod
    def for_mode(mode: DesignMode) -> "ObjectiveWeights":
        if mode == DesignMode.SAFETY:
            return ObjectiveWeights(w_util=2.0, w_weight=0.5, w_center=0.0)
        if mode == DesignMode.ECONOMY:
            return ObjectiveWeights(w_util=0.8, w_weight=2.0, w_center=0.0)
        return ObjectiveWeights()


@dataclass(frozen=True)
class ProblemDefinition:
    """完整问题定义。"""

    inputs: DesignInputs
    materials: MaterialSpec
    weights: ObjectiveWeights
    penalty_big_m: float = 1e100
    seed: Optional[int] = None
    utilization_limit: float = 1.0
    flange_plate_thickness: Optional[float] = None
    stiffener_B: Optional[float] = None
    stiffener_e: Optional[float] = None
    weld_f_w: Optional[float] = None
    pipe_diameter_mm: Optional[float] = None
    flange_upper_cut_mm: float = 0.0
    flange_outer_cut_mm: float = 0.0
    bolt_length_mm: Optional[float] = None
    min_bolt_count: Optional[int] = None
    max_bolt_count: Optional[int] = None
    design_mode: Optional[DesignMode] = None
    reference_weight_kg: Optional[float] = None
    stiffener_cut_mm: Optional[float] = 20.0
    design_code: Optional[str] = "高耸结构设计标准GB50135-2019"
