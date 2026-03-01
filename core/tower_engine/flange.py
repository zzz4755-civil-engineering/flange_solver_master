"""
杆塔规 DL/T5486-2020 法兰板抗弯验算（7.3.1-3～7.3.1-5）
独立引擎，不调用高耸规模块。
Lx = 2*sin(π/n)*R1，Ly = min(1.8*Ly1, 2.2*Ly2)，Ly1=R1-D/2，Ly2=R-R1。
γ_R 按法兰板厚度与钢号查表 4.4.1-2（get_steel_resistance_partial_factor）。
"""

from __future__ import annotations

import math
from typing import Tuple, Optional

from core.common import DesignVars, ProblemDefinition, MaterialHelper
from core.tower_engine.coefficients import get_beta
from core.tower_engine.bolt import check_bolt_strength_tower
from utils.tower_code_params import get_steel_resistance_partial_factor


def _steel_fy_mpa(steel_grade: str) -> float:
    """钢材名义屈服强度 f_y (MPa)，用于杆塔规 7.3.1-5。"""
    g = (steel_grade or "").strip().upper()
    if g == "Q235":
        return 235.0
    if g in ("Q355", "Q345"):
        return 355.0
    if g == "Q420":
        return 420.0
    if g == "Q460":
        return 460.0
    return 235.0


def check_flange_bending_tower(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
) -> Tuple[bool, dict]:
    """
    杆塔规 7.3.1-3～5：q = N_b_nmax/(Lx*Ly)，M_max = β*q*Lx²，t_f ≥ √(5*M_max/(f_y/γ_R))。
    γ_R 按法兰板厚度与钢号查表 4.4.1-2。
    """
    details: dict = {"formula_ref": "杆塔规7.3.1-3～5"}
    t_flange = getattr(problem, "flange_plate_thickness", None)
    if t_flange is None:
        details["skipped"] = True
        details["message"] = "未提供法兰板厚度，跳过抗弯验算"
        return True, details

    n = x.n
    R1 = float(x.R1)
    R = float(x.R)
    D = getattr(problem, "pipe_diameter_mm", None) or 0.0

    Lx = 2.0 * math.sin(math.pi / n) * R1
    Ly1 = R1 - D / 2.0
    Ly2 = R - R1
    Ly = min(1.8 * Ly1, 2.2 * Ly2)

    if Lx <= 0 or Ly <= 0:
        details["error"] = "Lx 或 Ly 非正"
        return False, details

    ly_over_lx = Ly / Lx
    beta = get_beta(ly_over_lx)
    ly_lx_below_035 = ly_over_lx < 0.35
    if beta is None:
        details["error"] = "弯矩系数 β 查表失败"
        return False, details

    is_ok_bolt, bolt_details = check_bolt_strength_tower(problem, x, material_helper)
    N_b_nmax = bolt_details.get("N_max_b", 0.0)
    if N_b_nmax <= 0:
        details["error"] = "螺栓最大拉力非正"
        return False, details

    q = N_b_nmax / (Lx * Ly)
    M_max = beta * q * (Lx ** 2)

    steel_grade = getattr(problem.materials, "steel_grade", "") or ""
    f_y = _steel_fy_mpa(steel_grade)
    gamma_R = get_steel_resistance_partial_factor(steel_grade, t_flange)
    if gamma_R is None or gamma_R <= 0:
        details["error"] = "未查到法兰板厚度对应的钢材抗力分项系数 γ_R（表 4.4.1-2）"
        return False, details

    design_resistance = f_y / gamma_R
    if design_resistance <= 0:
        details["error"] = "f_y/γ_R 非正"
        return False, details

    t_required = math.sqrt(5.0 * M_max / design_resistance)
    utilization_flange = (5.0 * M_max) / (design_resistance * (t_flange ** 2)) if t_flange > 0 else float("inf")
    utilization_limit = getattr(problem, "utilization_limit", 1.0)
    ok_thickness = t_flange >= t_required
    ok_utilization = utilization_flange <= utilization_limit if utilization_limit is not None and utilization_limit > 0 else True
    is_ok = ok_thickness and ok_utilization

    details.update({
        "Lx": Lx,
        "Ly": Ly,
        "Ly1": Ly1,
        "Ly2": Ly2,
        "ly_over_lx": ly_over_lx,
        "beta": beta,
        "ly_lx_below_035": ly_lx_below_035,
        "N_tmax": N_b_nmax,
        "q": q,
        "Mmax": M_max,
        "f_y": f_y,
        "gamma_R": gamma_R,
        "t_required": t_required,
        "t_flange": t_flange,
        "is_ok": is_ok,
        "utilization_flange": utilization_flange,
        "utilization_limit": utilization_limit,
        "skipped": False,
    })
    return is_ok, details


