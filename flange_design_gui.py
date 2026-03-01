"""
法兰盘大师 - GUI 控制面板

运行方式：python flange_design_gui.py
- 原版命令行程序保持不变，仍可运行 python flange_design.py 随时退回。

本脚本不修改 flange_design.py，所有逻辑在 GUI 内复现，便于备份与回退。
"""

import math
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from dataclasses import replace

from utils.bolt_categories import (
    BOLT_CATEGORY_OPTIONS,
    get_bolt_grade_internal,
    get_default_bolt_category,
    get_default_bolt_grade_display,
    get_grade_options_for_category,
)
from core.ga import (
    DesignInputs,
    DesignVars,
    MaterialSpec,
    ObjectiveWeights,
    DesignMode,
    ProblemDefinition,
    BasicRuleChecker,
    BoltStrengthChecker,
    FlangeBendingChecker,
    StiffeningPlateChecker,
    Objective,
    InitialSampler,
    GAConfig,
    GAEngine,
    DEConfig,
    DEEngine,
    MaterialHelper,
)
from core.ga.sampling import SamplingRules
from core.ga.placeholders import PlaceholderUtilizationEvaluator, FlangeRibWeightEvaluator
from core.ga.bolt_strength import check_bolt_strength
from core.ga.flange_bending import check_flange_bending
from core.ga.stiffener_weld import check_stiffener_weld
from core.tower_engine import is_tower_code, run_tower_verification
from utils.bolt_specs import get_available_bolt_diameters_in_range, get_nearest_standard_diameter


SENTINEL = object()  # 表示优化线程结束

# 计算规范：界面下拉选项（全称+编号）与报告中的规范简称
DESIGN_CODE_OPTIONS = (
    "高耸结构设计标准GB50135-2019",
    "架空输电线路杆塔结构设计技术规程 DL/T5486-2020",
)
def _design_code_short(name: str) -> str:
    """规范全称 -> 简称（用于输出与计算书标题）。"""
    if not name:
        return "高耸规"
    if "高耸" in name:
        return "高耸规"
    if "架空" in name or "杆塔" in name:
        return "杆塔规"
    return name[:3] + "规" if len(name) >= 3 else name


def run_optimization_worker(params: dict, log_queue: queue.Queue) -> None:
    """在后台线程中执行与 flange_design.main() 相同的优化流程，print 写入 log_queue。"""
    class QueueWriter:
        def __init__(self, q):
            self._q = q
        def write(self, s):
            if s and s.strip():
                self._q.put(s.strip())
        def flush(self):
            pass

    old_stdout = sys.stdout
    sys.stdout = QueueWriter(log_queue)
    try:
        _run_pipeline(params)
    except Exception as e:
        log_queue.put(f"[错误] {type(e).__name__}: {e}")
    finally:
        sys.stdout = old_stdout
    log_queue.put(SENTINEL)


def run_verification_worker(params: dict, log_queue: queue.Queue) -> None:
    """验算模式：仅按当前输入运行验算，不进行优化；print 写入 log_queue，最后放入 report_context。"""
    class QueueWriter:
        def __init__(self, q):
            self._q = q
        def write(self, s):
            if s and s.strip():
                self._q.put(s.strip())
        def flush(self):
            pass

    old_stdout = sys.stdout
    sys.stdout = QueueWriter(log_queue)
    try:
        _run_verification_only(params)
    except Exception as e:
        log_queue.put(f"[错误] {type(e).__name__}: {e}")
    finally:
        sys.stdout = old_stdout
    log_queue.put(SENTINEL)


