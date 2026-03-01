"""
杆塔规 DL/T5486-2020 加劲板验算
1) 加劲板板材强度（7.3.1-6～7.3.1-8）：侧面正应力、侧面剪应力、底面正应力 ≤ f_y/γ_R 或 f_v
2) 焊缝验算：与高耸规一致（竖向 τ_I、σ_f、σ_eq，水平 σ_I），f_eff = f_w×应力比限值
γ_R 按加劲板厚度与钢号查表 4.4.1-2。
"""

from __future__ import annotations

import math
from typing import Tuple

from core.common import DesignVars, ProblemDefinition, MaterialHelper
from core.tower_engine.bolt import check_bolt_strength_tower
from core.tower_engine.coefficients import get_alpha_tower
from utils.tower_code_params import get_steel_resistance_partial_factor

DEFAULT_STIFFENER_CUT_MM = 20.0


def _steel_fy_mpa(steel_grade: str) -> float:
    """钢材名义屈服强度 f_y (MPa)，用于杆塔规 7.3.1-6、7.3.1-8。"""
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


def check_stiffener_weld_tower(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
    bolt_details: dict | None = None,
) -> Tuple[bool, dict]:
    """
    杆塔规加劲板验算：
    1) 板材强度 7.3.1-6～8（侧面正应力、侧面剪应力、底面正应力）
    2) 焊缝验算（与高耸规一致：τ_I、σ_f、σ_eq、σ_I，f_eff = f_w×应力比限值）
    bolt_details 可选；不传则内部调用螺栓验算。
    """
    details: dict = {"formula_ref": "杆塔规7.3.1-6～8及焊缝验算"}

    B_s = getattr(problem, "stiffener_B", None)
    e = getattr(problem, "stiffener_e", None)
    if B_s is None or e is None:
        D = getattr(problem, "pipe_diameter_mm", None) or 0.0
        B_s = float(x.R) - D / 2.0
        e = float(x.R1) - D / 2.0

    f_w = getattr(problem, "weld_f_w", None)
    if f_w is None:
        f_w = material_helper.get_weld_f_w()
    utilization_limit = getattr(
        problem, "utilization_limit", getattr(problem, "bolt_utilization_limit", 1.0)
    )
    if B_s <= 0:
        details["skipped"] = True
        details["message"] = "未提供加劲板宽度 B_s，跳过加劲板验算"
        return True, details
    if f_w is None or f_w <= 0:
        details["skipped"] = True
        details["message"] = "未提供焊缝强度 f_w，跳过焊缝验算"
        return True, details

    n = x.n
    R1 = float(x.R1)
    R = float(x.R)
    D = getattr(problem, "pipe_diameter_mm", None) or 0.0
    Lx = 2.0 * math.sin(math.pi / n) * R1
    Ly = R - R1
    if Lx <= 0 or Ly <= 0:
        details["error"] = "Lx 或 Ly 非正"
        return False, details

    ly_over_lx = Ly / Lx
    alpha = get_alpha_tower(ly_over_lx)
    ly_lx_below_035 = ly_over_lx < 0.35
    if alpha is None:
        details["error"] = "加劲板反力比 α 查表失败（表7.3.1）"
        return False, details

    if bolt_details is None:
        _, bolt_details = check_bolt_strength_tower(problem, x, material_helper)
    N_tmax_b = bolt_details.get("N_max_b", 0.0)
    if N_tmax_b <= 0:
        details["error"] = "螺栓最大拉力 N_max_b 非正"
        return False, details

    S_mm = getattr(problem, "stiffener_cut_mm", None) or DEFAULT_STIFFENER_CUT_MM
    t_s = float(x.t)
    h_s = float(x.h)
    steel_grade = getattr(problem.materials, "steel_grade", "") or ""

    # γ_R 按加劲板厚度 t_s 与钢号查表 4.4.1-2
    gamma_R = get_steel_resistance_partial_factor(steel_grade, t_s)
    if gamma_R is None or gamma_R <= 0:
        details["error"] = "未查到加劲板厚度对应的钢材抗力分项系数 γ_R（表 4.4.1-2）"
        return False, details

    f_y = _steel_fy_mpa(steel_grade)
    design_resistance = f_y / gamma_R
    f_v = material_helper.get_steel_fv()

    P = alpha * N_tmax_b

    # ---------- 1) 加劲板板材强度 7.3.1-6～8 ----------
    if h_s <= S_mm:
        details["error"] = f"加劲板高度 h_s={h_s} 不大于切角 S={S_mm}，无法计算侧面应力"
        return False, details
    if B_s <= S_mm:
        details["error"] = f"加劲板宽度 B_s={B_s} 不大于切角 S={S_mm}，无法计算底面应力"
        return False, details

    # 7.3.1-6 侧面正应力 σ = 6αN_b_tmax·e / (t_s·(h_s-S)^2) ≤ f_y/γ_R
    denom_side = t_s * ((h_s - S_mm) ** 2)
    sigma_side = (6.0 * alpha * N_tmax_b * e) / denom_side if denom_side > 0 else float("inf")
    ok_plate_side_sigma = sigma_side <= design_resistance

    # 7.3.1-7 侧面剪应力 τ = αN_b_tmax / (h_s·t_s) ≤ f_v
    tau_side = (alpha * N_tmax_b) / (h_s * t_s) if (h_s * t_s) > 0 else float("inf")
    ok_plate_side_tau = tau_side <= f_v

    # 7.3.1-8 底面正应力
    B_minus_S = B_s - S_mm
    ecc_term = abs((B_s + S_mm) / 2.0 - e)
    term1 = (6.0 * alpha * N_tmax_b * ecc_term) / (t_s * (B_minus_S ** 2)) if (t_s * (B_minus_S ** 2)) > 0 else 0.0
    term2 = (alpha * N_tmax_b) / (t_s * B_minus_S) if (t_s * B_minus_S) > 0 else 0.0
    sigma_bottom = term1 + term2
    ok_plate_bottom_sigma = sigma_bottom <= design_resistance

    plate_ok = ok_plate_side_sigma and ok_plate_side_tau and ok_plate_bottom_sigma

    # ---------- 2) 焊缝验算（与高耸规一致） ----------
    h_eff = h_s - S_mm - 2.0 * t_s
    B_eff = B_s - S_mm - 2.0 * t_s
    if h_eff <= 0 or B_eff <= 0:
        details["error"] = f"焊缝有效高度 h_eff={h_eff} 或有效宽度 B_eff={B_eff} 非正"
        return False, details

    f_eff = f_w * utilization_limit
    tau_I = P / (t_s * h_eff)
    sigma_f = (6.0 * P * e) / (t_s * (h_eff ** 2))
    sigma_eq = math.sqrt(sigma_f ** 2 + 3.0 * tau_I ** 2)
    sigma_I = P / (t_s * B_eff)

    ok_vert_shear = tau_I <= f_eff
    ok_vert_bend = sigma_f <= f_eff
    ok_vert_comb = sigma_eq <= (1.1 * f_eff)
    ok_horiz = sigma_I <= f_eff
    utilization_weld = (
        max(tau_I / f_w, sigma_f / f_w, sigma_eq / (1.1 * f_w), sigma_I / f_w)
        if f_w > 0
        else float("inf")
    )
    ok_utilization = utilization_weld <= utilization_limit
    weld_ok = ok_vert_shear and ok_vert_bend and ok_vert_comb and ok_horiz and ok_utilization

    is_ok = plate_ok and weld_ok

    details.update({
        "skipped": False,
        "ok": is_ok,
        "Lx": Lx,
        "Ly": Ly,
        "ly_over_lx": ly_over_lx,
        "ly_lx_below_035": ly_lx_below_035,
        "alpha": alpha,
        "N_tmax_b": N_tmax_b,
        "N_tmax": N_tmax_b,
        "P": P,
        "F": P,
        "S": S_mm,
        "B_s": B_s,
        "e": e,
        "t_s": t_s,
        "h_s": h_s,
        "S": S_mm,
        "f_y": f_y,
        "gamma_R": gamma_R,
        "design_resistance": design_resistance,
        "f_v": f_v,
        # 板材强度 7.3.1-6～8
        "sigma_side": sigma_side,
        "tau_side": tau_side,
        "sigma_bottom": sigma_bottom,
        "ok_plate_side_sigma": ok_plate_side_sigma,
        "ok_plate_side_tau": ok_plate_side_tau,
        "ok_plate_bottom_sigma": ok_plate_bottom_sigma,
        "plate_ok": plate_ok,
        # 焊缝
        "h_eff": h_eff,
        "B_eff": B_eff,
        "f_w": f_w,
        "utilization_limit": utilization_limit,
        "f_eff": f_eff,
        "tau_I": tau_I,
        "sigma_f": sigma_f,
        "sigma_eq": sigma_eq,
        "sigma_I": sigma_I,
        "ok_vert_shear": ok_vert_shear,
        "ok_vert_bend": ok_vert_bend,
        "ok_vert_comb": ok_vert_comb,
        "ok_horiz": ok_horiz,
        "utilization_weld": utilization_weld,
        "ok_utilization": ok_utilization,
        "weld_ok": weld_ok,
        "is_ok": is_ok,
    })
    return is_ok, details