def check_flange_bending_tower_with_bolt_details(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
    bolt_details: dict,
) -> Tuple[bool, dict]:
    """
    杆塔规法兰板验算，使用已算好的螺栓结果 bolt_details，避免重复调用螺栓验算。
    """
    details: dict = {"formula_ref": "杆塔规7.3.1-3～5"}
    t_flange = getattr(problem, "flange_plate_thickness", None)
    if t_flange is None:
        details["skipped"] = True
        details["message"] = "未提供法兰板厚度，跳过抗弯验算"
        return True, details

    n = x.n
    R1 = float(x.R1)
    R = float(x.R)
    D = getattr(problem, "pipe_diameter_mm", None) or 0.0

    Lx = 2.0 * math.sin(math.pi / n) * R1
    Ly1 = R1 - D / 2.0
    Ly2 = R - R1
    Ly = min(1.8 * Ly1, 2.2 * Ly2)

    if Lx <= 0 or Ly <= 0:
        details["error"] = "Lx 或 Ly 非正"
        return False, details

    ly_over_lx = Ly / Lx
    beta = get_beta(ly_over_lx)
    ly_lx_below_035 = ly_over_lx < 0.35
    if beta is None:
        details["error"] = "弯矩系数 β 查表失败"
        return False, details

    N_b_nmax = bolt_details.get("N_max_b", 0.0)
    if N_b_nmax <= 0:
        details["error"] = "螺栓最大拉力非正"
        return False, details

    q = N_b_nmax / (Lx * Ly)
    M_max = beta * q * (Lx ** 2)

    steel_grade = getattr(problem.materials, "steel_grade", "") or ""
    f_y = _steel_fy_mpa(steel_grade)
    gamma_R = get_steel_resistance_partial_factor(steel_grade, t_flange)
    if gamma_R is None or gamma_R <= 0:
        details["error"] = "未查到法兰板厚度对应的钢材抗力分项系数 γ_R（表 4.4.1-2）"
        return False, details

    design_resistance = f_y / gamma_R
    if design_resistance <= 0:
        details["error"] = "f_y/γ_R 非正"
        return False, details

    t_required = math.sqrt(5.0 * M_max / design_resistance)
    utilization_flange = (5.0 * M_max) / (design_resistance * (t_flange ** 2)) if t_flange > 0 else float("inf")
    utilization_limit = getattr(problem, "utilization_limit", 1.0)
    ok_thickness = t_flange >= t_required
    ok_utilization = utilization_flange <= utilization_limit if utilization_limit is not None and utilization_limit > 0 else True
    is_ok = ok_thickness and ok_utilization

    details.update({
        "Lx": Lx,
        "Ly": Ly,
        "Ly1": Ly1,
        "Ly2": Ly2,
        "ly_over_lx": ly_over_lx,
        "beta": beta,
        "ly_lx_below_035": ly_lx_below_035,
        "N_tmax": N_b_nmax,
        "q": q,
        "Mmax": M_max,
        "f_y": f_y,
        "gamma_R": gamma_R,
        "t_required": t_required,
        "t_flange": t_flange,
        "is_ok": is_ok,
        "utilization_flange": utilization_flange,
        "utilization_limit": utilization_limit,
        "skipped": False,
    })
    return is_ok, details