def _run_verification_only(params: dict) -> None:
    """验算模式：根据手动输入的荷载、材料、构件几何运行三项验算，输出不合格信息，并组装 report_context。"""
    from core.ga.problem import DesignVars

    M = float(params["design_bending_moment"])
    N = float(params["design_axial_force"])
    bolt_grade = get_bolt_grade_internal(
        params["bolt_category"].strip(),
        params["bolt_grade_in_category"].strip(),
    ) or "高强-8.8级"
    steel_grade = params["steel_grade"].strip() or "Q355"
    pipe_diameter = float(params["pipe_diameter"])
    util_economy = float(params["utilization_limit_economy"])
    util_safety = float(params["utilization_limit_safety"])
    design_mode_str = params["design_mode"]
    design_mode = DesignMode.SAFETY if design_mode_str in ("safety", "安全") else DesignMode.ECONOMY
    utilization_limit = util_safety if design_mode == DesignMode.SAFETY else util_economy
    stiffener_cut = float(params["stiffener_cut_mm"]) if params.get("stiffener_cut_mm") else 20.0
    design_code = (params.get("design_code") or "").strip() or DESIGN_CODE_OPTIONS[0]
    code_short = _design_code_short(design_code)
    w_util = params.get("w_util")
    w_weight = params.get("w_weight")
    bolt_centering = params.get("bolt_centering", False)
    ref_weight = params.get("reference_weight_kg")
    reference_weight_kg = float(ref_weight) if ref_weight is not None else (500.0 if design_mode == DesignMode.SAFETY else 300.0)

    n = int(params["verify_n"])
    d = float(params["verify_d"])
    R = int(params["verify_R"])
    R1 = int(params["verify_R1"])
    t_flange_val = params["verify_t_flange"]
    t_flange_ceil = int(t_flange_val) if t_flange_val is not None else None
    h = int(params["verify_h"])
    t_stiff_int = int(params["verify_t"])

    inputs = DesignInputs(design_bending_moment=M, design_axial_force=N)
    materials = MaterialSpec(bolt_grade=bolt_grade, steel_grade=steel_grade)
    # 权重规则：应力项=1，重量项=参考质量，位置项=管径或0(居中关闭)
    w_center_val = float(pipe_diameter) if bolt_centering else 0.0
    if w_util is not None and w_weight is not None:
        weights = ObjectiveWeights(w_util=float(w_util), w_weight=float(w_weight), w_center=w_center_val)
    else:
        weights = ObjectiveWeights(w_util=1.0, w_weight=reference_weight_kg, w_center=w_center_val)

    B_calc = R - pipe_diameter / 2.0
    e_calc = R1 - pipe_diameter / 2.0

    problem = ProblemDefinition(
        inputs=inputs,
        materials=materials,
        weights=weights,
        utilization_limit=utilization_limit,
        pipe_diameter_mm=pipe_diameter,
        flange_plate_thickness=float(t_flange_ceil) if t_flange_ceil is not None else None,
        stiffener_B=B_calc,
        stiffener_e=e_calc,
        stiffener_cut_mm=stiffener_cut,
        design_code=design_code,
        reference_weight_kg=reference_weight_kg,
        seed=42,
    )
    material_helper = MaterialHelper(materials)
    x = DesignVars(n=n, d=d, R=R, R1=R1, h=h, t=t_stiff_int)
    from core.ga.placeholders import FlangeRibWeightEvaluator
    weight_eval_ver = FlangeRibWeightEvaluator(material_helper=material_helper)
    weight_value = weight_eval_ver.evaluate_weight(problem, x)
    weight_half_bolts = weight_eval_ver.evaluate_weight_half_bolts(problem, x)

    print("\n" + "=" * 80)
    print("  验算结果")
    print("=" * 80)
    print("\n>>> 最优设计方案（当前输入）")
    print(f"  螺栓数量 n        = {x.n} 个")
    print(f"  螺栓直径 d        = {x.d:.0f} mm (M{x.d:.0f})")
    print(f"  法兰盘外径 R      = {R} mm")
    print(f"  螺栓圆半径 R1     = {R1} mm")
    print(f"  法兰盘厚度 t_flange = {t_flange_ceil} mm" if t_flange_ceil is not None else "  法兰盘厚度 t_flange = N/A")
    print(f"  加劲肋高度 h      = {x.h} mm")
    print(f"  加劲肋厚度 t      = {t_stiff_int} mm")
    print(f"  方案总质量 W      = {weight_value:.2f} kg")
    print(f"  半数螺栓计列质量 W_half = {weight_half_bolts:.2f} kg")

    print("\n>>> 验算结果")
    if is_tower_code(design_code):
        problem_tower = replace(problem, flange_plate_thickness=float(t_flange_ceil)) if t_flange_ceil is not None else problem
        all_ok_ver, ver_details = run_tower_verification(problem_tower, x, material_helper)
        det_bolt = ver_details.get("bolt", {})
        det_flange = ver_details.get("flange", {})
        det_stiff = ver_details.get("stiffener", {})
        ok_bolt = det_bolt.get("is_ok", False)
        ok_flange = det_flange.get("is_ok", True) if not det_flange.get("skipped") else True
        ok_stiff = det_stiff.get("skipped", True) or det_stiff.get("is_ok", True)
        skipped_f = det_flange.get("skipped", True)
        skipped_s = det_stiff.get("skipped", True)
        utilization_flange_display = det_flange.get("utilization_flange", 0.0) if not skipped_f else 0.0
        print(f"  [螺栓承载力 杆塔规7.3.1-2] {'通过' if ok_bolt else '不通过'}")
        _ecc_mn = det_bolt.get("ecc_M_div_N_mm")
        _thr = det_bolt.get("ecc_threshold_08r2") or 0.0
        _r2 = det_bolt.get("ecc_r2") or 0.0
        _axis_08 = det_bolt.get("axis_at_08r2", False)
        if _ecc_mn is not None and _r2 > 0:
            _ecc_type = "大偏心" if _axis_08 else "小偏心"
            print(f"    偏心类型  = {_ecc_type}")
            print(f"    计算依据  = e = M/N = {_ecc_mn:.2f} mm，0.8×r₂ = {_thr:.2f} mm（r₂ = D/2 = {_r2:.2f} mm）；e {'≥' if _axis_08 else '<'} 0.8×r₂，故为{_ecc_type}，旋转轴在{'0.8×r₂' if _axis_08 else '管心'}。")
            print(f"    计算取螺栓 = 远离旋转轴一侧（Y₁ 为距旋转轴最远，该螺栓拉力最大，按 N_max^b 验算）。")
        else:
            print(f"    偏心类型  = 小偏心（N≈0 或 r₂=0 时取旋转轴在管心）")
            print(f"    计算取螺栓 = 远离旋转轴（管心）一侧，Y₁ 最大，该螺栓拉力最大。")
        print(f"    N_max^b = {det_bolt.get('N_max_b', 0)/1000:.2f} kN")
        print(f"    N_f^b   = {det_bolt.get('N_f_b', 0)/1000:.2f} kN")
        _d_std = det_bolt.get("bolt_diameter_standard")
        if _d_std is not None and det_bolt.get("A_s") is not None:
            print(f"    按螺栓表内规格 M{_d_std:.0f} 验算（有效直径对应 A_s = {det_bolt.get('A_s'):.2f} mm²）")
        print(f"    应力比  = {det_bolt.get('utilization', 0):.3f} (限值 {utilization_limit:.2f})")
        if not skipped_f:
            print(f"  [法兰板抗弯 杆塔规7.3.1-3～5] {'通过' if ok_flange else '不通过'}")
            print(f"    Lx        = {det_flange.get('Lx', 0):.2f} mm，Ly = {det_flange.get('Ly', 0):.2f} mm，Ly/Lx = {det_flange.get('ly_over_lx', 0):.4f}，β = {det_flange.get('beta', 0):.4f}（表7.3.1）")
            if det_flange.get("ly_lx_below_035"):
                print(f"    提示：Ly/Lx < 0.35，按表7.3.1中0.35对应值计算。")
            print(f"    Mmax      = {det_flange.get('Mmax', 0):.2f} N·mm/mm")
            print(f"    t_required = {det_flange.get('t_required', 0):.2f} mm")
            print(f"    t_flange  = {t_flange_ceil} mm (进1法取整采用)" if t_flange_ceil is not None else f"    t_flange  = {det_flange.get('t_flange', 0):.2f} mm")
            _u_limit_f = det_flange.get("utilization_limit") if det_flange.get("utilization_limit") is not None else utilization_limit
            print(f"    应力比    = {utilization_flange_display:.3f} (限值 {_u_limit_f:.2f})")
        else:
            print(f"  [法兰板抗弯 杆塔规7.3.1-3～5] {det_flange.get('message', '跳过')}")
        if skipped_s:
            print(f"  [加劲板验算 杆塔规7.3.1-6～8及焊缝] {det_stiff.get('message', '跳过')}")
        else:
            print(f"  [加劲板验算 杆塔规7.3.1-6～8及焊缝] {'通过' if ok_stiff else '不通过'}")
            if det_stiff.get("ly_lx_below_035"):
                print(f"    提示：Ly/Lx < 0.35，按表7.3.1中0.35对应值计算。")
            f_eff_s = det_stiff.get("f_eff", 0)
            f_w_s = det_stiff.get("f_w", 0)
            u_limit_s = det_stiff.get("utilization_limit", 0)
            print(f"    应力比限值（经济/安全模式）= {u_limit_s:.2f}；f_eff = f_w×限值 = {f_w_s:.2f}×{u_limit_s:.2f} = {f_eff_s:.2f} MPa")
            if det_stiff.get("sigma_side") is not None:
                dr_s = det_stiff.get("design_resistance", 0)
                f_v_s = det_stiff.get("f_v", 0)
                print(f"    加劲板板材强度（7.3.1-6～8）：")
                print(f"      侧面正应力 σ = {det_stiff.get('sigma_side', 0):.2f} MPa (限值 f_y/γ_R = {dr_s:.2f})")
                print(f"      侧面剪应力 τ = {det_stiff.get('tau_side', 0):.2f} MPa (限值 f_v = {f_v_s:.2f})")
                print(f"      底面正应力 σ = {det_stiff.get('sigma_bottom', 0):.2f} MPa (限值 f_y/γ_R = {dr_s:.2f})")
            u_weld = det_stiff.get("utilization_weld")
            if u_weld is not None:
                print(f"    焊缝应力比（max(应力/f_w)）= {u_weld:.3f} (限值 {u_limit_s:.2f})")
            print(f"    竖向剪应力 τ_I  = {det_stiff.get('tau_I', 0):.2f} MPa (限值 {f_eff_s:.2f})")
            print(f"    竖向弯应力 σ_f  = {det_stiff.get('sigma_f', 0):.2f} MPa (限值 {f_eff_s:.2f})")
            print(f"    竖向组合应力     = {det_stiff.get('sigma_eq', 0):.2f} MPa (限值 {1.1*f_eff_s:.2f})")
            print(f"    水平正应力 σ_I  = {det_stiff.get('sigma_I', 0):.2f} MPa (限值 {f_eff_s:.2f})")
    else:
        ok_bolt, det_bolt = check_bolt_strength(problem, x, material_helper)
        print(f"  [螺栓承载力 {code_short}5.9.2-1] {'通过' if ok_bolt else '不通过'}")
        print(f"    N_max^b = {det_bolt['N_max_b']/1000:.2f} kN")
        print(f"    N_f^b   = {det_bolt['N_f_b']/1000:.2f} kN")
        _d_std = det_bolt.get("bolt_diameter_standard")
        if _d_std is not None and det_bolt.get("A_s") is not None:
            print(f"    按螺栓表内规格 M{_d_std:.0f} 验算（有效直径对应 A_s = {det_bolt.get('A_s'):.2f} mm²）")
        print(f"    应力比  = {det_bolt['utilization']:.3f} (限值 {utilization_limit:.2f})")

        ok_flange = True
        det_flange = {"skipped": True}
        utilization_flange_display = 0.0
        skipped_f = True
        skipped_s = True
        if t_flange_ceil is not None:
            problem_f = replace(problem, flange_plate_thickness=float(t_flange_ceil))
            ok_flange, det_flange = check_flange_bending(problem_f, x, material_helper)
            skipped_f = det_flange.get("skipped", True) or "error" in det_flange or "Mmax" not in det_flange
            if not skipped_f:
                Mmax = det_flange.get("Mmax")
                f_steel = det_flange.get("f")
                if Mmax is not None and f_steel and t_flange_ceil:
                    utilization_flange_display = (5.0 * Mmax) / (f_steel * (t_flange_ceil ** 2))
                print(f"  [法兰板抗弯 {code_short}5.9.2-2～4] {'通过' if ok_flange else '不通过'}")
                if det_flange.get("a_over_b_below_035"):
                    print(f"    提示：a/b < 0.35，按表5.9.2中0.35对应值计算。")
                if Mmax is not None:
                    print(f"    Mmax        = {det_flange.get('Mmax', 0):.2f} N·mm/mm")
                    print(f"    t_required  = {det_flange.get('t_required', 0):.2f} mm")
                print(f"    t_flange    = {t_flange_ceil} mm")
                print(f"    应力比      = {utilization_flange_display:.3f}")
            else:
                msg = det_flange.get("error") or det_flange.get("message") or "跳过"
                print(f"  [法兰板抗弯 {code_short}5.9.2-2～4] {msg}")
        else:
            print(f"  [法兰板抗弯 {code_short}5.9.2-2～4] 未输入法兰板厚度，跳过")

        ok_stiff, det_stiff = check_stiffener_weld(problem, x, material_helper)
        skipped_s = det_stiff.get("skipped", True) or "error" in det_stiff
        if not skipped_s and det_stiff.get("f_eff") is not None:
            f_eff = det_stiff.get("f_eff", 0)
            f_w = det_stiff.get("f_w", 0)
            u_limit = det_stiff.get("utilization_limit", 0)
            u_weld = det_stiff.get("utilization_weld")
            print(f"  [加劲板焊缝 {code_short}5.9.2-5～8] {'通过' if ok_stiff else '不通过'}")
            if det_stiff.get("a_over_b_below_035"):
                print(f"    提示：a/b < 0.35，按表5.9.2中0.35对应值计算。")
            print(f"    应力比限值（经济/安全模式）= {u_limit:.2f}；f_eff = f_w×限值 = {f_w:.2f}×{u_limit:.2f} = {f_eff:.2f} MPa")
            if u_weld is not None:
                print(f"    焊缝应力比（max(应力/f_w)）= {u_weld:.3f} (限值 {u_limit:.2f})")
            print(f"    竖向剪应力 τ_I  = {det_stiff.get('tau_I', 0):.2f} MPa (限值 {f_eff:.2f})")
            print(f"    竖向弯应力 σ_f  = {det_stiff.get('sigma_f', 0):.2f} MPa (限值 {f_eff:.2f})")
            print(f"    竖向组合应力     = {det_stiff.get('sigma_eq', 0):.2f} MPa (限值 {1.1*f_eff:.2f})")
            print(f"    水平正应力 σ_I  = {det_stiff.get('sigma_I', 0):.2f} MPa (限值 {f_eff:.2f})")
        else:
            msg = det_stiff.get("error") or det_stiff.get("message") or "跳过"
            print(f"  [加劲板焊缝 {code_short}5.9.2-5～8] {msg}")

    all_ok = ok_bolt and (ok_flange if not skipped_f else True) and (ok_stiff if not skipped_s else True)
    if not all_ok:
        print()
        print("  [不合格] 上述验算中存在不通过项，请调整参数后重新验算。")
    else:
        print()
        print("  所有验算项均通过。")

    w_ref = getattr(problem, "reference_weight_kg", None) or 100.0

    # 目标函数各项（与优化时定义一致，用于计算书）
    utils_list = [det_bolt["utilization"]]
    if not skipped_f:
        utils_list.append(utilization_flange_display)
    if not skipped_s and det_stiff.get("utilization_weld") is not None:
        utils_list.append(det_stiff["utilization_weld"])
    util_term_ver = sum((u - 1.0) ** 2 for u in utils_list) / len(utils_list) if utils_list else 0.0
    weight_term_ver = (weight_value / w_ref) ** 2 if w_ref and w_ref > 0 else 0.0
    r_inner = pipe_diameter / 2.0
    R1_ideal = 0.5 * (r_inner + R)
    span = float(R) - r_inner
    center_term_ver = ((R1 - R1_ideal) / span) ** 2 if span > 0 else 0.0
    O_ver = weights.w_util * util_term_ver + weights.w_weight * weight_term_ver + weights.w_center * center_term_ver

    report_context = {
        "design_condition": {
            "M": M, "N": N, "D": pipe_diameter,
            "design_code": design_code,
            "bolt_category": params.get("bolt_category", ""),
            "bolt_grade": params.get("bolt_grade_in_category", ""),
            "steel_grade": steel_grade,
            "utilization_limit": utilization_limit,
            "design_mode": "安全" if design_mode_str in ("safety", "安全") else "经济",
        },
        "best_design": {
            "n": x.n, "d": x.d, "R": R, "R1": R1,
            "t_flange": t_flange_ceil, "h": x.h, "t": t_stiff_int,
        },
        "verification": {
            "bolt": {
                "ok": ok_bolt,
                "formula_ref": det_bolt.get("formula_ref"),
                "axis_at_08r2": det_bolt.get("axis_at_08r2"),
                "ecc_r2": det_bolt.get("ecc_r2"),
                "ecc_M_div_N_mm": det_bolt.get("ecc_M_div_N_mm"),
                "ecc_threshold_08r2": det_bolt.get("ecc_threshold_08r2"),
                "N_max_b": det_bolt["N_max_b"], "N_f_b": det_bolt["N_f_b"],
                "utilization": det_bolt["utilization"], "utilization_limit": utilization_limit,
                "N_bending": det_bolt.get("N_bending"), "N_axial": det_bolt.get("N_axial"),
                "y_n": det_bolt.get("y_n"), "sum_y_squared": det_bolt.get("sum_y_squared"),
                "f_tb": det_bolt.get("f_tb"), "A_s": det_bolt.get("A_s"),
            },
            "flange": {
                "ok": ok_flange, "skipped": det_flange.get("skipped", True),
                "Mmax": det_flange.get("Mmax", 0), "t_required": det_flange.get("t_required", 0),
                "t_flange": t_flange_ceil, "utilization_flange": utilization_flange_display,
                "a": det_flange.get("a"), "b1": det_flange.get("b1"), "b2": det_flange.get("b2"), "b": det_flange.get("b"),
                "a_over_b": det_flange.get("a_over_b"), "N_tmax": det_flange.get("N_tmax"),
                "q": det_flange.get("q"), "m_b": det_flange.get("m_b"), "f": det_flange.get("f"),
                "utilization_limit": det_flange.get("utilization_limit"), "f_eff": det_flange.get("f_eff"),
                "formula_ref": det_flange.get("formula_ref"),
                "Lx": det_flange.get("Lx"), "Ly": det_flange.get("Ly"), "ly_over_lx": det_flange.get("ly_over_lx"),
                "beta": det_flange.get("beta"), "f_y": det_flange.get("f_y"), "gamma_R": det_flange.get("gamma_R"),
            },
            "stiffener": {
                "ok": ok_stiff, "skipped": det_stiff.get("skipped", True),
                "f_eff": det_stiff.get("f_eff", 0), "f_w": det_stiff.get("f_w", 0),
                "utilization_limit": det_stiff.get("utilization_limit", 0),
                "utilization_weld": det_stiff.get("utilization_weld"),
                "tau_I": det_stiff.get("tau_I", 0), "sigma_f": det_stiff.get("sigma_f", 0),
                "sigma_eq": det_stiff.get("sigma_eq", 0), "sigma_I": det_stiff.get("sigma_I", 0),
                "alpha": det_stiff.get("alpha"), "N_tmax": det_stiff.get("N_tmax") or det_stiff.get("N_tmax_b"),
                "F": det_stiff.get("F") or det_stiff.get("P"),
                "S": det_stiff.get("S"), "S1": det_stiff.get("S1") or det_stiff.get("S"), "S2": det_stiff.get("S2") or det_stiff.get("S"),
                "h_eff": det_stiff.get("h_eff"), "B_eff": det_stiff.get("B_eff"),
                "sigma_side": det_stiff.get("sigma_side"), "tau_side": det_stiff.get("tau_side"),
                "sigma_bottom": det_stiff.get("sigma_bottom"), "design_resistance": det_stiff.get("design_resistance"),
                "f_v": det_stiff.get("f_v"), "plate_ok": det_stiff.get("plate_ok"),
            },
        },
        "verification_all_ok": all_ok,
        "weight": {
            "W": weight_value, "W_ref": w_ref,
            "W_half_bolts": weight_half_bolts,
            "w_util": weights.w_util, "w_weight": weights.w_weight, "w_center": weights.w_center,
            "O": O_ver,
            "util_term": util_term_ver,
            "weight_term": weight_term_ver,
            "center_term": center_term_ver,
            "center_value": R1_ideal,
        },
        "geometry": {
            "R": R, "R1": R1,
            "B": B_calc, "e": e_calc,
            "L": 4 * t_flange_ceil if t_flange_ceil else "N/A", "t": t_stiff_int,
        },
        "convergence_image_bytes": None,
    }
    q = params.get("_log_queue")
    if q is not None:
        q.put(("report_context", report_context))

    print("\n" + "=" * 80)
    print("  验算完成")
    print("=" * 80)
    print()


