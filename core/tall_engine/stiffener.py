"""高耸规 GB50135-2019 加劲板焊缝验算（5.9.2-5～5.9.2-8）。"""

from __future__ import annotations

import math
from typing import Tuple

from core.common import DesignVars, ProblemDefinition, MaterialHelper, flange_geometry_a_b
from core.tall_engine.bolt import check_bolt_strength
from utils.flange_coefficients import get_alpha

DEFAULT_STIFFENER_CUT_MM = 20.0


def check_stiffener_weld(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
    bolt_details: dict | None = None,
) -> Tuple[bool, dict]:
    """高耸规 5.9.2-5～8。bolt_details 可选。"""
    details: dict = {}
    B = getattr(problem, "stiffener_B", None)
    e = getattr(problem, "stiffener_e", None)
    f_w = getattr(problem, "weld_f_w", None)
    if f_w is None:
        f_w = material_helper.get_weld_f_w()
    utilization_limit = getattr(problem, "utilization_limit", getattr(problem, "bolt_utilization_limit", 1.0))
    if B is None or e is None or f_w is None:
        details["skipped"] = True
        details["message"] = "未提供加劲板B、e或f_w，跳过加劲板焊缝验算"
        return True, details
    if f_w <= 0:
        details["error"] = "weld_f_w 非正"
        return False, details

    a, _, _, b, a_over_b = flange_geometry_a_b(x.R, x.R1, x.n)
    if b <= 0 or a <= 0:
        details["error"] = "几何 b 或 a 非正"
        return False, details
    a_over_b_below_035 = a_over_b < 0.35
    alpha = get_alpha(a_over_b)
    if alpha is None:
        details["error"] = "加劲板反力比 α 查表失败"
        return False, details

    if bolt_details is None:
        _, bolt_details = check_bolt_strength(problem, x, material_helper)
    N_tmax = bolt_details.get("N_max_b", 0.0)
    if N_tmax <= 0:
        details["error"] = "螺栓最大拉力 N_max_b 非正"
        return False, details

    S_mm = getattr(problem, "stiffener_cut_mm", None) or DEFAULT_STIFFENER_CUT_MM
    F = alpha * N_tmax
    t_stiff = x.t
    h_eff = x.h - S_mm - 2.0 * t_stiff
    B_eff = B - S_mm - 2.0 * t_stiff
    if h_eff <= 0 or B_eff <= 0:
        details["error"] = f"h_eff={h_eff} 或 B_eff={B_eff} 非正"
        return False, details
    f_eff = f_w * utilization_limit

    tau_I = F / (t_stiff * h_eff)
    sigma_f = (6.0 * F * e) / (t_stiff * (h_eff ** 2))
    sigma_eq = math.sqrt(sigma_f ** 2 + 3.0 * tau_I ** 2)
    sigma_I = F / (t_stiff * B_eff)
    ok_vert_shear = tau_I <= f_eff
    ok_vert_bend = sigma_f <= f_eff
    ok_vert_comb = sigma_eq <= (1.1 * f_eff)
    ok_horiz = sigma_I <= f_eff
    utilization_weld = max(tau_I / f_w, sigma_f / f_w, sigma_eq / (1.1 * f_w), sigma_I / f_w) if f_w > 0 else float("inf")
    ok_utilization = utilization_weld <= utilization_limit
    is_ok = ok_vert_shear and ok_vert_bend and ok_vert_comb and ok_horiz and ok_utilization

    details.update({
        "skipped": False, "a_over_b": a_over_b, "a_over_b_below_035": a_over_b_below_035,
        "alpha": alpha, "N_tmax": N_tmax, "F": F,
        "S1": S_mm, "S2": S_mm, "h_eff": h_eff, "B_eff": B_eff,
        "f_w": f_w, "utilization_limit": utilization_limit, "f_eff": f_eff,
        "tau_I": tau_I, "sigma_f": sigma_f, "sigma_eq": sigma_eq, "sigma_I": sigma_I,
        "utilization_weld": utilization_weld, "ok_vert_shear": ok_vert_shear,
        "ok_vert_bend": ok_vert_bend, "ok_vert_comb": ok_vert_comb, "ok_horiz": ok_horiz,
        "is_ok": is_ok,
    })
    return is_ok, details
