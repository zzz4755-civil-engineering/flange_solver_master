"""构造/规范约束接口。

说明：
- 你后续给出具体构造规则与规范验算条件后，把它们逐条实现到 `ConstraintChecker.check()` 中即可。
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import List, Protocol
import math

from core.common import DesignVars, ProblemDefinition, MaterialHelper, flange_geometry_a_b
from utils.bolt_specs import is_standard_bolt_diameter, get_bolt_spec
from core.tower_engine import is_tower_code
from core.tower_engine.bolt import check_bolt_strength_tower


@dataclass(frozen=True)
class ConstraintViolation:
    code: str
    message: str


class ConstraintChecker(Protocol):
    """约束检查器：返回违反项列表；空列表表示满足。"""

    def check(self, problem: ProblemDefinition, x: DesignVars) -> List[ConstraintViolation]:
        ...


class BasicRuleChecker:
    """基础构造规则占位（确保变量关系基本合理）。

    后续你给“螺栓孔边距、孔距、R与R1关系、肋板布置、最小厚度”等规则时，将在此扩展。
    """

    def check(self, problem: ProblemDefinition, x: DesignVars) -> List[ConstraintViolation]:
        v: List[ConstraintViolation] = []

        if x.n <= 0:
            v.append(ConstraintViolation("n<=0", "螺栓数量n必须>0"))
        min_bolt = getattr(problem, "min_bolt_count", None)
        if min_bolt is not None and x.n < min_bolt:
            v.append(ConstraintViolation(
                "n<min_bolt_count",
                f"螺栓数量n={x.n} 低于用户规定的螺栓数下限 {min_bolt}"
            ))
        max_bolt = getattr(problem, "max_bolt_count", None)
        if max_bolt is not None and x.n > max_bolt:
            v.append(ConstraintViolation(
                "n>max_bolt_count",
                f"螺栓数量n={x.n} 超过用户规定的螺栓数上限 {max_bolt}"
            ))

        if x.d <= 0:
            v.append(ConstraintViolation("d<=0", "螺栓直径d必须>0"))
        
        # 检查螺栓直径是否为标准规格（使用螺栓规格库）
        if not is_standard_bolt_diameter(x.d, tolerance=0.5):
            v.append(ConstraintViolation(
                "d_not_standard",
                f"螺栓直径d={x.d:.1f}mm不是标准规格，应使用标准螺栓直径（M3-M60）"
            ))
        
        # 检查螺栓直径与套筒尺寸的合理性（可选，用于构造验算）
        bolt_spec = get_bolt_spec(bolt_diameter=x.d)
        if bolt_spec:
            # 可以在这里添加更多基于套筒尺寸的构造要求
            # 例如：检查螺栓孔边距是否满足套筒操作空间要求等
            pass

        if x.R <= 0 or x.R1 <= 0:
            v.append(ConstraintViolation("R<=0", "R与R1必须>0"))

        if x.R1 >= x.R:
            v.append(ConstraintViolation("R1>=R", "螺栓排布半径R1必须小于法兰外径R（按半径定义）"))

        if x.h < 0:
            v.append(ConstraintViolation("h<0", "加劲肋高度h不能为负"))

        if x.t <= 0:
            v.append(ConstraintViolation("t<=0", "加劲肋厚度t必须>0"))
        # 加劲肋厚度 t 须大于加劲板高度 h 的 1/15，且为整数（结果取整后满足）
        if x.h > 0 and x.t <= (x.h / 15.0):
            v.append(ConstraintViolation(
                "t_le_h15",
                f"加劲肋厚度t={x.t}mm 必须大于加劲板高度h的1/15（h/15={x.h/15:.2f}mm），且为整数"
            ))

        # 检查 a/b 比值（用于法兰板弯矩计算，规范 b = (b1 + b2) / 2）
        if x.R > x.R1 and x.n > 0:
            a, b1, b2, b, a_over_b = flange_geometry_a_b(x.R, x.R1, x.n)
            if b > 0 and a_over_b < 0.35:
                v.append(ConstraintViolation(
                    "a_over_b_too_small",
                    f"a/b比值 {a_over_b:.4f} < 0.35，不满足规范要求（a={a:.2f}mm, b={b:.2f}mm, b1={b1:.2f}, b2={b2:.2f}），终止验算"
                ))

        return v


class BoltStrengthChecker:
    """
    法兰盘螺栓承载力验算约束检查器（规范公式 5.9.2-1）。

    验算条件：N_max^b <= N_f^b，且应力比（利用率）<= 用户输入的通用应力比上限 utilization_limit。
    任一不通过时返回违反项，目标函数对该方案取 P = penalty_big_m 并终止后续验算。
    """

    def __init__(self, material_helper: MaterialHelper):
        """
        Args:
            material_helper: 材料辅助类，用于获取螺栓抗拉强度设计值
        """
        self.material_helper = material_helper

    def check(self, problem: ProblemDefinition, x: DesignVars) -> List[ConstraintViolation]:
        """
        验算螺栓承载力。杆塔规用 tower_engine，高耸规用 tall_engine.bolt。
        并判断应力比 <= problem.utilization_limit。
        """
        violations: List[ConstraintViolation] = []
        limit = getattr(problem, "utilization_limit", getattr(problem, "bolt_utilization_limit", 1.0))

        try:
            if is_tower_code(getattr(problem, "design_code", None)):
                is_ok, details = check_bolt_strength_tower(problem, x, self.material_helper)
            else:
                from core.tall_engine.bolt import check_bolt_strength
                is_ok, details = check_bolt_strength(problem, x, self.material_helper)
            utilization = details.get("utilization", 0.0)

            if not is_ok:
                violations.append(ConstraintViolation(
                    "bolt_strength_fail",
                    f"螺栓强度验算不通过：N_max^b={details['N_max_b']:.2f}N > N_f^b={details['N_f_b']:.2f}N "
                    f"（应力比={utilization:.3f}）"
                ))
            elif utilization > limit:
                violations.append(ConstraintViolation(
                    "bolt_utilization_exceeded",
                    f"应力比超限：应力比={utilization:.3f} > 通用上限={limit:.3f}，退出验算"
                ))
        except Exception as e:
            violations.append(ConstraintViolation(
                "bolt_strength_error",
                f"螺栓强度验算计算错误：{str(e)}"
            ))

        return violations


class FlangeBendingChecker:
    """
    法兰板抗弯验算约束检查器（规范公式 5.9.2-2、5.9.2-3、5.9.2-4）。

    验算条件：t_flange >= t_required，其中 t_required = sqrt(5*Mmax/f_eff)，
    f_eff = f * utilization_limit（通用应力比）。
    若未提供 flange_plate_thickness 则跳过本项验算。
    不通过时返回违反项，目标函数对该方案取 P = penalty_big_m 并终止后续验算。
    """

    def __init__(self, material_helper: MaterialHelper):
        self.material_helper = material_helper

    def check(self, problem: ProblemDefinition, x: DesignVars) -> List[ConstraintViolation]:
        violations: List[ConstraintViolation] = []
        try:
            if is_tower_code(getattr(problem, "design_code", None)):
                from core.tower_engine.flange import check_flange_bending_tower
                # 杆塔规优化时 problem 常无 flange_plate_thickness，若直接调用会 skipped，约束失效；先按 t=40 算 t_required，再按 ceil(t_required) 做正式验算
                t_flange = getattr(problem, "flange_plate_thickness", None)
                if t_flange is None or t_flange <= 0:
                    problem_temp = replace(problem, flange_plate_thickness=40.0)
                    _, details_temp = check_flange_bending_tower(problem_temp, x, self.material_helper)
                    if details_temp.get("skipped") or details_temp.get("error"):
                        if details_temp.get("error"):
                            violations.append(ConstraintViolation("flange_bending_fail", details_temp["error"]))
                        return violations
                    t_required = details_temp.get("t_required")
                    if t_required is None or not math.isfinite(t_required) or t_required <= 0:
                        violations.append(ConstraintViolation(
                            "flange_bending_fail",
                            f"法兰板抗弯 t_required 无效：{t_required}",
                        ))
                        return violations
                    t_flange_ceil = math.ceil(t_required)
                    problem = replace(problem, flange_plate_thickness=float(t_flange_ceil))
                is_ok, details = check_flange_bending_tower(problem, x, self.material_helper)
            else:
                from core.tall_engine.flange import check_flange_bending
                problem_to_use = problem
                t_flange = getattr(problem, "flange_plate_thickness", None)
                if t_flange is None or t_flange <= 0:
                    pipe_D = getattr(problem, "pipe_diameter_mm", None) or 0.0
                    B = float(x.R) - pipe_D / 2.0
                    e = float(x.R1) - pipe_D / 2.0
                    problem_to_use = replace(
                        problem,
                        stiffener_B=B,
                        stiffener_e=e,
                        flange_plate_thickness=1000.0,
                    )
                is_ok, details = check_flange_bending(problem_to_use, x, self.material_helper)
            if details.get("skipped"):
                return violations
            if details.get("error"):
                violations.append(ConstraintViolation(
                    "flange_bending_fail",
                    details["error"],
                ))
                return violations
            t_required = details.get("t_required")
            if t_required is not None and (t_required <= 0 or not math.isfinite(t_required)):
                violations.append(ConstraintViolation(
                    "flange_bending_fail",
                    f"法兰板抗弯验算 t_required 无效：{t_required}",
                ))
                return violations
            if not is_ok:
                u_flange = details.get("utilization_flange")
                u_limit = details.get("utilization_limit")
                if u_flange is not None and u_limit is not None and u_flange > u_limit:
                    violations.append(ConstraintViolation(
                        "flange_bending_fail",
                        f"法兰板抗弯应力比超限：应力比={u_flange:.3f} > 限值{u_limit:.2f}（安全/经济模式）"
                    ))
                else:
                    Mmax_key = "Mmax" if "Mmax" in details else "Mmax"
                    violations.append(ConstraintViolation(
                        "flange_bending_fail",
                        f"法兰板抗弯验算不通过：t_flange={details.get('t_flange', 0):.2f}mm < "
                        f"t_required={details.get('t_required', 0):.2f}mm（Mmax={details.get(Mmax_key, 0):.2f} N*mm/mm）"
                    ))
        except Exception as e:
            violations.append(ConstraintViolation(
                "flange_bending_error",
                f"法兰板抗弯验算计算错误：{str(e)}"
            ))
        return violations


class StiffeningPlateChecker:
    """
    加劲板焊缝验算约束检查器（规范公式 5.9.2-5～5.9.2-8）。

    竖向焊缝：τ_I、σ_f、√(σ_f²+3τ_I²) ≤ f_eff（组合 ≤ 1.1*f_eff）。
    水平焊缝：σ_I ≤ f_eff。α 按表 5.9.2 由 a/b 取值，S = problem.stiffener_cut_mm（默认 20mm），f_eff = f_w * utilization_limit。
    若未提供 stiffener_B、stiffener_e、weld_f_w 则跳过本项验算。
    不通过时返回违反项，目标函数对该方案取 P = penalty_big_m。
    """

    def __init__(self, material_helper: MaterialHelper):
        self.material_helper = material_helper

    def check(self, problem: ProblemDefinition, x: DesignVars) -> List[ConstraintViolation]:
        violations: List[ConstraintViolation] = []
        try:
            if is_tower_code(getattr(problem, "design_code", None)):
                from core.tower_engine.stiffener import check_stiffener_weld_tower
                is_ok, details = check_stiffener_weld_tower(problem, x, self.material_helper)
                if details.get("skipped"):
                    return violations
            else:
                from core.tall_engine.stiffener import check_stiffener_weld
                problem_to_use = problem
                B = getattr(problem, "stiffener_B", None)
                e = getattr(problem, "stiffener_e", None)
                if B is None or e is None:
                    pipe_D = getattr(problem, "pipe_diameter_mm", None) or 0.0
                    B = float(x.R) - pipe_D / 2.0
                    e = float(x.R1) - pipe_D / 2.0
                    problem_to_use = replace(problem, stiffener_B=B, stiffener_e=e)
                is_ok, details = check_stiffener_weld(problem_to_use, x, self.material_helper)
            if details.get("skipped"):
                return violations
            if details.get("error"):
                violations.append(ConstraintViolation(
                    "stiffener_weld_error",
                    details["error"]
                ))
                return violations
            if not is_ok:
                parts = []
                # 塔规：加劲板板材强度 7.3.1-6～8
                if not details.get("ok_plate_side_sigma", True):
                    dr = details.get("design_resistance", details.get("f_eff", 0))
                    parts.append(f"侧面正应力σ={details.get('sigma_side', 0):.2f}>{dr:.2f}(f_y/γ_R)")
                if not details.get("ok_plate_side_tau", True):
                    parts.append(f"侧面剪应力τ={details.get('tau_side', 0):.2f}>{details.get('f_v', 0):.2f}")
                if not details.get("ok_plate_bottom_sigma", True):
                    dr = details.get("design_resistance", details.get("f_eff", 0))
                    parts.append(f"底面正应力σ={details.get('sigma_bottom', 0):.2f}>{dr:.2f}(f_y/γ_R)")
                # 焊缝
                if not details.get("ok_vert_shear", True):
                    parts.append(f"竖向剪应力τ_I={details.get('tau_I', 0):.2f}>{details.get('f_eff', 0):.2f}")
                if not details.get("ok_vert_bend", True):
                    parts.append(f"竖向弯应力σ_f={details.get('sigma_f', 0):.2f}>{details.get('f_eff', 0):.2f}")
                if not details.get("ok_vert_comb", True):
                    parts.append(f"竖向组合应力σ_eq={details.get('sigma_eq', 0):.2f}>1.1*f_eff={1.1*details.get('f_eff', 0):.2f}")
                if not details.get("ok_horiz", True):
                    parts.append(f"水平正应力σ_I={details.get('sigma_I', 0):.2f}>{details.get('f_eff', 0):.2f}")
                if not details.get("ok_utilization", True):
                    u_w = details.get("utilization_weld")
                    u_lim = details.get("utilization_limit", 1.0)
                    parts.append(f"焊缝应力比={u_w:.3f} > 限值={u_lim:.2f}")
                violations.append(ConstraintViolation(
                    "stiffener_weld_fail",
                    "加劲板验算不通过：" + "；".join(parts)
                ))
        except Exception as e:
            violations.append(ConstraintViolation(
                "stiffener_weld_error",
                f"加劲板焊缝验算计算错误：{str(e)}"
            ))
        return violations