def _run_pipeline(params: dict) -> None:
    """与 flange_design.main() 核心流程一致，参数来自 params 字典。"""
    M = float(params["design_bending_moment"])
    N = float(params["design_axial_force"])
    bolt_grade = get_bolt_grade_internal(
        params["bolt_category"].strip(),
        params["bolt_grade_in_category"].strip(),
    ) or "高强-8.8级"  # 高强螺栓 8.8级 为默认
    steel_grade = params["steel_grade"].strip() or "Q355"
    pipe_diameter = float(params["pipe_diameter"])
    util_economy = float(params["utilization_limit_economy"])
    util_safety = float(params["utilization_limit_safety"])
    design_mode_str = params["design_mode"]
    design_mode = DesignMode.SAFETY if design_mode_str in ("safety", "安全") else DesignMode.ECONOMY
    w_util = params["w_util"]
    w_weight = params["w_weight"]
    bolt_centering = params["bolt_centering"]
    min_bolt = params["min_bolt_count"]
    max_bolt = params["max_bolt_count"]
    ref_weight = params["reference_weight_kg"]
    stiffener_cut = float(params["stiffener_cut_mm"]) if params.get("stiffener_cut_mm") else 20.0
    design_code = (params.get("design_code") or "").strip() or DESIGN_CODE_OPTIONS[0]
    code_short = _design_code_short(design_code)
    pop_size = int(params["population_size"])
    generations = int(params["generations"])
    step_R = _parse_optional_float(params.get("step_R")) or 5.0
    step_R1 = _parse_optional_float(params.get("step_R1")) or 5.0
    step_R = max(0.5, float(step_R))
    step_R1 = max(0.5, float(step_R1))
    use_de = params.get("solver", "de") == "de"
    de_F = _parse_optional_float(params.get("de_F")) or 0.8
    de_CR = _parse_optional_float(params.get("de_CR")) or 0.9
    de_F = max(0.1, min(2.0, float(de_F)))
    de_CR = max(0.0, min(1.0, float(de_CR)))
    stop_mode = params.get("stop_mode", "convergence")
    convergence_patience = 50
    if stop_mode == "convergence":
        try:
            convergence_patience = int(params.get("convergence_patience", 50))
            if convergence_patience < 50:
                convergence_patience = 50
        except (TypeError, ValueError):
            convergence_patience = 50

    # 高级选项中的种群规模、迭代代数直接用于运行，不自动覆盖，保证与界面输入一致
    num_bolt_options = 0
    if min_bolt is not None and max_bolt is not None:
        min_b = min_bolt if min_bolt % 2 == 0 else min_bolt + 1
        max_b = max_bolt if max_bolt % 2 == 0 else max_bolt - 1
        num_bolt_options = max(0, (max_b - min_b) // 2 + 1)

    inputs = DesignInputs(design_bending_moment=M, design_axial_force=N)
    materials = MaterialSpec(bolt_grade=bolt_grade, steel_grade=steel_grade)
    utilization_limit = util_safety if design_mode == DesignMode.SAFETY else util_economy
    reference_weight_kg = float(ref_weight) if ref_weight is not None else (500.0 if design_mode == DesignMode.SAFETY else 300.0)
    # 权重规则：应力项=1，重量项=参考质量，位置项=管径或0(居中关闭)
    w_center_val = float(pipe_diameter) if bolt_centering else 0.0
    if w_util is not None and w_weight is not None:
        weights = ObjectiveWeights(w_util=float(w_util), w_weight=float(w_weight), w_center=w_center_val)
    else:
        weights = ObjectiveWeights(w_util=1.0, w_weight=reference_weight_kg, w_center=w_center_val)

    if min_bolt is not None and (min_bolt < 4 or min_bolt > 32):
        raise ValueError(f"螺栓数下限须在 4～32 之间，当前输入为 {min_bolt}")
    if max_bolt is not None and (max_bolt < 4 or max_bolt > 32):
        raise ValueError(f"螺栓数上限须在 4～32 之间，当前输入为 {max_bolt}")
    if min_bolt is not None and max_bolt is not None and min_bolt > max_bolt:
        raise ValueError(f"螺栓数下限不得大于上限：下限={min_bolt}，上限={max_bolt}")

    problem = ProblemDefinition(
        inputs=inputs,
        materials=materials,
        weights=weights,
        utilization_limit=utilization_limit,
        design_mode=design_mode,
        pipe_diameter_mm=pipe_diameter,
        min_bolt_count=min_bolt,
        max_bolt_count=max_bolt,
        reference_weight_kg=reference_weight_kg,
        stiffener_cut_mm=stiffener_cut,
        design_code=design_code,
        seed=42,
    )

    base_checker = BasicRuleChecker()
    material_helper = MaterialHelper(materials)
    bolt_checker = BoltStrengthChecker(material_helper)
    flange_checker = FlangeBendingChecker(material_helper)
    stiffener_checker = StiffeningPlateChecker(material_helper)

    class CombinedChecker:
        def check(self, problem_, x):
            return (
                base_checker.check(problem_, x)
                + bolt_checker.check(problem_, x)
                + flange_checker.check(problem_, x)
                + stiffener_checker.check(problem_, x)
            )

    checker = CombinedChecker()
    util_eval = PlaceholderUtilizationEvaluator(material_helper=material_helper)
    weight_eval = FlangeRibWeightEvaluator(material_helper=material_helper)
    objective = Objective(
        problem=problem,
        checker=checker,
        util_eval=util_eval,
        weight_eval=weight_eval,
    )

    rules = SamplingRules()
    sampler = InitialSampler(
        rules=rules,
        seed=problem.seed,
        r=pipe_diameter / 2.0,
        bolt_grade=bolt_grade,
        min_bolt_count=min_bolt,
        max_bolt_count=max_bolt,
    )
    if use_de:
        de_config = DEConfig(
            population_size=pop_size,
            generations=generations,
            F=de_F,
            CR=de_CR,
            stop_mode=stop_mode,
            convergence_patience=convergence_patience,
            seed=problem.seed,
        )
        engine = DEEngine(
            problem=problem,
            objective=objective,
            sampler=sampler,
            checker=checker,
            rules=rules,
            config=de_config,
            logger=None,
        )
    else:
        elite_ratio = 0.15 if num_bolt_options > 10 else (0.12 if num_bolt_options <= 8 else 0.1)
        config = GAConfig(
            population_size=pop_size,
            generations=generations,
            elite_ratio=elite_ratio,
            mutate_R_sigma=float(step_R),
            mutate_R1_sigma=float(step_R1),
            stop_mode=stop_mode,
            convergence_patience=convergence_patience,
            seed=problem.seed,
        )
        engine = GAEngine(
            problem=problem,
            objective=objective,
            sampler=sampler,
            checker=checker,
            rules=rules,
            config=config,
            logger=None,
        )
    result = engine.run()

    # 收敛曲线：不保存到固定路径，仅写入计算书（生成计算书时嵌入）
    convergence_image_bytes = None
    try:
        import io
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        gens = list(range(len(result.history_best)))
        plt.figure(figsize=(8, 5))
        plt.plot(gens, result.history_best, "b-", linewidth=1.5, label="Best O")
        plt.xlabel("Iteration (generation)")
        plt.ylabel("Objective value O")
        plt.title("DE: Best Objective vs. Iteration" if use_de else "GA: Best Objective vs. Iteration")
        plt.grid(True, alpha=0.3)
        plt.legend()
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=150)
        plt.close()
        buf.seek(0)
        convergence_image_bytes = buf.read()
    except Exception:
        pass

    # 完整结果输出到 log（与 flange_design 一致：验算通过与否、应力比、目标函数分析）
    print("\n" + "=" * 80)
    print("  优化结果")
    print("=" * 80)
    num_gens = len(result.history_best)
    print(f"  迭代代数 = {num_gens}")
    if result.best_breakdown.violations:
        print("\n[警告] 最优方案仍有约束违反:")
        for v in result.best_breakdown.violations:
            print(f"  - {v.code}: {v.message}")
        print(f"\n目标函数值 = {result.best_f:.4e}（含惩罚）")
    else:
        x = result.best_x
        B_calc = x.R - pipe_diameter / 2.0
        e_calc = x.R1 - pipe_diameter / 2.0
        # 塔规：γ_R 表仅支持 t≤40 或 40<t≤100，用 40 mm 获取 t_required；高耸规用 1000 仅取 t_required
        flange_thickness_for_t_req = 40.0 if is_tower_code(design_code) else 1000.0
        problem_temp = ProblemDefinition(
            inputs=inputs,
            materials=materials,
            weights=weights,
            utilization_limit=utilization_limit,
            pipe_diameter_mm=pipe_diameter,
            flange_plate_thickness=flange_thickness_for_t_req,
            stiffener_B=B_calc,
            stiffener_e=e_calc,
            design_code=design_code,
            seed=42,
        )
        if is_tower_code(design_code):
            _, ver_details_temp = run_tower_verification(problem_temp, x, material_helper)
            det_f = ver_details_temp.get("flange", {})
            t_required = det_f.get("t_required") if not det_f.get("skipped") and not det_f.get("error") else None
        else:
            ok_f, det_f = check_flange_bending(problem_temp, x, material_helper)
            t_required = det_f.get("t_required") if not det_f.get("skipped") else None
        t_flange_ceil = int(math.ceil(t_required)) if t_required is not None and t_required > 0 else None
        R_ceil = int(math.ceil(x.R))
        R1_ceil = int(math.ceil(x.R1))
        t_min_stiff = int(math.floor(x.h / 15.0)) + 1
        t_stiff_int = max(int(math.ceil(x.t)), t_min_stiff)

        # 用与微调验算一致的取整方案（R_ceil, R1_ceil, t_flange_ceil, t_stiff_int, 标准螺栓d）重新计算质量，保证优化后显示的 W 与微调验算一致
        d_rounded = get_nearest_standard_diameter(float(x.d)) or float(x.d)
        x_rounded = DesignVars(n=x.n, d=d_rounded, R=R_ceil, R1=R1_ceil, h=int(round(x.h)), t=t_stiff_int)
        problem_for_weight = replace(
            problem_temp,
            flange_plate_thickness=float(t_flange_ceil) if t_flange_ceil else None,
            stiffener_B=R_ceil - pipe_diameter / 2.0,
            stiffener_e=R1_ceil - pipe_diameter / 2.0,
            stiffener_cut_mm=stiffener_cut,
        )
        weight_display = weight_eval.evaluate_weight(problem_for_weight, x_rounded)
        weight_half_bolts_display = weight_eval.evaluate_weight_half_bolts(problem_for_weight, x_rounded)

        # 验算采用与“最优设计方案”一致的取整值
        problem_for_ver = problem_for_weight  # 已含 t_flange_ceil、R_ceil/R1_ceil 对应的 B/e、stiffener_cut_mm
        if is_tower_code(design_code):
            all_ok_ver, ver_details = run_tower_verification(problem_for_ver, x_rounded, material_helper)
            det_bolt = ver_details.get("bolt", {})
            det_flange = ver_details.get("flange", {})
            det_stiff = ver_details.get("stiffener", {})
            ok_bolt = det_bolt.get("is_ok", False)
            ok_flange = det_flange.get("is_ok", True) if not det_flange.get("skipped") else True
            ok_stiff = det_stiff.get("skipped", True) or det_stiff.get("is_ok", True)
            skipped_f = det_flange.get("skipped", True)
            skipped_s = det_stiff.get("skipped", True)
            utilization_flange_display = det_flange.get("utilization_flange", 0.0) if not skipped_f else 0.0
        else:
            if t_flange_ceil is not None and t_flange_ceil > 0:
                ok_flange, det_flange = check_flange_bending(problem_for_ver, x_rounded, material_helper)
            else:
                ok_flange, det_flange = ok_f, det_f
            ok_bolt, det_bolt = check_bolt_strength(problem_for_ver, x_rounded, material_helper)
            ok_stiff, det_stiff = check_stiffener_weld(problem_for_ver, x_rounded, material_helper)
            skipped_f = det_flange.get("skipped", True) or "error" in det_flange or "Mmax" not in det_flange
            skipped_s = det_stiff.get("skipped", True) or "error" in det_stiff
            utilization_flange_display = 0.0
            if not skipped_f:
                Mmax = det_flange.get("Mmax")
                f_steel = det_flange.get("f")
                if Mmax is not None and f_steel and t_flange_ceil and t_flange_ceil > 0:
                    utilization_flange_display = (5.0 * Mmax) / (f_steel * (t_flange_ceil ** 2))
                else:
                    utilization_flange_display = det_flange.get("utilization_flange", 0.0)

        print("\n>>> 最优设计方案")
        print(f"  螺栓数量 n        = {x_rounded.n} 个")
        print(f"  螺栓直径 d        = {x_rounded.d:.0f} mm (M{x_rounded.d:.0f})")
        print(f"  法兰盘外径 R      = {R_ceil} mm")
        print(f"  螺栓圆半径 R1     = {R1_ceil} mm")
        print(f"  法兰盘厚度 t_flange = {t_flange_ceil} mm" if t_flange_ceil is not None else "  法兰盘厚度 t_flange = N/A (无法计算)")
        print(f"  加劲肋高度 h      = {x_rounded.h} mm")
        print(f"  加劲肋厚度 t      = {x_rounded.t} mm")
        print(f"  方案总质量 W      = {weight_display:.2f} kg")
        print(f"  半数螺栓计列质量 W_half = {weight_half_bolts_display:.2f} kg")

        print("\n>>> 验算结果")
        if is_tower_code(design_code):
            print(f"  [螺栓承载力 杆塔规7.3.1-2] {'通过' if ok_bolt else '不通过'}")
            _ecc_mn = det_bolt.get("ecc_M_div_N_mm")
            _thr = det_bolt.get("ecc_threshold_08r2") or 0.0
            _r2 = det_bolt.get("ecc_r2") or 0.0
            _axis_08 = det_bolt.get("axis_at_08r2", False)
            if _ecc_mn is not None and _r2 > 0:
                _ecc_type = "大偏心" if _axis_08 else "小偏心"
                print(f"    偏心类型  = {_ecc_type}")
                print(f"    计算依据  = e = M/N = {_ecc_mn:.2f} mm，0.8×r₂ = {_thr:.2f} mm（r₂ = D/2 = {_r2:.2f} mm）；e {'≥' if _axis_08 else '<'} 0.8×r₂，故为{_ecc_type}，旋转轴在{'0.8×r₂' if _axis_08 else '管心'}。")
                print(f"    计算取螺栓 = 远离旋转轴一侧（Y₁ 为距旋转轴最远，该螺栓拉力最大，按 N_max^b 验算）。")
            else:
                print(f"    偏心类型  = 小偏心（N≈0 或 r₂=0 时取旋转轴在管心）")
                print(f"    计算取螺栓 = 远离旋转轴（管心）一侧，Y₁ 最大，该螺栓拉力最大。")
            print(f"    N_max^b = {det_bolt.get('N_max_b', 0)/1000:.2f} kN")
            print(f"    N_f^b   = {det_bolt.get('N_f_b', 0)/1000:.2f} kN")
            _d_std = det_bolt.get("bolt_diameter_standard")
            if _d_std is not None and det_bolt.get("A_s") is not None:
                print(f"    按螺栓表内规格 M{_d_std:.0f} 验算（有效直径对应 A_s = {det_bolt.get('A_s'):.2f} mm²）")
            print(f"    应力比  = {det_bolt.get('utilization', 0):.3f} (限值 {utilization_limit:.2f})")
            if not skipped_f:
                print(f"  [法兰板抗弯 杆塔规7.3.1-3～5] {'通过' if ok_flange else '不通过'}")
                print(f"    Lx        = {det_flange.get('Lx', 0):.2f} mm，Ly = {det_flange.get('Ly', 0):.2f} mm，Ly/Lx = {det_flange.get('ly_over_lx', 0):.4f}，β = {det_flange.get('beta', 0):.4f}（表7.3.1）")
                if det_flange.get("ly_lx_below_035"):
                    print(f"    提示：Ly/Lx < 0.35，按表7.3.1中0.35对应值计算。")
                print(f"    Mmax      = {det_flange.get('Mmax', 0):.2f} N·mm/mm")
                print(f"    t_required = {det_flange.get('t_required', 0):.2f} mm")
                print(f"    t_flange  = {t_flange_ceil} mm" if t_flange_ceil is not None else f"    t_flange  = {det_flange.get('t_flange', 0):.2f} mm")
                _u_limit_f = det_flange.get("utilization_limit") if det_flange.get("utilization_limit") is not None else utilization_limit
                print(f"    应力比    = {utilization_flange_display:.3f} (限值 {_u_limit_f:.2f})")
            else:
                print(f"  [法兰板抗弯 杆塔规7.3.1-3～5] {det_flange.get('message', '跳过')}")
            if skipped_s:
                print(f"  [加劲板验算 杆塔规7.3.1-6～8及焊缝] {det_stiff.get('message', '跳过')}")
            else:
                print(f"  [加劲板验算 杆塔规7.3.1-6～8及焊缝] {'通过' if ok_stiff else '不通过'}")
                if det_stiff.get("ly_lx_below_035"):
                    print(f"    提示：Ly/Lx < 0.35，按表7.3.1中0.35对应值计算。")
                f_eff_s = det_stiff.get("f_eff", 0)
                f_w_s = det_stiff.get("f_w", 0)
                u_limit_s = det_stiff.get("utilization_limit", 0)
                print(f"    应力比限值（经济/安全模式）= {u_limit_s:.2f}；f_eff = f_w×限值 = {f_w_s:.2f}×{u_limit_s:.2f} = {f_eff_s:.2f} MPa")
                if det_stiff.get("sigma_side") is not None:
                    dr_s = det_stiff.get("design_resistance", 0)
                    f_v_s = det_stiff.get("f_v", 0)
                    print(f"    加劲板板材强度（7.3.1-6～8）：")
                    print(f"      侧面正应力 σ = {det_stiff.get('sigma_side', 0):.2f} MPa (限值 f_y/γ_R = {dr_s:.2f})")
                    print(f"      侧面剪应力 τ = {det_stiff.get('tau_side', 0):.2f} MPa (限值 f_v = {f_v_s:.2f})")
                    print(f"      底面正应力 σ = {det_stiff.get('sigma_bottom', 0):.2f} MPa (限值 f_y/γ_R = {dr_s:.2f})")
                u_weld = det_stiff.get("utilization_weld")
                if u_weld is not None:
                    print(f"    焊缝应力比（max(应力/f_w)）= {u_weld:.3f} (限值 {u_limit_s:.2f})")
                print(f"    竖向剪应力 τ_I  = {det_stiff.get('tau_I', 0):.2f} MPa (限值 {f_eff_s:.2f})")
                print(f"    竖向弯应力 σ_f  = {det_stiff.get('sigma_f', 0):.2f} MPa (限值 {f_eff_s:.2f})")
                print(f"    竖向组合应力     = {det_stiff.get('sigma_eq', 0):.2f} MPa (限值 {1.1*f_eff_s:.2f})")
                print(f"    水平正应力 σ_I  = {det_stiff.get('sigma_I', 0):.2f} MPa (限值 {f_eff_s:.2f})")
        else:
            print(f"  [螺栓承载力 {code_short}5.9.2-1] {'通过' if ok_bolt else '不通过'}")
            print(f"    N_max^b = {det_bolt['N_max_b']/1000:.2f} kN")
            print(f"    N_f^b   = {det_bolt['N_f_b']/1000:.2f} kN")
            _d_std = det_bolt.get("bolt_diameter_standard")
            if _d_std is not None and det_bolt.get("A_s") is not None:
                print(f"    按螺栓表内规格 M{_d_std:.0f} 验算（有效直径对应 A_s = {det_bolt.get('A_s'):.2f} mm²）")
            print(f"    应力比  = {det_bolt['utilization']:.3f} (限值 {utilization_limit:.2f})")
            if not skipped_f:
                Mmax = det_flange.get("Mmax")
                print(f"  [法兰板抗弯 {code_short}5.9.2-2～4] {'通过' if ok_flange else '不通过'}")
                if det_flange.get("a_over_b_below_035"):
                    print(f"    提示：a/b < 0.35，按表5.9.2中0.35对应值计算。")
                if Mmax is not None:
                    print(f"    Mmax        = {det_flange.get('Mmax', 0):.2f} N·mm/mm")
                    print(f"    t_required  = {det_flange.get('t_required', 0):.2f} mm")
                print(f"    t_flange    = {t_flange_ceil} mm (进1法取整采用)" if t_flange_ceil is not None else f"    t_flange    = {det_flange.get('t_flange', 0):.2f} mm")
                t_label = f" (按 t_flange={t_flange_ceil} mm 计算)" if (t_flange_ceil is not None and t_flange_ceil > 0) else ""
                print(f"    应力比      = {utilization_flange_display:.3f}{t_label}")
            else:
                msg = det_flange.get("error") or det_flange.get("message") or "跳过"
                print(f"  [法兰板抗弯 {code_short}5.9.2-2～4] {msg}")
            if not skipped_s and det_stiff.get("f_eff") is not None:
                f_eff = det_stiff.get("f_eff", 0)
                f_w = det_stiff.get("f_w", 0)
                u_limit = det_stiff.get("utilization_limit", 0)
                u_weld = det_stiff.get("utilization_weld")
                print(f"  [加劲板焊缝 {code_short}5.9.2-5～8] {'通过' if ok_stiff else '不通过'}")
                if det_stiff.get("a_over_b_below_035"):
                    print(f"    提示：a/b < 0.35，按表5.9.2中0.35对应值计算。")
                print(f"    应力比限值（经济/安全模式）= {u_limit:.2f}；f_eff = f_w×限值 = {f_w:.2f}×{u_limit:.2f} = {f_eff:.2f} MPa")
                if u_weld is not None:
                    print(f"    焊缝应力比（max(应力/f_w)）= {u_weld:.3f} (限值 {u_limit:.2f})")
                print(f"    竖向剪应力 τ_I  = {det_stiff.get('tau_I', 0):.2f} MPa (限值 {f_eff:.2f})")
                print(f"    竖向弯应力 σ_f  = {det_stiff.get('sigma_f', 0):.2f} MPa (限值 {f_eff:.2f})")
                print(f"    竖向组合应力     = {det_stiff.get('sigma_eq', 0):.2f} MPa (限值 {1.1*f_eff:.2f})")
                print(f"    水平正应力 σ_I  = {det_stiff.get('sigma_I', 0):.2f} MPa (限值 {f_eff:.2f})")
            else:
                msg = det_stiff.get("error") or det_stiff.get("message") or "跳过"
                print(f"  [加劲板焊缝 {code_short}5.9.2-5～8] {msg}")

        all_ok = ok_bolt
        if not skipped_f:
            all_ok = all_ok and ok_flange
        if not skipped_s:
            all_ok = all_ok and ok_stiff
        if not all_ok:
            print()
            print("  [警告] 上述验算中存在不通过项，该方案不满足强度要求，不可作为合格设计使用。")
            print("        请增大种群/代数或调整约束后重新优化。")
            print()
        else:
            print()
            print("  所有验算项均通过，该方案满足强度要求。")
            print()

        # 重量与目标函数、计算得到的几何参数：不在 GUI 中显示，仅写入计算书
        w_ref = getattr(problem, "reference_weight_kg", None) or 100.0
        # 构件验算计算书上下文（含收敛曲线字节，保存计算书时嵌入 Word）
        report_context = {
            "design_condition": {
                "M": M,
                "N": N,
                "D": pipe_diameter,
                "design_code": design_code,
                "bolt_category": params.get("bolt_category", ""),
                "bolt_grade": params.get("bolt_grade_in_category", ""),
                "steel_grade": steel_grade,
                "utilization_limit": utilization_limit,
                "design_mode": "安全" if design_mode_str in ("safety", "安全") else "经济",
                "solver": "差分进化(DE)" if params.get("solver", "de") == "de" else "遗传算法(GA)",
            },
            "best_design": {
                "n": x.n,
                "d": (get_nearest_standard_diameter(float(x.d)) or float(x.d)),
                "R": R_ceil,
                "R1": R1_ceil,
                "t_flange": t_flange_ceil,
                "h": x.h,
                "t": t_stiff_int,
            },
            "verification": {
                "bolt": {
                    "ok": ok_bolt,
                    "formula_ref": det_bolt.get("formula_ref"),
                    "axis_at_08r2": det_bolt.get("axis_at_08r2"),
                    "ecc_r2": det_bolt.get("ecc_r2"),
                    "ecc_M_div_N_mm": det_bolt.get("ecc_M_div_N_mm"),
                    "ecc_threshold_08r2": det_bolt.get("ecc_threshold_08r2"),
                    "N_max_b": det_bolt["N_max_b"],
                    "N_f_b": det_bolt["N_f_b"],
                    "utilization": det_bolt["utilization"],
                    "utilization_limit": utilization_limit,
                    "N_bending": det_bolt.get("N_bending"),
                    "N_axial": det_bolt.get("N_axial"),
                    "y_n": det_bolt.get("y_n"),
                    "sum_y_squared": det_bolt.get("sum_y_squared"),
                    "f_tb": det_bolt.get("f_tb"),
                    "A_s": det_bolt.get("A_s"),
                },
                "flange": {
                    "ok": ok_flange,
                    "skipped": det_flange.get("skipped", True),
                    "Mmax": det_flange.get("Mmax", 0),
                    "t_required": det_flange.get("t_required", 0),
                    "t_flange": t_flange_ceil,
                    "utilization_flange": utilization_flange_display if not det_flange.get("skipped") else 0,
                    "a": det_flange.get("a"),
                    "b1": det_flange.get("b1"),
                    "b2": det_flange.get("b2"),
                    "b": det_flange.get("b"),
                    "a_over_b": det_flange.get("a_over_b"),
                    "N_tmax": det_flange.get("N_tmax"),
                    "q": det_flange.get("q"),
                    "m_b": det_flange.get("m_b"),
                    "f": det_flange.get("f"),
                    "utilization_limit": det_flange.get("utilization_limit"),
                    "f_eff": det_flange.get("f_eff"),
                    "formula_ref": det_flange.get("formula_ref"),
                    "Lx": det_flange.get("Lx"),
                    "Ly": det_flange.get("Ly"),
                    "ly_over_lx": det_flange.get("ly_over_lx"),
                    "beta": det_flange.get("beta"),
                    "f_y": det_flange.get("f_y"),
                    "gamma_R": det_flange.get("gamma_R"),
                },
                "stiffener": {
                    "ok": ok_stiff,
                    "skipped": det_stiff.get("skipped", True),
                    "f_eff": det_stiff.get("f_eff", 0),
                    "f_w": det_stiff.get("f_w", 0),
                    "utilization_limit": det_stiff.get("utilization_limit", 0),
                    "utilization_weld": det_stiff.get("utilization_weld"),
                    "tau_I": det_stiff.get("tau_I", 0),
                    "sigma_f": det_stiff.get("sigma_f", 0),
                    "sigma_eq": det_stiff.get("sigma_eq", 0),
                    "sigma_I": det_stiff.get("sigma_I", 0),
                    "alpha": det_stiff.get("alpha"),
                    "N_tmax": det_stiff.get("N_tmax") or det_stiff.get("N_tmax_b"),
                    "F": det_stiff.get("F") or det_stiff.get("P"),
                    "S": det_stiff.get("S"), "S1": det_stiff.get("S1") or det_stiff.get("S"), "S2": det_stiff.get("S2") or det_stiff.get("S"),
                    "h_eff": det_stiff.get("h_eff"),
                    "B_eff": det_stiff.get("B_eff"),
                    "sigma_side": det_stiff.get("sigma_side"), "tau_side": det_stiff.get("tau_side"),
                    "sigma_bottom": det_stiff.get("sigma_bottom"), "design_resistance": det_stiff.get("design_resistance"),
                    "f_v": det_stiff.get("f_v"), "plate_ok": det_stiff.get("plate_ok"),
                },
            },
            "verification_all_ok": all_ok,
            "weight": {
                "W": weight_display,
                "W_half_bolts": weight_half_bolts_display,
                "W_ref": w_ref,
                "w_util": weights.w_util,
                "w_weight": weights.w_weight,
                "w_center": weights.w_center,
                "O": result.best_f,
                "util_term": result.best_breakdown.util_term,
                "weight_term": result.best_breakdown.weight_term,
                "center_term": result.best_breakdown.center_term,
                "center_value": result.best_breakdown.center_value,
            },
            "geometry": {
                "R": R_ceil,
                "R1": R1_ceil,
                "B": R_ceil - pipe_diameter / 2.0,
                "e": R1_ceil - pipe_diameter / 2.0,
                "L": 4 * t_flange_ceil if t_flange_ceil is not None else "N/A",
                "t": t_stiff_int,
            },
            "convergence_image_bytes": convergence_image_bytes,
            "convergence_section_title": "6. DE 收敛曲线" if use_de else "6. GA 收敛曲线",
        }
        q = params.get("_log_queue")
        if q is not None:
            q.put(("report_context", report_context))

    print("\n" + "=" * 80)
    print("  设计完成")
    print("=" * 80)
    print()


