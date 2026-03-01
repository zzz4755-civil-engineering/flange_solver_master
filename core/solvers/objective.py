"""目标函数定义：O = 惩罚项 + w_util*应力比项 + w_weight*重量项 + w_center*螺栓中置项（均为无量纲）

要点：
- 惩罚项：验算/构造不通过时目标函数取极大值（hard penalty）
- 应力比项：util_term = 平均((u-1)^2)，无量纲，约 [0,1]
- 重量项：weight_term = (W / W_ref)²（平方形式，与应力比项、螺栓中置项一致），无量纲
- 螺栓中置项：center_term = ((R1 - R1_ideal)/(R - D/2))^2，R1_ideal = 0.5*(D/2+R)，R1 越接近中置该项越小
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Protocol, Tuple

import math

from core.common import DesignVars, ProblemDefinition
from .constraints import ConstraintViolation


@dataclass(frozen=True)
class ObjectiveBreakdown:
    total: float
    penalty: float
    util_term: float
    weight_term: float
    center_term: float
    center_value: float  # R1_ideal (mm)，用于展示
    utilizations: Tuple[float, ...]
    weight_value: float
    violations: Tuple[ConstraintViolation, ...]


class UtilizationEvaluator(Protocol):
    """返回主要受力构件的应力比（>=0，通常<=1为满足）。"""

    def evaluate_utilizations(self, problem: ProblemDefinition, x: DesignVars) -> List[float]:
        ...


class WeightEvaluator(Protocol):
    """返回构件重量/质量（任意一致单位，如kg）。"""

    def evaluate_weight(self, problem: ProblemDefinition, x: DesignVars) -> float:
        ...


def _util_loss(u: float, target: float = 1.0, tol: float = 0.0) -> float:
    """把“u越接近1越好（且u<=1为安全）”转换为最小化损失。

    默认采用平方误差： (u - 1)^2
    你后续若希望更激进（例如对u>1额外惩罚），可在此调整。
    """

    if tol > 0 and abs(u - target) <= tol:
        return 0.0
    return (u - target) ** 2


class Objective:
    def __init__(
        self,
        problem: ProblemDefinition,
        checker,
        util_eval: UtilizationEvaluator,
        weight_eval: WeightEvaluator,
    ) -> None:
        self.problem = problem
        self.checker = checker
        self.util_eval = util_eval
        self.weight_eval = weight_eval

    def evaluate(self, x: DesignVars) -> ObjectiveBreakdown:
        violations = tuple(self.checker.check(self.problem, x))
        _zero_breakdown = lambda **kw: ObjectiveBreakdown(
            total=kw.get("total", 0.0),
            penalty=kw.get("penalty", 0.0),
            util_term=0.0,
            weight_term=0.0,
            center_term=0.0,
            center_value=0.0,
            utilizations=tuple(),
            weight_value=kw.get("weight_value", float("nan")),
            violations=kw.get("violations", ()),
        )
        if violations:
            big = float(self.problem.penalty_big_m)
            return _zero_breakdown(total=big, penalty=big, weight_value=float("nan"), violations=violations)

        utils = self.util_eval.evaluate_utilizations(self.problem, x)
        if not utils:
            big = float(self.problem.penalty_big_m)
            return _zero_breakdown(
                total=big,
                penalty=big,
                weight_value=float("nan"),
                violations=(ConstraintViolation("no_util", "未返回任何应力比(utilization)数据"),),
            )

        util_term = sum(_util_loss(u) for u in utils) / len(utils)

        weight_value = float(self.weight_eval.evaluate_weight(self.problem, x))
        w_ref = getattr(self.problem, "reference_weight_kg", None)
        if w_ref is None or w_ref <= 0:
            w_ref = 100.0
        weight_term = (weight_value / w_ref) ** 2

        # 螺栓中置项：R1_ideal = 0.5*(D/2+R)，center_term = ((R1-R1_ideal)/(R-D/2))^2，无量纲
        pipe_D = getattr(self.problem, "pipe_diameter_mm", None) or 0.0
        r_inner = pipe_D / 2.0
        R1_ideal = 0.5 * (r_inner + float(x.R))
        span = float(x.R) - r_inner
        if span > 0:
            center_term = ((float(x.R1) - R1_ideal) / span) ** 2
        else:
            center_term = 0.0
        center_value = R1_ideal

        # 目标函数：应力比项 + 重量项 + 螺栓中置项
        w = self.problem.weights
        total = 0.0 + w.w_util * util_term + w.w_weight * weight_term + w.w_center * center_term

        if not math.isfinite(total):
            big = float(self.problem.penalty_big_m)
            return ObjectiveBreakdown(
                total=big,
                penalty=big,
                util_term=util_term,
                weight_term=weight_term,
                center_term=center_term,
                center_value=center_value,
                utilizations=tuple(utils),
                weight_value=weight_value,
                violations=(ConstraintViolation("nan_inf", "目标函数出现NaN/Inf，已惩罚为极大值"),),
            )

        return ObjectiveBreakdown(
            total=total,
            penalty=0.0,
            util_term=util_term,
            weight_term=weight_term,
            center_term=center_term,
            center_value=center_value,
            utilizations=tuple(utils),
            weight_value=weight_value,
            violations=tuple(),
        )
