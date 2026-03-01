"""
杆塔规 DL/T5486-2020 螺栓承载力验算（7.3.1-2）
独立引擎，不调用高耸规模块。
"""

from __future__ import annotations

import math
from typing import Tuple

from core.common import DesignVars, ProblemDefinition, MaterialHelper


def _bolt_angles(n_bolts: int) -> list[float]:
    return [i * (2.0 * math.pi / n_bolts) for i in range(n_bolts)]


def _distances_tower(n_bolts: int, R1: float, r_2: float, axis_at_08r2: bool) -> Tuple[float, float]:
    """各螺栓到旋转轴的竖向距离 Y_i，返回 Y_1 = max(Y_i) 与 ΣY_i²。计算取螺栓为远离旋转轴一侧（Y_1 最大，拉力最大）。"""
    thetas = _bolt_angles(n_bolts)
    if axis_at_08r2 and r_2 > 0:
        offset = 0.8 * r_2
        y_list = [abs(R1 * math.sin(t) + offset) for t in thetas]
    else:
        y_list = [R1 * abs(math.sin(t)) for t in thetas]
    y_1 = max(y_list) if y_list else 0.0
    sum_y_sq = sum(y * y for y in y_list)
    return y_1, sum_y_sq


def check_bolt_strength_tower(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
) -> Tuple[bool, dict]:
    """
    杆塔规 7.3.1-2：N^b_tmax = (M*Y_1)/(ΣY_i^2) + N/n <= N^b_t。
    旋转轴：M/|N| >= 0.8*r_2 时在 0.8*r_2（大偏心），否则在管心（小偏心）。r_2 = D/2。
    计算取螺栓：远离旋转轴一侧（Y_1 = max(Y_i) 为距旋转轴最远，该螺栓拉力最大）。
    """
    M = float(problem.inputs.design_bending_moment)
    N = float(problem.inputs.design_axial_force)
    n_bolts = x.n
    R1 = float(x.R1)
    r_2 = (getattr(problem, "pipe_diameter_mm", None) or 0.0) / 2.0
    if r_2 < 0:
        r_2 = 0.0

    abs_n = abs(N)
    if abs_n < 1e-6:
        axis_at_08r2 = False
    else:
        axis_at_08r2 = (r_2 > 0) and (M / abs_n >= 0.8 * r_2)

    y_1, sum_y_sq = _distances_tower(n_bolts, R1, r_2, axis_at_08r2)
    if sum_y_sq <= 0:
        return False, {"error": "距离平方和非正", "formula_ref": "杆塔规7.3.1-2"}

    N_bending = (M * y_1) / sum_y_sq
    N_axial = N / n_bolts if n_bolts > 0 else 0.0
    N_max_b = N_bending + N_axial

    from utils.bolt_specs import get_nearest_standard_diameter, get_bolt_stress_area
    f_tb = material_helper.get_bolt_ftb()
    # 与优化一致：只能用螺栓规格表中的规格及对应有效直径（A_s）验算；若优化选了 M20 则用 M20 的 A_s
    d_std = get_nearest_standard_diameter(float(x.d))
    if d_std is None:
        return False, {"error": f"螺栓直径 {x.d}mm 不在螺栓表内，请选用表内规格（如 M16、M20、M24 等）验算", "formula_ref": "杆塔规7.3.1-2"}
    A_s = get_bolt_stress_area(d_std)
    if A_s is None:
        return False, {"error": f"未找到螺栓规格 M{d_std:.0f} 应力截面积", "formula_ref": "杆塔规7.3.1-2"}

    N_f_b = f_tb * A_s
    is_ok = N_max_b <= N_f_b
    utilization = N_max_b / N_f_b if N_f_b > 0 else float("inf")

    ecc_r2 = r_2
    ecc_threshold_08r2 = 0.8 * r_2 if r_2 > 0 else 0.0
    ecc_M_div_N_mm = (M / abs_n) if abs_n >= 1e-6 else None

    details = {
        "N_max_b": N_max_b,
        "N_f_b": N_f_b,
        "N_bending": N_bending,
        "N_axial": N_axial,
        "utilization": utilization,
        "y_n": y_1,
        "sum_y_squared": sum_y_sq,
        "f_tb": f_tb,
        "A_s": A_s,
        "is_ok": is_ok,
        "formula_ref": "杆塔规7.3.1-2",
        "axis_at_08r2": axis_at_08r2,
        "ecc_r2": ecc_r2,
        "ecc_threshold_08r2": ecc_threshold_08r2,
        "ecc_M_div_N_mm": ecc_M_div_N_mm,
        "bolt_diameter_standard": d_std,  # 验算采用的表内规格（对应有效直径与 A_s）
    }
    return is_ok, details