def _parse_optional_int(s: str):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return int(s)
    except ValueError:
        return None


def _parse_optional_float(s: str):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _get_flange_diagram_path():
    """法兰示意图路径：打包成 exe 时从 PyInstaller 解压目录取，否则从脚本同目录或 assets 取。"""
    # PyInstaller 打包后资源在 sys._MEIPASS
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        base = sys._MEIPASS
        name = os.path.join(base, "assets", "flange_diagram.png")
        if os.path.isfile(name):
            return name
    _dir = os.path.dirname(os.path.abspath(__file__))
    for name in (os.path.join(_dir, "assets", "flange_diagram.png"), os.path.join(_dir, "flange_diagram.png")):
        if os.path.isfile(name):
            return name
    return None


def _set_windows_dpi_aware():
    """Windows 下启用 DPI 感知，减少高分辨率屏上的界面模糊。须在创建 Tk 窗口之前调用。"""
    if sys.platform != "win32":
        return
    try:
        ctypes = __import__("ctypes")
        # Windows 8.1+：Per-Monitor DPI Aware，文字与控件按物理像素绘制，更清晰
        shcore = getattr(ctypes.windll, "shcore", None)
        if shcore is not None:
            shcore.SetProcessDpiAwareness(2)  # 2 = PROCESS_PER_MONITOR_DPI_AWARE
            return
        # 旧版 Windows：仅进程级 DPI 感知
        user32 = getattr(ctypes.windll, "user32", None)
        if user32 is not None and hasattr(user32, "SetProcessDPIAware"):
            user32.SetProcessDPIAware()
    except Exception:
        pass


