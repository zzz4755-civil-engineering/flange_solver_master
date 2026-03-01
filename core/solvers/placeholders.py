"""占位实现：在你给出具体规范验算公式前，用于跑通优化流程。"""

from __future__ import annotations

from typing import List, Optional
import math

from core.common import DesignVars, ProblemDefinition, MaterialHelper
from .constraints import ConstraintViolation
from utils.bolt_specs import get_standard_hole_diameter

STEEL_DENSITY_KG_M3 = 7850.0
DEFAULT_STIFFENER_CUT_MM = 20.0
BOLT_HOLE_CLEARANCE_MM = 2.0


def _flange_volume_mm3(R: float, t_flange: float, pipe_diameter_mm: float) -> float:
    if t_flange <= 0 or R <= 0:
        return 0.0
    r_inner = 0.5 * pipe_diameter_mm if pipe_diameter_mm and pipe_diameter_mm > 0 else 0.0
    if r_inner >= R:
        return 0.0
    return math.pi * (R * R - r_inner * r_inner) * t_flange


def _bolt_holes_volume_mm3(n: int, bolt_diameter: float, t_flange: float) -> float:
    if n <= 0 or t_flange <= 0:
        return 0.0
    d_hole = get_standard_hole_diameter(bolt_diameter)
    if d_hole is None or d_hole <= 0:
        d_hole = bolt_diameter + BOLT_HOLE_CLEARANCE_MM
    return n * math.pi * (d_hole * 0.5) ** 2 * t_flange


def _stiffener_volume_mm3(
    n: int, B: float, h: float, t: float,
    S1_mm: float, S2_mm: float,
    a_mm: Optional[float] = None, b_mm: Optional[float] = None,
) -> float:
    if n <= 0 or B <= 0 or h <= 0 or t <= 0:
        return 0.0
    net_area_per_plate = B * h - S1_mm * S2_mm
    if a_mm is not None and b_mm is not None:
        net_area_per_plate -= 0.5 * (B - a_mm) * (h - b_mm)
    return n * t * max(0.0, net_area_per_plate)


def _bolt_volume_mm3(n: int, d: float, L_bolt_mm: float) -> float:
    if n <= 0 or d <= 0 or L_bolt_mm <= 0:
        return 0.0
    return n * math.pi * (d * 0.5) ** 2 * L_bolt_mm


