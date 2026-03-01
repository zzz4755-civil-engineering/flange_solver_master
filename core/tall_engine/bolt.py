"""高耸规 GB50135-2019 螺栓承载力验算（5.9.2-1）。"""

from __future__ import annotations

import math
from typing import Tuple

from core.common import DesignVars, ProblemDefinition, MaterialHelper


def _distances_to_neutral_axis(n_bolts: int, R1: float) -> Tuple[list[float], float, float]:
    y_distances = [R1 * abs(math.sin(i * (2.0 * math.pi / n_bolts))) for i in range(n_bolts)]
    y_max = max(y_distances) if y_distances else 0.0
    sum_y_sq = sum(y * y for y in y_distances)
    return y_distances, y_max, sum_y_sq


def check_bolt_strength(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
) -> Tuple[bool, dict]:
    """高耸规 5.9.2-1：N_max^b = (M·y_n)/(Σy_i²) + N/n <= N_f^b。"""
    M = float(problem.inputs.design_bending_moment)
    N = float(problem.inputs.design_axial_force)
    n_bolts, R1, bolt_diameter = x.n, float(x.R1), x.d
    if n_bolts <= 0 or R1 <= 0:
        return False, {"error": "螺栓数量或R1非正", "formula_ref": "高耸规5.9.2-1"}
    _, y_n, sum_y_sq = _distances_to_neutral_axis(n_bolts, R1)
    if sum_y_sq <= 0:
        return False, {"error": "距离平方和非正", "formula_ref": "高耸规5.9.2-1"}
    N_bending = (M * y_n) / sum_y_sq
    N_axial = N / n_bolts
    N_max_b = N_bending + N_axial

    from utils.bolt_specs import get_nearest_standard_diameter, get_bolt_stress_area
    f_tb = material_helper.get_bolt_ftb()
    # 与优化一致：只能用螺栓规格表中的规格及对应有效直径（A_s）验算；若优化选了 M20 则用 M20 的 A_s
    d_std = get_nearest_standard_diameter(float(bolt_diameter))
    if d_std is None:
        return False, {"error": f"螺栓直径 {bolt_diameter}mm 不在螺栓表内，请选用表内规格（如 M16、M20、M24 等）验算", "formula_ref": "高耸规5.9.2-1"}
    A_s = get_bolt_stress_area(d_std)
    if A_s is None:
        return False, {"error": f"未找到螺栓规格 M{d_std:.0f} 应力截面积", "formula_ref": "高耸规5.9.2-1"}
    N_f_b = f_tb * A_s
    is_ok = N_max_b <= N_f_b
    utilization = N_max_b / N_f_b if N_f_b > 0 else float("inf")
    details = {
        "N_max_b": N_max_b, "N_f_b": N_f_b, "N_bending": N_bending, "N_axial": N_axial,
        "utilization": utilization, "y_n": y_n, "sum_y_squared": sum_y_sq,
        "f_tb": f_tb, "A_s": A_s, "is_ok": is_ok, "formula_ref": "高耸规5.9.2-1",
        "bolt_diameter_standard": d_std,  # 验算采用的表内规格（对应有效直径与 A_s）
    }
    return is_ok, details
