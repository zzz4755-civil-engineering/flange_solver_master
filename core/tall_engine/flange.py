"""高耸规 GB50135-2019 法兰板抗弯验算（5.9.2-2～5.9.2-4）。"""

from __future__ import annotations

import math
from typing import Tuple

from core.common import DesignVars, ProblemDefinition, MaterialHelper, flange_geometry_a_b
from core.tall_engine.bolt import check_bolt_strength
from utils.flange_coefficients import get_m_b


def check_flange_bending(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
    bolt_details: dict | None = None,
) -> Tuple[bool, dict]:
    """高耸规 5.9.2-2～4：t >= sqrt(5*Mmax/f_eff)。bolt_details 可选，不传则内部调用螺栓验算。"""
    details: dict = {}
    t_flange = getattr(problem, "flange_plate_thickness", None)
    utilization_limit = getattr(problem, "utilization_limit", getattr(problem, "bolt_utilization_limit", 1.0))
    if t_flange is None:
        details["skipped"] = True
        details["message"] = "未提供法兰板厚度，跳过抗弯验算"
        return True, details

    a, b1, b2, b, a_over_b = flange_geometry_a_b(x.R, x.R1, x.n)
    if b <= 0 or a <= 0:
        details["error"] = "几何 b 或 a 非正"
        return False, details
    a_over_b_below_035 = a_over_b < 0.35
    m_b = get_m_b(a_over_b)
    if m_b is None:
        details["error"] = "弯矩系数 m_b 查表失败"
        return False, details

    if bolt_details is None:
        _, bolt_details = check_bolt_strength(problem, x, material_helper)
    N_tmax = bolt_details.get("N_max_b", 0.0)
    if N_tmax <= 0:
        details["error"] = "螺栓最大拉力 N_max_b 非正"
        return False, details

    q = N_tmax / (b * a)
    Mmax = m_b * q * (b ** 2)
    f = material_helper.get_steel_f_for_thickness(t_flange)
    f_eff = f * utilization_limit
    if f_eff <= 0:
        details["error"] = "f_eff 非正"
        return False, details
    t_required = math.sqrt(5.0 * Mmax / f_eff)
    is_ok = t_flange >= t_required
    utilization_flange = (5.0 * Mmax) / (f * (t_flange ** 2)) if t_flange > 0 else float("inf")
    details.update({
        "a": a, "b1": b1, "b2": b2, "b": b, "a_over_b": a_over_b,
        "a_over_b_below_035": a_over_b_below_035,
        "N_tmax": N_tmax, "q": q, "m_b": m_b, "Mmax": Mmax,
        "f": f, "utilization_limit": utilization_limit, "f_eff": f_eff,
        "t_required": t_required, "t_flange": t_flange,
        "is_ok": is_ok, "utilization_flange": utilization_flange, "skipped": False,
    })
    return is_ok, details