def build_gui():
    _set_windows_dpi_aware()
    root = tk.Tk()
    root.title("法兰盘大师 - 控制面板")
    root.geometry("1600x1180")
    root.minsize(1200, 920)

    # ----- 界面美化：仅改样式与颜色，不改布局 -----
    _bg, _fg, _accent = "#eef2f6", "#2c3e50", "#2563eb"
    _entry_bg, _btn_bg = "#ffffff", "#2563eb"
    root.configure(bg=_bg)
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    # 正文字体 10pt；标题用单独样式，字号更大且加粗，便于区分
    _font_ui = ("Microsoft YaHei UI", 10) if sys.platform == "win32" else ("TkDefaultFont", 11)
    _font_header = (_font_ui[0], 11, "bold") if sys.platform == "win32" else ("TkDefaultFont", 12, "bold")
    _fg_header = "#1e293b"
    style.configure("TFrame", background=_bg)
    style.configure("TLabel", background=_bg, foreground=_fg, font=_font_ui)
    style.configure("Header.TLabel", background=_bg, foreground=_fg_header, font=_font_header)
    style.configure("TEntry", fieldbackground=_entry_bg, foreground="#1a1a1a", insertcolor="#1a1a1a", padding=4)
    # 所有下拉框（含选中后、失焦时）统一白底，且选中文字不高亮（与正常态同色，无灰蓝底）
    style.configure(
        "TCombobox",
        background=_entry_bg,
        fieldbackground=_entry_bg,
        foreground="#1a1a1a",
        padding=4,
        arrowcolor="#2c3e50",
        selectbackground=_entry_bg,
        selectforeground="#1a1a1a",
    )
    _cb_white = [
        ("readonly", _entry_bg),
        ("!focus", _entry_bg),
        ("!disabled", _entry_bg),
        ("readonly", "!focus", _entry_bg),
    ]
    _cb_fg = [("readonly", "#1a1a1a")]
    style.map(
        "TCombobox",
        fieldbackground=_cb_white,
        background=_cb_white,
        foreground=_cb_fg,
        selectbackground=_cb_white,
        selectforeground=_cb_fg,
    )
    style.configure("TButton", background=_btn_bg, foreground="white", font=_font_ui, padding=(10, 6))
    style.map("TButton", background=[("active", "#1d4ed8"), ("pressed", "#1d4ed8")])
    style.configure("TLabelframe", background=_bg)
    style.configure("TLabelframe.Label", background=_bg, foreground=_fg_header, font=_font_header)

    # 左侧容器：上方输入区 + 左下角示意图
    left_container = ttk.Frame(root, padding=8)
    left_container.pack(side=tk.LEFT, fill=tk.Y)

    # 左侧上方：输入区
    left = ttk.Frame(left_container)
    left.pack(side=tk.TOP, fill=tk.X)

    ttk.Label(left, text="模式", style="Header.TLabel").grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 4))
    var_run_mode = tk.StringVar(value="优化设计")
    combo_run_mode = ttk.Combobox(left, textvariable=var_run_mode, values=["优化设计", "验算模式"], width=12, state="readonly")
    combo_run_mode.grid(row=1, column=0, columnspan=2, sticky=tk.W, padx=(0, 0))
    ttk.Label(left, text="计算规范", style="Header.TLabel").grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(8, 4))
    var_design_code = tk.StringVar(value=DESIGN_CODE_OPTIONS[0])
    combo_design_code = ttk.Combobox(left, textvariable=var_design_code, values=DESIGN_CODE_OPTIONS, width=38, state="readonly")
    combo_design_code.grid(row=3, column=0, columnspan=2, sticky=tk.W, padx=(0, 0))

    ttk.Label(left, text="荷载与几何", style="Header.TLabel").grid(row=4, column=0, columnspan=2, sticky=tk.W, pady=(12, 4))
    ttk.Label(left, text="设计弯矩 M (N·mm):").grid(row=5, column=0, sticky=tk.W)
    ent_M = ttk.Entry(left, width=14)
    ent_M.insert(0, "6e7")
    ent_M.grid(row=5, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(left, text="设计轴力 N (N):").grid(row=6, column=0, sticky=tk.W)
    ent_N = ttk.Entry(left, width=14)
    ent_N.insert(0, "2.0e5")
    ent_N.grid(row=6, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(left, text="管径 D (mm):").grid(row=7, column=0, sticky=tk.W)
    ent_D = ttk.Entry(left, width=14)
    ent_D.insert(0, "250")
    ent_D.grid(row=7, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(left, text="切角 S (mm):").grid(row=8, column=0, sticky=tk.W)
    var_stiff_cut = tk.StringVar(value="20")
    ent_stiff_cut = ttk.Entry(left, width=14, textvariable=var_stiff_cut)
    ent_stiff_cut.grid(row=8, column=1, sticky=tk.W, padx=(8, 0))

    ttk.Label(left, text="材料", style="Header.TLabel").grid(row=9, column=0, columnspan=2, sticky=tk.W, pady=(12, 4))
    ttk.Label(left, text="螺栓种类:").grid(row=10, column=0, sticky=tk.W)
    var_bolt_category = tk.StringVar(value=get_default_bolt_category())
    category_names = list(BOLT_CATEGORY_OPTIONS.keys())
    combo_bolt_category = ttk.Combobox(left, textvariable=var_bolt_category, values=category_names, width=14, state="readonly")
    combo_bolt_category.grid(row=10, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(left, text="螺栓等级:").grid(row=11, column=0, sticky=tk.W)
    grade_opts = get_grade_options_for_category(var_bolt_category.get())
    grade_display_list = [g[0] for g in grade_opts]
    var_bolt_grade = tk.StringVar(value=get_default_bolt_grade_display(var_bolt_category.get()) if grade_opts else "")
    combo_bolt_grade = ttk.Combobox(left, textvariable=var_bolt_grade, values=grade_display_list, width=14, state="readonly")
    combo_bolt_grade.grid(row=11, column=1, sticky=tk.W, padx=(8, 0))

    def on_bolt_category_change(*args):
        cat = var_bolt_category.get()
        opts = get_grade_options_for_category(cat)
        disp = [g[0] for g in opts]
        combo_bolt_grade["values"] = disp
        if disp:
            var_bolt_grade.set(disp[0])

    var_bolt_category.trace_add("write", on_bolt_category_change)

    ttk.Label(left, text="钢材牌号:").grid(row=12, column=0, sticky=tk.W)
    STEEL_GRADE_OPTIONS = ("Q235", "Q355", "Q390", "Q420", "Q460")
    var_steel_grade = tk.StringVar(value="Q355")
    combo_steel_grade = ttk.Combobox(left, textvariable=var_steel_grade, values=STEEL_GRADE_OPTIONS, width=10, state="readonly")
    combo_steel_grade.grid(row=12, column=1, sticky=tk.W, padx=(8, 0))

    ttk.Label(left, text="设计模式与螺栓数", style="Header.TLabel").grid(row=13, column=0, columnspan=2, sticky=tk.W, pady=(12, 4))
    ttk.Label(left, text="设计模式:").grid(row=14, column=0, sticky=tk.W)
    var_mode = tk.StringVar(value="安全")
    combo_mode = ttk.Combobox(left, textvariable=var_mode, values=["安全", "经济"], width=10, state="readonly")
    combo_mode.grid(row=14, column=1, sticky=tk.W, padx=(8, 0))
    lbl_min_bolt = ttk.Label(left, text="螺栓数下限 (空=不限制):")
    lbl_min_bolt.grid(row=15, column=0, sticky=tk.W)
    ent_min_bolt = ttk.Entry(left, width=8)
    ent_min_bolt.grid(row=15, column=1, sticky=tk.W, padx=(8, 0))
    lbl_max_bolt = ttk.Label(left, text="螺栓数上限 (空=不限制):")
    lbl_max_bolt.grid(row=16, column=0, sticky=tk.W)
    ent_max_bolt = ttk.Entry(left, width=8)
    ent_max_bolt.insert(0, "12")
    ent_max_bolt.grid(row=16, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(left, text="螺栓中置:").grid(row=17, column=0, sticky=tk.W)
    var_center = tk.StringVar(value="开")
    combo_center = ttk.Combobox(left, textvariable=var_center, values=["开", "关"], width=8, state="readonly")
    combo_center.grid(row=17, column=1, sticky=tk.W, padx=(8, 0))

    # 验算模式：构件几何（手动输入）
    verify_geom_frame = ttk.LabelFrame(left, text="验算用构件几何", padding=4)
    verify_geom_frame.grid(row=18, column=0, columnspan=2, sticky=tk.EW, pady=(8, 4))
    ttk.Label(verify_geom_frame, text="螺栓数 n:").grid(row=0, column=0, sticky=tk.W)
    ent_verify_n = ttk.Entry(verify_geom_frame, width=8)
    ent_verify_n.insert(0, "8")
    ent_verify_n.grid(row=0, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(verify_geom_frame, text="螺栓规格:").grid(row=1, column=0, sticky=tk.W)
    _verify_bolt_diameters = get_available_bolt_diameters_in_range(16.0, 60.0)
    _verify_bolt_options = [f"M{int(d)}" for d in _verify_bolt_diameters]
    combo_verify_d = ttk.Combobox(verify_geom_frame, values=_verify_bolt_options, width=8, state="readonly")
    combo_verify_d.set("M20")
    combo_verify_d.grid(row=1, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(verify_geom_frame, text="法兰盘外径 R (mm):").grid(row=2, column=0, sticky=tk.W)
    ent_verify_R = ttk.Entry(verify_geom_frame, width=8)
    ent_verify_R.insert(0, "245")
    ent_verify_R.grid(row=2, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(verify_geom_frame, text="螺栓圆半径 R1 (mm):").grid(row=3, column=0, sticky=tk.W)
    ent_verify_R1 = ttk.Entry(verify_geom_frame, width=8)
    ent_verify_R1.insert(0, "179")
    ent_verify_R1.grid(row=3, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(verify_geom_frame, text="法兰盘厚度 t_flange (mm):").grid(row=4, column=0, sticky=tk.W)
    ent_verify_t_flange = ttk.Entry(verify_geom_frame, width=8)
    ent_verify_t_flange.insert(0, "21")
    ent_verify_t_flange.grid(row=4, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(verify_geom_frame, text="加劲肋高度 h (mm):").grid(row=5, column=0, sticky=tk.W)
    ent_verify_h = ttk.Entry(verify_geom_frame, width=8)
    ent_verify_h.insert(0, "120")
    ent_verify_h.grid(row=5, column=1, sticky=tk.W, padx=(8, 0))
    ttk.Label(verify_geom_frame, text="加劲肋厚度 t (mm):").grid(row=6, column=0, sticky=tk.W)
    ent_verify_t = ttk.Entry(verify_geom_frame, width=8)
    ent_verify_t.insert(0, "9")
    ent_verify_t.grid(row=6, column=1, sticky=tk.W, padx=(8, 0))
    verify_geom_frame.grid_remove()

    def on_run_mode_change(*args):
        if var_run_mode.get() == "验算模式":
            verify_geom_frame.grid()
        else:
            verify_geom_frame.grid_remove()
        mark_inputs_changed()

    # 高级选项：用变量存储，在弹窗中编辑
    var_util_eco = tk.StringVar(value="1.0")
    var_util_safe = tk.StringVar(value="0.9")
    var_w_util = tk.StringVar(value="")
    var_w_weight = tk.StringVar(value="")
    var_ref_weight = tk.StringVar(value="")
    var_pop = tk.StringVar(value="80")
    var_gen = tk.StringVar(value="200")
    var_stop_mode = tk.StringVar(value="连续收敛代数停止")
    var_convergence_patience = tk.StringVar(value="50")
    var_step_R = tk.StringVar(value="5")
    var_step_R1 = tk.StringVar(value="5")
    var_solver = tk.StringVar(value="差分进化(DE)")
    var_de_F = tk.StringVar(value="0.8")
    var_de_CR = tk.StringVar(value="0.9")

    def open_advanced_options():
        # 打开时按当前计算模式（安全/经济）显示参考重量与重量权重，切换模式后再次打开会看到对应默认值
        is_safety = var_mode.get() == "安全"
        ref_kg_default = 500.0 if is_safety else 300.0
        other_default = 300.0 if is_safety else 500.0
        if not (var_w_util.get() or "").strip():
            var_w_util.set("1")
        # 重量权重：空则用当前模式默认；若当前值等于另一模式默认则改为当前模式默认（体现模式切换）
        ww = _parse_optional_float(var_w_weight.get())
        if ww is None or ww <= 0:
            var_w_weight.set(str(int(ref_kg_default)) if ref_kg_default == int(ref_kg_default) else str(ref_kg_default))
        elif ww == other_default:
            var_w_weight.set(str(int(ref_kg_default)) if ref_kg_default == int(ref_kg_default) else str(ref_kg_default))
        # 参考重量：空或等于另一模式默认时，显示当前模式默认
        ref_val = _parse_optional_float(var_ref_weight.get())
        if ref_val is None or ref_val <= 0 or ref_val == other_default:
            var_ref_weight.set(str(int(ref_kg_default)) if ref_kg_default == int(ref_kg_default) else str(ref_kg_default))
        adv = tk.Toplevel(root)
        adv.title("高级选项")
        adv.geometry("720x820")
        adv.transient(root)
        adv.configure(bg=_bg)
        f = ttk.Frame(adv, padding=12)
        f.pack(fill=tk.BOTH, expand=True)
        row = 0
        ttk.Label(f, text="应力比上限", style="Header.TLabel").grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 4))
        row += 1
        ttk.Label(f, text="经济模式应力比上限:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_util_eco).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="安全模式应力比上限:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_util_safe).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="目标函数权重", style="Header.TLabel").grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(12, 4))
        row += 1
        ttk.Label(f, text="w_util:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_w_util).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="w_weight:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_w_weight).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="参考重量 W_ref (kg):").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_ref_weight).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="优化算法", style="Header.TLabel").grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(12, 4))
        row += 1
        ttk.Label(f, text="算法:").grid(row=row, column=0, sticky=tk.W)
        combo_solver = ttk.Combobox(f, textvariable=var_solver, values=["差分进化(DE)", "遗传算法(GA)"], width=14, state="readonly")
        combo_solver.grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="DE 缩放因子 F:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_de_F).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="DE 交叉概率 CR:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_de_CR).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="迭代参数（GA/DE 共用）", style="Header.TLabel").grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(12, 4))
        row += 1
        ttk.Label(f, text="种群规模:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_pop).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="迭代代数（最大）:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_gen).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="收敛模式:").grid(row=row, column=0, sticky=tk.W)
        combo_stop_mode = ttk.Combobox(f, textvariable=var_stop_mode, values=["连续收敛代数停止", "固定代数停止"], width=16, state="readonly")
        combo_stop_mode.grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="连续收敛代数（代）:").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_convergence_patience).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="R 迭代步长 (mm):").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_step_R).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Label(f, text="R1 迭代步长 (mm):").grid(row=row, column=0, sticky=tk.W)
        ttk.Entry(f, width=10, textvariable=var_step_R1).grid(row=row, column=1, sticky=tk.W, padx=(8, 0))
        row += 1
        ttk.Button(f, text="确定", command=adv.destroy).grid(row=row, column=0, columnspan=2, pady=12)

    last_report_context = {"data": None}

    def mark_inputs_changed():
        """用户修改任意输入后，视为未计算，清空上次计算书数据。"""
        last_report_context["data"] = None

    # 任意输入变更后清空计算书，视为未计算
    ent_M.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_N.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_D.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_min_bolt.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_max_bolt.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_verify_n.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    combo_verify_d.bind("<<ComboboxSelected>>", lambda e: mark_inputs_changed())
    ent_verify_R.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_verify_R1.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_verify_t_flange.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_verify_h.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    ent_verify_t.bind("<KeyRelease>", lambda e: mark_inputs_changed())
    var_bolt_category.trace_add("write", lambda *a: mark_inputs_changed())
    var_bolt_grade.trace_add("write", lambda *a: mark_inputs_changed())
    var_steel_grade.trace_add("write", lambda *a: mark_inputs_changed())
    var_mode.trace_add("write", lambda *a: mark_inputs_changed())
    var_center.trace_add("write", lambda *a: mark_inputs_changed())
    var_stiff_cut.trace_add("write", lambda *a: mark_inputs_changed())
    var_design_code.trace_add("write", lambda *a: mark_inputs_changed())
    var_util_eco.trace_add("write", lambda *a: mark_inputs_changed())
    var_util_safe.trace_add("write", lambda *a: mark_inputs_changed())
    var_w_util.trace_add("write", lambda *a: mark_inputs_changed())
    var_w_weight.trace_add("write", lambda *a: mark_inputs_changed())
    var_ref_weight.trace_add("write", lambda *a: mark_inputs_changed())
    var_pop.trace_add("write", lambda *a: mark_inputs_changed())
    var_gen.trace_add("write", lambda *a: mark_inputs_changed())
    var_stop_mode.trace_add("write", lambda *a: mark_inputs_changed())
    var_convergence_patience.trace_add("write", lambda *a: mark_inputs_changed())
    var_step_R.trace_add("write", lambda *a: mark_inputs_changed())
    var_step_R1.trace_add("write", lambda *a: mark_inputs_changed())
    var_solver.trace_add("write", lambda *a: mark_inputs_changed())
    var_de_F.trace_add("write", lambda *a: mark_inputs_changed())
    var_de_CR.trace_add("write", lambda *a: mark_inputs_changed())

    # 任意下拉框选中后稍后移开焦点，避免选项文字保持灰蓝选中高亮
    def _clear_combobox_highlight(event):
        root.after(80, root.focus_set)
    root.bind("<<ComboboxSelected>>", _clear_combobox_highlight)

    def get_params():
        min_b = _parse_optional_int(ent_min_bolt.get())
        max_b = _parse_optional_int(ent_max_bolt.get())
        return {
            "design_bending_moment": ent_M.get().strip(),
            "design_axial_force": ent_N.get().strip(),
            "pipe_diameter": ent_D.get().strip(),
            "design_code": (var_design_code.get() or "").strip() or DESIGN_CODE_OPTIONS[0],
            "bolt_category": var_bolt_category.get().strip(),
            "bolt_grade_in_category": var_bolt_grade.get().strip(),
            "steel_grade": var_steel_grade.get().strip(),
            "utilization_limit_economy": var_util_eco.get().strip(),
            "utilization_limit_safety": var_util_safe.get().strip(),
            "design_mode": "safety" if var_mode.get() == "安全" else "economy",
            "w_util": _parse_optional_float(var_w_util.get()),
            "w_weight": _parse_optional_float(var_w_weight.get()),
            "bolt_centering": var_center.get() == "开",
            "min_bolt_count": min_b,
            "max_bolt_count": max_b,
            "reference_weight_kg": _parse_optional_float(var_ref_weight.get()),
            "stiffener_cut_mm": var_stiff_cut.get().strip(),
            "population_size": var_pop.get().strip(),
            "generations": var_gen.get().strip(),
            "stop_mode": "convergence" if var_stop_mode.get() == "连续收敛代数停止" else "fixed",
            "convergence_patience": var_convergence_patience.get().strip(),
            "step_R": var_step_R.get().strip(),
            "step_R1": var_step_R1.get().strip(),
            "solver": "de" if var_solver.get() == "差分进化(DE)" else "ga",
            "de_F": var_de_F.get().strip(),
            "de_CR": var_de_CR.get().strip(),
        }

    def validate_and_run():
        try:
            M = float(ent_M.get())
            N = float(ent_N.get())
            D = float(ent_D.get())
        except ValueError:
            messagebox.showerror("输入错误", "请正确填写 M、N、D 为数字。")
            return
        try:
            float(var_util_eco.get())
            float(var_util_safe.get())
        except ValueError:
            messagebox.showerror("输入错误", "应力比上限须为数字（在高级选项中设置）。")
            return

        is_verify_mode = var_run_mode.get() == "验算模式"
        if is_verify_mode:
            try:
                n = int(ent_verify_n.get())
                _ds = combo_verify_d.get().strip()
                d = float(_ds[1:]) if _ds.startswith("M") else float(_ds)
                R = int(ent_verify_R.get())
                R1 = int(ent_verify_R1.get())
                tf = ent_verify_t_flange.get().strip()
                t_flange = int(tf) if tf else None
                h = int(ent_verify_h.get())
                t = int(ent_verify_t.get())
            except ValueError:
                messagebox.showerror("输入错误", "验算用构件几何须为有效数字（螺栓数 n 为偶数整数，t_flange 可留空表示不验算法兰板抗弯）。")
                return
            if n < 4 or n > 32 or n % 2 != 0:
                messagebox.showerror("输入错误", "螺栓数 n 须为 4～32 的偶数。")
                return
            if d <= 0 or R <= 0 or R1 <= 0 or h <= 0 or t <= 0:
                messagebox.showerror("输入错误", "螺栓直径、R、R1、h、加劲肋厚度 t 须为正数。")
                return
            if t_flange is not None and t_flange <= 0:
                messagebox.showerror("输入错误", "法兰盘厚度 t_flange 须为正数或留空。")
                return

            params = get_params()
            params["design_bending_moment"] = M
            params["design_axial_force"] = N
            params["pipe_diameter"] = D
            params["utilization_limit_economy"] = float(var_util_eco.get())
            params["utilization_limit_safety"] = float(var_util_safe.get())
            params["verify_n"] = n
            params["verify_d"] = d
            params["verify_R"] = R
            params["verify_R1"] = R1
            params["verify_t_flange"] = t_flange
            params["verify_h"] = h
            params["verify_t"] = t
            if params["stiffener_cut_mm"]:
                params["stiffener_cut_mm"] = float(params["stiffener_cut_mm"]) if isinstance(params["stiffener_cut_mm"], str) else params["stiffener_cut_mm"]
            else:
                params["stiffener_cut_mm"] = 20.0

            log_text.delete(1.0, tk.END)
            log_text.insert(tk.END, ">>> 开始验算...\n")
            btn_run.config(state=tk.DISABLED)
            last_report_context["data"] = None
            run_log_queue = queue.Queue()
            params["_log_queue"] = run_log_queue

            def run_and_finish():
                run_verification_worker(params, run_log_queue)

            thread = threading.Thread(target=run_and_finish, daemon=True)
            thread.start()

            def poll_log():
                try:
                    while True:
                        msg = run_log_queue.get_nowait()
                        if isinstance(msg, tuple) and len(msg) == 2 and msg[0] == "report_context":
                            last_report_context["data"] = msg[1]
                            continue
                        if msg is SENTINEL:
                            log_text.insert(tk.END, "\n>>> 验算结束。\n")
                            log_text.see(tk.END)
                            _colorize_result_log()
                            btn_run.config(state=tk.NORMAL)
                            return
                        log_text.insert(tk.END, msg + "\n")
                        log_text.see(tk.END)
                except queue.Empty:
                    pass
                root.after(200, poll_log)

            root.after(200, poll_log)
            return

        min_b = _parse_optional_int(ent_min_bolt.get())
        max_b = _parse_optional_int(ent_max_bolt.get())
        if min_b is not None and (min_b < 4 or min_b > 32):
            messagebox.showerror("输入错误", "螺栓数下限须在 4～32 之间。")
            return
        if max_b is not None and (max_b < 4 or max_b > 32):
            messagebox.showerror("输入错误", "螺栓数上限须在 4～32 之间。")
            return
        if min_b is not None and max_b is not None and min_b > max_b:
            messagebox.showerror("输入错误", "螺栓数下限不得大于上限。")
            return
        try:
            pop = int(var_pop.get())
            gen = int(var_gen.get())
            if pop < 4 or gen < 1:
                raise ValueError("种群规模或代数过小")
        except ValueError:
            messagebox.showerror("输入错误", "种群规模、迭代代数须为正整数（在高级选项中设置）。")
            return
        if var_stop_mode.get() == "连续收敛代数停止":
            try:
                patience = int(var_convergence_patience.get())
                if patience < 50:
                    messagebox.showerror("输入错误", "连续收敛代数（代）须不小于 50（在高级选项中设置）。")
                    return
            except ValueError:
                messagebox.showerror("输入错误", "连续收敛代数（代）须为正整数且不小于 50（在高级选项中设置）。")
                return

        params = get_params()
        params["design_bending_moment"] = M
        params["design_axial_force"] = N
        params["pipe_diameter"] = D
        params["utilization_limit_economy"] = float(var_util_eco.get())
        params["utilization_limit_safety"] = float(var_util_safe.get())
        params["population_size"] = int(var_pop.get())
        params["generations"] = int(var_gen.get())
        params["stop_mode"] = "convergence" if var_stop_mode.get() == "连续收敛代数停止" else "fixed"
        params["convergence_patience"] = int(var_convergence_patience.get()) if var_stop_mode.get() == "连续收敛代数停止" else 50
        if params["stiffener_cut_mm"]:
            params["stiffener_cut_mm"] = float(params["stiffener_cut_mm"])
        else:
            params["stiffener_cut_mm"] = 20.0

        log_text.delete(1.0, tk.END)
        log_text.insert(tk.END, ">>> 开始优化，请稍候...\n")
        btn_run.config(state=tk.DISABLED)
        last_report_context["data"] = None
        run_log_queue = queue.Queue()
        params["_log_queue"] = run_log_queue

        def run_and_finish():
            run_optimization_worker(params, run_log_queue)

        thread = threading.Thread(target=run_and_finish, daemon=True)
        thread.start()

        def poll_log():
            try:
                while True:
                    msg = run_log_queue.get_nowait()
                    if isinstance(msg, tuple) and len(msg) == 2 and msg[0] == "report_context":
                        last_report_context["data"] = msg[1]
                        continue
                    if msg is SENTINEL:
                        log_text.insert(tk.END, "\n>>> 优化结束。\n")
                        log_text.see(tk.END)
                        _colorize_result_log()
                        btn_run.config(state=tk.NORMAL)
                        return
                    log_text.insert(tk.END, msg + "\n")
                    log_text.see(tk.END)
            except queue.Empty:
                pass
            root.after(200, poll_log)

        root.after(200, poll_log)

    def save_calculation_report():
        if last_report_context["data"] is None:
            messagebox.showinfo("提示", "请先计算。")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".docx",
            filetypes=[("Word 文档", "*.docx")],
            title="保存计算书",
        )
        if not path:
            return
        from utils.report_docx import generate_calculation_report
        saved = generate_calculation_report(last_report_context["data"], path)
        if saved:
            messagebox.showinfo("完成", f"计算书已保存：\n{saved}")
        else:
            messagebox.showerror("失败", "计算书生成失败（请安装 python-docx: pip install python-docx）")

    btn_frame = ttk.Frame(left)
    btn_frame.grid(row=19, column=0, columnspan=2, pady=(4, 8))
    ttk.Button(btn_frame, text="高级选项…", command=open_advanced_options).pack(side=tk.LEFT, padx=(0, 8))
    btn_run = ttk.Button(btn_frame, text="运行优化", command=validate_and_run)
    btn_run.pack(side=tk.LEFT, padx=(0, 8))
    ttk.Button(btn_frame, text="生成计算书", command=save_calculation_report).pack(side=tk.LEFT)

    # 微调验算：优化计算后一键将设计数据导入验算模式
    btn_frame2 = ttk.Frame(left)
    btn_frame2.grid(row=20, column=0, columnspan=2, pady=(0, 4))

    def apply_best_to_verify():
        if last_report_context["data"] is None:
            messagebox.showinfo("提示", "请先运行优化后再使用微调验算。")
            return
        bd = last_report_context["data"].get("best_design", {})
        if not bd:
            messagebox.showinfo("提示", "无设计数据可导入。")
            return
        ent_verify_n.delete(0, tk.END)
        ent_verify_n.insert(0, str(bd.get("n", 8)))
        # 螺栓直径取优化结果并圆整到标准规格，避免出现 19 等非标准值
        d_best = bd.get("d", 20)
        if isinstance(d_best, (int, float)):
            d_std = get_nearest_standard_diameter(float(d_best))
            d_display = int(round(d_std)) if d_std is not None else int(round(float(d_best)))
        else:
            d_display = 20
        _m_str = f"M{d_display}"
        if _m_str in _verify_bolt_options:
            combo_verify_d.set(_m_str)
        else:
            # 非标准直径（如 19）时选最接近的标准规格
            d_std2 = get_nearest_standard_diameter(float(d_display)) if d_display else 20
            combo_verify_d.set(f"M{int(round(d_std2 or 20))}" if (d_std2 is not None and f"M{int(round(d_std2))}" in _verify_bolt_options) else "M20")
        ent_verify_R.delete(0, tk.END)
        ent_verify_R.insert(0, str(bd.get("R", 245)))
        ent_verify_R1.delete(0, tk.END)
        ent_verify_R1.insert(0, str(bd.get("R1", 179)))
        ent_verify_t_flange.delete(0, tk.END)
        tf = bd.get("t_flange")
        ent_verify_t_flange.insert(0, str(tf) if tf is not None else "")
        ent_verify_h.delete(0, tk.END)
        ent_verify_h.insert(0, str(int(bd.get("h", 120))))
        ent_verify_t.delete(0, tk.END)
        ent_verify_t.insert(0, str(bd.get("t", 9)))
        var_run_mode.set("验算模式")
        messagebox.showinfo("完成", "已将优化结果导入验算模式，可微调后点击「运行验算」。")

    ttk.Button(btn_frame2, text="微调验算", command=apply_best_to_verify).pack(side=tk.LEFT)

    def on_run_mode_change(*args):
        if var_run_mode.get() == "验算模式":
            verify_geom_frame.grid()
            btn_frame2.grid_remove()
            lbl_min_bolt.grid_remove()
            ent_min_bolt.grid_remove()
            lbl_max_bolt.grid_remove()
            ent_max_bolt.grid_remove()
        else:
            verify_geom_frame.grid_remove()
            btn_frame2.grid(row=20, column=0, columnspan=2, pady=(0, 4))
            lbl_min_bolt.grid(row=15, column=0, sticky=tk.W)
            ent_min_bolt.grid(row=15, column=1, sticky=tk.W, padx=(8, 0))
            lbl_max_bolt.grid(row=16, column=0, sticky=tk.W)
            ent_max_bolt.grid(row=16, column=1, sticky=tk.W, padx=(8, 0))
        btn_run.config(text="运行验算" if var_run_mode.get() == "验算模式" else "运行优化")
        mark_inputs_changed()
    var_run_mode.trace_add("write", on_run_mode_change)
    on_run_mode_change()

    # 右侧：右上角示意图 + 日志（示意图固定在窗口右上角）
    right = ttk.Frame(root, padding=8)
    right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
    right_top = ttk.Frame(right)
    right_top.pack(side=tk.TOP, fill=tk.X, pady=(0, 4))
    _img_path = _get_flange_diagram_path()
    _photo = None
    if _img_path:
        try:
            try:
                from PIL import Image, ImageTk
                _img = Image.open(_img_path)
                _resample = getattr(Image, "Resampling", Image).LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                # 使用更大尺寸缩略图，高 DPI 下图片更清晰（显示区域约 260x220 逻辑像素，2x 图元更锐利）
                _img.thumbnail((520, 440), _resample)
                _photo = ImageTk.PhotoImage(_img)
            except ImportError:
                _photo = tk.PhotoImage(file=_img_path)
            _lbl = tk.Label(right_top, image=_photo, bg=_bg)
            _lbl.image = _photo
            _lbl.pack(anchor=tk.CENTER)
        except Exception:
            ttk.Label(right_top, text="示意图: 请将 flange_diagram.png 放入 assets 目录", font=("", 8)).pack(anchor=tk.CENTER)
    else:
        ttk.Label(right_top, text="示意图: 请将 flange_diagram.png 放入 assets 目录", font=("", 8)).pack(anchor=tk.CENTER)

    ttk.Label(right, text="运行日志与结果", style="Header.TLabel").pack(anchor=tk.W)
    log_text = scrolledtext.ScrolledText(right, wrap=tk.WORD, width=100, height=45, font=("Consolas", 10))
    log_text.configure(bg="#ffffff", fg=_fg, insertbackground=_fg, relief=tk.FLAT, highlightthickness=1, highlightbackground="#c5d0de")
    log_text.tag_configure("title_blue", foreground="#1d4ed8")
    log_text.tag_configure("value_red", foreground="#b91c1c")
    log_text.tag_configure("pass_green", foreground="#15803d")
    log_text.tag_configure("fail_red", foreground="#b91c1c")
    log_text.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

    def _colorize_result_log():
        """对结果区标题与验算通过/不通过着色：最优设计方案/验算结果标题蓝，方案数值红，通过绿，不通过红。"""
        try:
            content = log_text.get("1.0", tk.END)
            lines = content.split("\n")
            in_best_section = False
            in_verify_section = False
            for i, line in enumerate(lines):
                line_num = i + 1
                start_idx = f"{line_num}.0"
                end_idx = f"{line_num}.0 lineend"
                if ">>> 最优设计方案" in line:
                    in_best_section = True
                    in_verify_section = False
                    log_text.tag_add("title_blue", start_idx, end_idx)
                elif ">>> 验算结果" in line:
                    in_best_section = False
                    in_verify_section = True
                    log_text.tag_add("title_blue", start_idx, end_idx)
                elif in_best_section and (">>> " in line or line.strip() == ""):
                    in_best_section = False
                elif in_best_section and "=" in line and line.strip() and not line.strip().startswith(">>>"):
                    log_text.tag_add("value_red", start_idx, end_idx)
                if in_verify_section and "] 通过" in line:
                    log_text.tag_add("pass_green", start_idx, end_idx)
                if in_verify_section and "] 不通过" in line:
                    log_text.tag_add("fail_red", start_idx, end_idx)
        except Exception:
            pass

    log_text.insert(tk.END, "在左侧填写参数后点击「运行优化」。\n")

    root.mainloop()


if __name__ == "__main__":
    build_gui()