class FlangeRibWeightEvaluator:
    def __init__(self, material_helper: MaterialHelper):
        self.material_helper = material_helper

    def evaluate_weight(self, problem: ProblemDefinition, x: DesignVars) -> float:
        from core.tall_engine.flange import check_flange_bending
        density = STEEL_DENSITY_KG_M3
        pipe_D = getattr(problem, "pipe_diameter_mm", None) or 0.0
        t_flange = getattr(problem, "flange_plate_thickness", None)
        if t_flange is None or t_flange <= 0:
            temp_prob = ProblemDefinition(
                inputs=problem.inputs,
                materials=problem.materials,
                weights=problem.weights,
                utilization_limit=problem.utilization_limit,
                flange_plate_thickness=1000.0,
                stiffener_B=getattr(problem, "stiffener_B", None) or (x.R - pipe_D / 2.0),
                stiffener_e=getattr(problem, "stiffener_e", None) or (x.R1 - pipe_D / 2.0),
                pipe_diameter_mm=pipe_D,
                seed=problem.seed,
            )
            try:
                _, det = check_flange_bending(temp_prob, x, self.material_helper)
                t_flange = det.get("t_required", 0.0) if not det.get("skipped") else 0.0
            except Exception:
                t_flange = 0.0
        B = getattr(problem, "stiffener_B", None) or max(0.0, x.R - pipe_D / 2.0)
        s_mm = getattr(problem, "stiffener_cut_mm", None) or DEFAULT_STIFFENER_CUT_MM
        L_bolt = getattr(problem, "bolt_length_mm", None) or (4.0 * t_flange)
        v_flange = max(0.0, _flange_volume_mm3(x.R, t_flange, pipe_D) - _bolt_holes_volume_mm3(x.n, x.d, t_flange))
        v_stiffener = _stiffener_volume_mm3(x.n, B, x.h, x.t, s_mm, s_mm, a_mm=s_mm, b_mm=s_mm)
        v_bolt = _bolt_volume_mm3(x.n, x.d, L_bolt)
        return float(max(0.0, density * (v_flange + v_stiffener + v_bolt) / 1e9))

    def evaluate_weight_half_bolts(self, problem: ProblemDefinition, x: DesignVars) -> float:
        """
        半数螺栓计列的法兰盘质量（仅用于输出显示，不参与优化目标函数）。
        法兰盘+加劲肋+半数螺栓的体积×密度。
        """
        from core.tall_engine.flange import check_flange_bending
        density = STEEL_DENSITY_KG_M3
        pipe_D = getattr(problem, "pipe_diameter_mm", None) or 0.0
        t_flange = getattr(problem, "flange_plate_thickness", None)
        if t_flange is None or t_flange <= 0:
            temp_prob = ProblemDefinition(
                inputs=problem.inputs,
                materials=problem.materials,
                weights=problem.weights,
                utilization_limit=problem.utilization_limit,
                flange_plate_thickness=1000.0,
                stiffener_B=getattr(problem, "stiffener_B", None) or (x.R - pipe_D / 2.0),
                stiffener_e=getattr(problem, "stiffener_e", None) or (x.R1 - pipe_D / 2.0),
                pipe_diameter_mm=pipe_D,
                seed=problem.seed,
            )
            try:
                _, det = check_flange_bending(temp_prob, x, self.material_helper)
                t_flange = det.get("t_required", 0.0) if not det.get("skipped") else 0.0
            except Exception:
                t_flange = 0.0
        B = getattr(problem, "stiffener_B", None) or max(0.0, x.R - pipe_D / 2.0)
        s_mm = getattr(problem, "stiffener_cut_mm", None) or DEFAULT_STIFFENER_CUT_MM
        L_bolt = getattr(problem, "bolt_length_mm", None) or (4.0 * t_flange)
        n_half = max(1, x.n // 2)  # 半数螺栓
        v_flange = max(0.0, _flange_volume_mm3(x.R, t_flange, pipe_D) - _bolt_holes_volume_mm3(x.n, x.d, t_flange))
        v_stiffener = _stiffener_volume_mm3(x.n, B, x.h, x.t, s_mm, s_mm, a_mm=s_mm, b_mm=s_mm)
        v_bolt_half = _bolt_volume_mm3(n_half, x.d, L_bolt)
        return float(max(0.0, density * (v_flange + v_stiffener + v_bolt_half) / 1e9))


class PlaceholderUtilizationEvaluator:
    def __init__(self, material_helper: MaterialHelper):
        self.material_helper = material_helper

    def evaluate_utilizations(self, problem: ProblemDefinition, x: DesignVars) -> List[float]:
        from dataclasses import replace
        from core.tower_engine import is_tower_code, run_tower_verification
        utils: List[float] = []
        if is_tower_code(getattr(problem, "design_code", None)):
            # 杆塔规：若 problem 无 flange_plate_thickness 则 run_tower_verification 会跳过法兰，先算 t_required 再带厚度验算以得到法兰应力比
            prob = problem
            if getattr(problem, "flange_plate_thickness", None) is None or getattr(problem, "flange_plate_thickness", 0) <= 0:
                _, details_temp = run_tower_verification(
                    replace(problem, flange_plate_thickness=40.0), x, self.material_helper
                )
                det_f_temp = details_temp.get("flange", {})
                if not det_f_temp.get("skipped") and det_f_temp.get("t_required") is not None:
                    t_req = det_f_temp["t_required"]
                    if math.isfinite(t_req) and t_req > 0:
                        prob = replace(problem, flange_plate_thickness=float(math.ceil(t_req)))
            _, details = run_tower_verification(prob, x, self.material_helper)
            det_bolt = details.get("bolt", {})
            u_bolt = det_bolt.get("utilization")
            if u_bolt is not None and math.isfinite(u_bolt):
                utils.append(float(u_bolt))
            det_f = details.get("flange", {})
            if not det_f.get("skipped"):
                u_flange = det_f.get("utilization_flange")
                if u_flange is not None and math.isfinite(u_flange):
                    utils.append(float(u_flange))
            det_stiff = details.get("stiffener", {})
            if not det_stiff.get("skipped"):
                f_eff = det_stiff.get("f_eff")
                if f_eff and f_eff > 0:
                    tau_I = det_stiff.get("tau_I", 0) or 0
                    sigma_f = det_stiff.get("sigma_f", 0) or 0
                    sigma_eq = det_stiff.get("sigma_eq", 0) or 0
                    sigma_I = det_stiff.get("sigma_I", 0) or 0
                    u_stiff = max(
                        tau_I / f_eff,
                        sigma_f / f_eff,
                        sigma_eq / (1.1 * f_eff),
                        sigma_I / f_eff,
                    )
                    if math.isfinite(u_stiff):
                        utils.append(float(u_stiff))
            return utils if utils else []
        from core.tall_engine.bolt import check_bolt_strength
        from core.tall_engine.flange import check_flange_bending
        from core.tall_engine.stiffener import check_stiffener_weld
        _, det_bolt = check_bolt_strength(problem, x, self.material_helper)
        u_bolt = det_bolt.get("utilization")
        if u_bolt is not None and math.isfinite(u_bolt):
            utils.append(float(u_bolt))
        t_flange = getattr(problem, "flange_plate_thickness", None)
        pipe_D = getattr(problem, "pipe_diameter_mm", None) or 0.0
        B = getattr(problem, "stiffener_B", None) or (float(x.R) - pipe_D / 2.0)
        e = getattr(problem, "stiffener_e", None) or (float(x.R1) - pipe_D / 2.0)
        if t_flange is None or t_flange <= 0:
            prob_temp = ProblemDefinition(
                inputs=problem.inputs, materials=problem.materials, weights=problem.weights,
                utilization_limit=problem.utilization_limit, flange_plate_thickness=1000.0,
                stiffener_B=B, stiffener_e=e, pipe_diameter_mm=pipe_D, seed=problem.seed,
            )
            _, det_f = check_flange_bending(prob_temp, x, self.material_helper)
            if not det_f.get("skipped"):
                t_required = det_f.get("t_required")
                Mmax = det_f.get("Mmax")
                f_steel = det_f.get("f")
                if t_required and t_required > 0 and Mmax is not None and f_steel and f_steel > 0:
                    t_design = math.ceil(t_required)
                    u_flange = (5.0 * Mmax) / (f_steel * (t_design ** 2))
                    if math.isfinite(u_flange):
                        utils.append(float(u_flange))
                else:
                    u_flange = det_f.get("utilization_flange")
                    if u_flange is not None and math.isfinite(u_flange):
                        utils.append(float(u_flange))
        else:
            _, det_f = check_flange_bending(problem, x, self.material_helper)
            if not det_f.get("skipped"):
                u_flange = det_f.get("utilization_flange")
                if u_flange is not None and math.isfinite(u_flange):
                    utils.append(float(u_flange))
        prob_sw = ProblemDefinition(
            inputs=problem.inputs, materials=problem.materials, weights=problem.weights,
            utilization_limit=problem.utilization_limit, stiffener_B=B, stiffener_e=e,
            pipe_diameter_mm=pipe_D, seed=problem.seed,
        )
        _, det_stiff = check_stiffener_weld(prob_sw, x, self.material_helper)
        if not det_stiff.get("skipped") and det_stiff.get("f_eff", 0) > 0:
            f_eff = det_stiff["f_eff"]
            u_stiff = max(
                (det_stiff.get("tau_I") or 0) / f_eff,
                (det_stiff.get("sigma_f") or 0) / f_eff,
                (det_stiff.get("sigma_eq") or 0) / (1.1 * f_eff),
                (det_stiff.get("sigma_I") or 0) / f_eff,
            )
            if math.isfinite(u_stiff):
                utils.append(float(u_stiff))
        return utils if utils else []


class PlaceholderWeightEvaluator:
    def __init__(self, material_helper: MaterialHelper):
        self.material_helper = material_helper

    def evaluate_weight(self, problem: ProblemDefinition, x: DesignVars) -> float:
        density = self.material_helper.get_steel_density()
        w = density * (x.R * x.R * 0.01 + 0.3 * x.h * x.t * x.R * 0.001 + 0.02 * x.n * (x.d ** 2) * 0.000001)
        return float(max(0.0, w))


class PlaceholderStrengthAsConstraint:
    def __init__(self, util_eval: PlaceholderUtilizationEvaluator, u_limit: float = 1.0) -> None:
        self.util_eval = util_eval
        self.u_limit = u_limit

    def check(self, problem: ProblemDefinition, x: DesignVars):
        utils = self.util_eval.evaluate_utilizations(problem, x)
        violations: List[ConstraintViolation] = []
        for i, u in enumerate(utils):
            if u > self.u_limit and math.isfinite(u):
                violations.append(ConstraintViolation(
                    code=f"u{i}>limit",
                    message=f"占位强度验算不通过：util[{i}]={u:.3f} > {self.u_limit}",
                ))
        return violations
