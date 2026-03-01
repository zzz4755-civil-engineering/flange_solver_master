"""
法兰盘大师 - 用户调用接口

使用方法：
1. 填写下方"用户输入区"的 5 个必填项（M、N、螺栓种类与等级、钢材牌号、管径 D）
2. 可选调整：应力比上限、设计模式（偏安全/偏经济）
3. 运行：python flange_design.py
4. 查看输出：最优设计方案（n、d、R、R1、h、t）及验算结果

程序会自动：
- 按规范验算螺栓承载力（5.9.2-1）、法兰板抗弯（5.9.2-2～4）、加劲板焊缝（5.9.2-5～8）
- 计算重量 W（法兰盘+加劲肋+螺栓，密度 7850 kg/m³）
- 通过遗传算法优化设计变量，给出满足所有约束的最优方案
"""

import math
import os

from utils.bolt_categories import get_bolt_grade_internal
from core.ga import (
    DesignInputs,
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
    MaterialHelper,
)
from core.ga.sampling import SamplingRules
from core.ga.placeholders import PlaceholderUtilizationEvaluator, FlangeRibWeightEvaluator
from core.ga.bolt_strength import check_bolt_strength
from core.ga.flange_bending import check_flange_bending
from core.ga.stiffener_weld import check_stiffener_weld


# ============================================================================
# 用户输入区（必填 5 项 + 可选 2 项）
# ============================================================================

# 必填项
DESIGN_BENDING_MOMENT = 6e7   # 设计弯矩 M (N·mm)
DESIGN_AXIAL_FORCE = 2.0e5      # 设计轴力 N (N)
# 螺栓种类与等级（见 utils/bolt_categories.py）：
# - 高强螺栓：高强8.8级、高强10.9级、高强12.9级
# - 粗制C级螺栓：C级(默认6.8级)、4.8级、6.8级、8.8级、10.9级
# - 精制A、B级螺栓：A级(默认5.6级)、A-5.6级、A-8.8级、B级、B-5.6级、B-8.8级、5.6级(AB通用)
BOLT_CATEGORY = "高强螺栓"       # 种类：'高强螺栓'、'粗制C级螺栓'、'精制A、B级螺栓'
BOLT_GRADE_IN_CATEGORY = "8.8级"  # 该种类下的等级，如 '8.8级'、'6.8级'、'5.6级'
STEEL_GRADE = "Q355"            # 钢材牌号：'Q235'、'Q355'、'Q390'、'Q420'、'Q460' 等
PIPE_DIAMETER = 250.0            # 管径 D (mm)

# 可选项
UTILIZATION_LIMIT_ECONOMY = 1.0  # 经济模式应力比上限（用户可设，默认 1.0）
UTILIZATION_LIMIT_SAFETY = 0.9   # 安全模式应力比上限（用户可设，默认 0.9）
DESIGN_MODE = DesignMode.SAFETY # 设计模式：DesignMode.SAFETY（偏安全）或 DesignMode.ECONOMY（偏经济）；采用对应模式的应力比限值
# 目标函数权重：O = w_util×应力比项 + w_weight×重量项 + w_center×螺栓中置项
# 默认规则：w_util=1，w_weight=参考质量(W_ref)，w_center=管径D(居中开启)或0(居中关闭)
W_UTIL = None    # 应力项权重，None=1；用户可设如 0.8、1.0、2.0
W_WEIGHT = None  # 重量项权重，None=参考质量；用户可设如 300、500
BOLT_CENTERING = True  # 是否考虑螺栓中置；开启时 w_center=管径D，关闭时 w_center=0
MIN_BOLT_COUNT = None         # 螺栓数下限（偶数，如 4、6、8；None 表示不限制，使用规则默认 4）
MAX_BOLT_COUNT = 12            # 螺栓数上限（偶数，如 16、24；None 表示不限制，使用规则默认上限 32）
REFERENCE_WEIGHT_KG = None     # 参考重量 (kg)：重量项 = (W/W_ref)²；None=按设计模式默认（经济300，安全500）
STIFFENER_CUT_MM = 20.0  # 加劲板与管壁、法兰交汇处切角 S (mm)，焊缝与重量计算共用，默认 20

# GA 参数（可选调整）
POPULATION_SIZE = 80             # 种群规模（建议 60～120）
GENERATIONS = 200                 # 迭代代数（默认 200 代）

# ============================================================================
# 程序主体（无需修改）
# ============================================================================

def print_section(title: str) -> None:
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def print_sub(title: str) -> None:
    print(f"\n>>> {title}\n")


def main():
    print_section("法兰盘大师")
    
    # 螺栓种类+等级 -> 内部 bolt_grade（材料库用）
    BOLT_GRADE = get_bolt_grade_internal(BOLT_CATEGORY, BOLT_GRADE_IN_CATEGORY)
    
    # 1. 构造问题定义
    inputs = DesignInputs(
        design_bending_moment=DESIGN_BENDING_MOMENT,
        design_axial_force=DESIGN_AXIAL_FORCE,
    )
    materials = MaterialSpec(
        bolt_grade=BOLT_GRADE,
        steel_grade=STEEL_GRADE,
    )
    # 按设计模式取应力比限值：经济模式 1.0，安全模式 0.9，用户可分别设定
    utilization_limit = (
        UTILIZATION_LIMIT_ECONOMY if DESIGN_MODE == DesignMode.ECONOMY else UTILIZATION_LIMIT_SAFETY
    )
    # 参考重量：用户设定时用设定值，None 时按设计模式默认（经济 300 kg，安全 500 kg）
    if REFERENCE_WEIGHT_KG is not None:
        reference_weight_kg = float(REFERENCE_WEIGHT_KG)
    else:
        reference_weight_kg = 300.0 if DESIGN_MODE == DesignMode.ECONOMY else 500.0
    # 权重规则：应力项=1，重量项=参考质量(W_ref)，位置项=管径(D)或0(居中关闭)
    w_center_val = float(PIPE_DIAMETER) if BOLT_CENTERING and PIPE_DIAMETER else 0.0
    if W_UTIL is not None and W_WEIGHT is not None:
        weights = ObjectiveWeights(w_util=float(W_UTIL), w_weight=float(W_WEIGHT), w_center=w_center_val)
    else:
        weights = ObjectiveWeights(w_util=1.0, w_weight=reference_weight_kg, w_center=w_center_val)
    
    # 螺栓数输入校验：须在 4～32 之间，且下限不得大于上限
    if MIN_BOLT_COUNT is not None:
        if MIN_BOLT_COUNT < 4 or MIN_BOLT_COUNT > 32:
            raise ValueError(f"螺栓数下限须在 4～32 之间，当前输入为 {MIN_BOLT_COUNT}")
    if MAX_BOLT_COUNT is not None:
        if MAX_BOLT_COUNT < 4 or MAX_BOLT_COUNT > 32:
            raise ValueError(f"螺栓数上限须在 4～32 之间，当前输入为 {MAX_BOLT_COUNT}")
    if MIN_BOLT_COUNT is not None and MAX_BOLT_COUNT is not None and MIN_BOLT_COUNT > MAX_BOLT_COUNT:
        raise ValueError(f"螺栓数下限不得大于上限：下限={MIN_BOLT_COUNT}，上限={MAX_BOLT_COUNT}")
    
    problem = ProblemDefinition(
        inputs=inputs,
        materials=materials,
        weights=weights,
        utilization_limit=utilization_limit,
        design_mode=DESIGN_MODE,
        pipe_diameter_mm=PIPE_DIAMETER,
        min_bolt_count=MIN_BOLT_COUNT,
        max_bolt_count=MAX_BOLT_COUNT,
        reference_weight_kg=reference_weight_kg,
        stiffener_cut_mm=STIFFENER_CUT_MM,
        seed=42,
    )
    
    # 2. 打印用户输入
    print_sub("用户输入")
    print(f"  设计弯矩 M        = {DESIGN_BENDING_MOMENT:.2e} N·mm")
    print(f"  设计轴力 N        = {DESIGN_AXIAL_FORCE:.2e} N")
    print(f"  螺栓种类          = {BOLT_CATEGORY}，等级 = {BOLT_GRADE_IN_CATEGORY}（内部：{BOLT_GRADE}）")
    print(f"  钢材牌号          = {STEEL_GRADE}")
    print(f"  管径 D            = {PIPE_DIAMETER:.0f} mm")
    print(f"  应力比限值        = 经济模式 {UTILIZATION_LIMIT_ECONOMY:.2f}，安全模式 {UTILIZATION_LIMIT_SAFETY:.2f}；当前采用 {DESIGN_MODE.value} 限值 {utilization_limit:.2f}")
    print(f"  设计模式          = {DESIGN_MODE.value}")
    if W_UTIL is not None and W_WEIGHT is not None:
        print(f"  目标函数权重      = w_util={weights.w_util}, w_weight={weights.w_weight}, w_center={weights.w_center} (用户设定)")
    else:
        print(f"  目标函数权重      = w_util={weights.w_util}, w_weight={weights.w_weight}, w_center={weights.w_center} (按设计模式默认)")
    print(f"  螺栓中置          = {'开启 (w_center=管径 D)' if BOLT_CENTERING else '关闭 (w_center=0)'}")
    print(f"  参考重量 W_ref    = {reference_weight_kg:.1f} kg" + (" (按设计模式默认：经济300/安全500)" if REFERENCE_WEIGHT_KG is None else " (用户设定)"))
    print(f"  螺栓数下限        = {MIN_BOLT_COUNT if MIN_BOLT_COUNT is not None else '不限制（默认4）'}")
    print(f"  螺栓数上限        = {MAX_BOLT_COUNT if MAX_BOLT_COUNT is not None else '不限制（默认32）'}")
    print(f"  加劲板切角 S      = {STIFFENER_CUT_MM if STIFFENER_CUT_MM is not None else '不扣减'} mm")
    
    # 3. 材料设计强度
    material_helper = MaterialHelper(materials)
    print_sub("材料设计强度（GB 50017-2017）")
    print(f"  钢材 {STEEL_GRADE}:")
    print(f"    抗拉/抗压/抗弯强度 f   = {material_helper.get_steel_f():.1f} MPa")
    print(f"    抗剪强度 fv            = {material_helper.get_steel_fv():.1f} MPa")
    print(f"  螺栓 {BOLT_GRADE}:")
    print(f"    抗拉强度设计值 ftb     = {material_helper.get_bolt_ftb():.1f} MPa")
    f_w = material_helper.get_weld_f_w()
    print(f"  对接焊缝强度 f_w       = {f_w if f_w else 'N/A'} MPa（按钢材牌号查表）")
    
    # 4. 构建约束检查器
    base_checker = BasicRuleChecker()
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
    
    # 5. 构建目标函数
    util_eval = PlaceholderUtilizationEvaluator(material_helper=material_helper)
    weight_eval = FlangeRibWeightEvaluator(material_helper=material_helper)
    objective = Objective(
        problem=problem,
        checker=checker,
        util_eval=util_eval,
        weight_eval=weight_eval,
    )
    
    # 6. 遗传算法优化
    print_sub("遗传算法优化中...")
    print(f"  种群规模 = {POPULATION_SIZE}，迭代代数 = {GENERATIONS}")
    
    rules = SamplingRules()
    sampler = InitialSampler(
        rules=rules,
        seed=problem.seed,
        r=PIPE_DIAMETER / 2.0,  # 法兰盘内径
        bolt_grade=BOLT_GRADE,
        min_bolt_count=MIN_BOLT_COUNT,
        max_bolt_count=MAX_BOLT_COUNT,
    )
    
    config = GAConfig(
        population_size=POPULATION_SIZE,
        generations=GENERATIONS,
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

    # 7. 绘制 GA 最优解目标函数值随迭代次数的下降曲线
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        gens = list(range(len(result.history_best)))
        plt.figure(figsize=(8, 5))
        plt.plot(gens, result.history_best, "b-", linewidth=1.5, label="Best O")
        plt.xlabel("Iteration (generation)")
        plt.ylabel("Objective value O")
        plt.title("GA: Best Objective vs. Iteration")
        plt.grid(True, alpha=0.3)
        plt.legend()
        out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ga_convergence.png")
        plt.savefig(out_path, dpi=150)
        plt.close()
        print_sub("收敛曲线")
        print(f"  已保存: {out_path}")
    except Exception as e:
        print_sub("收敛曲线")
        print(f"  绘图跳过: {e}")

    # 8. 输出结果
    print_section("优化结果")
    
    if result.best_breakdown.violations:
        print("\n[警告] 最优方案仍有约束违反:")
        for v in result.best_breakdown.violations:
            print(f"  - {v.code}: {v.message}")
        print(f"\n目标函数值 = {result.best_f:.4e}（含惩罚）")
    else:
        x = result.best_x
        # 预先计算 B、e 及法兰板所需厚度 t_required，用于设计结果与验算输出
        B_calc = x.R - PIPE_DIAMETER / 2.0
        e_calc = x.R1 - PIPE_DIAMETER / 2.0
        problem_temp = ProblemDefinition(
            inputs=inputs,
            materials=materials,
            weights=weights,
            utilization_limit=utilization_limit,
            pipe_diameter_mm=PIPE_DIAMETER,
            flange_plate_thickness=1000.0,
            stiffener_B=B_calc,
            stiffener_e=e_calc,
            seed=42,
        )
        ok_f, det_f = check_flange_bending(problem_temp, x, material_helper)
        t_required = det_f.get("t_required") if not det_f.get("skipped") else None
        t_flange_ceil = int(math.ceil(t_required)) if t_required is not None and t_required > 0 else None
        # R、R1 进一法取整（mm）；加劲肋厚度 t 须满足 t > h/15 且为整数
        R_ceil = int(math.ceil(x.R))
        R1_ceil = int(math.ceil(x.R1))
        t_min_stiff = int(math.floor(x.h / 15.0)) + 1  # 最小整数 > h/15
        t_stiff_int = max(int(math.ceil(x.t)), t_min_stiff)  # 取整且满足 t > h/15

        print_sub("最优设计方案")
        print(f"  螺栓数量 n        = {x.n} 个")
        print(f"  螺栓直径 d        = {x.d:.0f} mm (M{x.d:.0f})")
        print(f"  法兰盘外径 R      = {R_ceil} mm (经计算，进1法取整)")
        print(f"  螺栓圆半径 R1     = {R1_ceil} mm (经计算，进1法取整)")
        print(f"  法兰盘厚度 t_flange = {t_flange_ceil} mm (经计算，进1法取整)" if t_flange_ceil is not None else "  法兰盘厚度 t_flange = N/A (无法计算)")
        print(f"  加劲肋高度 h      = {x.h:.1f} mm")
        print(f"  加劲肋厚度 t      = {t_stiff_int} mm (t > h/15，整数)")

        print_sub("验算结果")

        # 螺栓承载力
        ok_bolt, det_bolt = check_bolt_strength(problem, x, material_helper)
        print(f"  [螺栓承载力 5.9.2-1] {'通过' if ok_bolt else '不通过'}")
        print(f"    N_max^b = {det_bolt['N_max_b']/1000:.2f} kN")
        print(f"    N_f^b   = {det_bolt['N_f_b']/1000:.2f} kN")
        print(f"    应力比  = {det_bolt['utilization']:.3f} (限值 {utilization_limit:.2f})")
        
        # 法兰板抗弯（t_required 已在上方计算）；应力比按设计厚度 t_flange_ceil 计算，否则会因传入 1000 而接近 0
        ok_flange = ok_f
        det_flange = det_f
        skipped_f = det_flange.get("skipped", True) or "error" in det_flange or "Mmax" not in det_flange
        if not skipped_f:
            Mmax = det_flange.get("Mmax")
            f_steel = det_flange.get("f")
            if Mmax is not None and f_steel and t_flange_ceil and t_flange_ceil > 0:
                utilization_flange_display = (5.0 * Mmax) / (f_steel * (t_flange_ceil ** 2))
            else:
                utilization_flange_display = det_flange.get("utilization_flange", 0.0)
            print(f"  [法兰板抗弯 5.9.2-2～4] {'通过' if ok_flange else '不通过'}")
            if Mmax is not None:
                print(f"    Mmax        = {det_flange.get('Mmax', 0):.2f} N·mm/mm")
                print(f"    t_required  = {det_flange.get('t_required', 0):.2f} mm")
            print(f"    t_flange    = {t_flange_ceil} mm (进1法取整采用)" if t_flange_ceil is not None else f"    t_flange    = {det_flange.get('t_flange', 0):.2f} mm")
            t_label = f" (按 t_flange={t_flange_ceil} mm 计算)" if (t_flange_ceil is not None and t_flange_ceil > 0) else ""
            print(f"    应力比      = {utilization_flange_display:.3f}{t_label}")
        else:
            msg = det_flange.get("error") or det_flange.get("message") or "跳过"
            print(f"  [法兰板抗弯 5.9.2-2～4] {msg}")

        # 加劲板焊缝（使用 B_calc、e_calc）；应力比限值同经济/安全模式（与螺栓、法兰一致）
        ok_stiff, det_stiff = check_stiffener_weld(problem_temp, x, material_helper)
        skipped_s = det_stiff.get("skipped", True) or "error" in det_stiff
        if not skipped_s and det_stiff.get("f_eff") is not None:
            f_eff = det_stiff.get("f_eff", 0)
            f_w = det_stiff.get("f_w", 0)
            u_limit = det_stiff.get("utilization_limit", 0)
            u_weld = det_stiff.get("utilization_weld")
            print(f"  [加劲板焊缝 5.9.2-5～8] {'通过' if ok_stiff else '不通过'}")
            print(f"    应力比限值（经济/安全模式）= {u_limit:.2f}；f_eff = f_w×限值 = {f_w:.2f}×{u_limit:.2f} = {f_eff:.2f} MPa")
            if u_weld is not None:
                print(f"    焊缝应力比（max(应力/f_w)）= {u_weld:.3f} (限值 {u_limit:.2f})")
            print(f"    竖向剪应力 τ_I  = {det_stiff.get('tau_I', 0):.2f} MPa (限值 {f_eff:.2f})")
            print(f"    竖向弯应力 σ_f  = {det_stiff.get('sigma_f', 0):.2f} MPa (限值 {f_eff:.2f})")
            print(f"    竖向组合应力     = {det_stiff.get('sigma_eq', 0):.2f} MPa (限值 {1.1*f_eff:.2f})")
            print(f"    水平正应力 σ_I  = {det_stiff.get('sigma_I', 0):.2f} MPa (限值 {f_eff:.2f})")
        else:
            msg = det_stiff.get("error") or det_stiff.get("message") or "跳过"
            print(f"  [加劲板焊缝 5.9.2-5～8] {msg}")

        # 二次校验：任一项不通过则提示不可作为合格设计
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
        
        print_sub("重量与目标函数")
        w_ref = getattr(problem, "reference_weight_kg", None) or 100.0
        wu, ww = weights.w_util, weights.w_weight
        wc = weights.w_center
        print(f"  总重量 W          = {result.best_breakdown.weight_value:.2f} kg")
        print(f"  参考重量 W_ref    = {w_ref:.1f} kg（重量项 = (W/W_ref)²，与应力比项、螺栓中置项形式一致）")
        s_in = getattr(problem, "stiffener_cut_mm", None)
        if s_in is not None:
            print(f"    (法兰盘圆环 + 加劲肋 + 螺栓，加劲肋切角 S=%s mm)" % (s_in,))
        else:
            print(f"    (法兰盘圆环 + 加劲肋 + 螺栓，密度 7850 kg/m^3)")
        print(f"  所用权重系数      = w_util={wu}, w_weight={ww}, w_center={wc}")
        util_weighted = wu * result.best_breakdown.util_term
        weight_weighted = ww * result.best_breakdown.weight_term
        center_weighted = wc * result.best_breakdown.center_term
        print(f"  目标函数值 O      = {result.best_f:.4f}（各项均为无量纲）")
        print(f"    应力比项        = util_term x w_util   = {util_weighted:.4f}  (util_term={result.best_breakdown.util_term:.4f}, w_util={wu})")
        print(f"    重量项          = (W/W_ref)² x w_weight = {weight_weighted:.4f}  ((W/W_ref)²={result.best_breakdown.weight_term:.4f}, w_weight={ww})")
        print(f"    螺栓中置项      = center_term x w_center = {center_weighted:.4f}  (center_term={result.best_breakdown.center_term:.4f}, R1_ideal={result.best_breakdown.center_value:.1f} mm, w_center={wc})")
        
        print_sub("计算得到的几何参数")
        print(f"  法兰盘外径 R      = {R_ceil} mm (进1法取整)")
        print(f"  螺栓圆半径 R1     = {R1_ceil} mm (进1法取整)")
        print(f"  加劲板宽度 B      = {R_ceil - PIPE_DIAMETER / 2.0:.1f} mm (R - D/2)")
        print(f"  偏心距 e          = {R1_ceil - PIPE_DIAMETER / 2.0:.1f} mm (R1 - D/2)")
        if t_flange_ceil is not None:
            L_calc = 4 * t_flange_ceil
            print(f"  单根螺栓长度 L    = {L_calc} mm (法兰板厚度的4倍，4*t_flange)")
        else:
            print(f"  单根螺栓长度 L    = N/A (需先有法兰板厚度 t_flange)")
        print(f"  加劲肋厚度 t      = {t_stiff_int} mm (须满足 t > h/15 = {x.h/15:.2f}，整数)")
        if t_required is not None:
            print(f"  法兰板计算厚度 t_required = {t_required:.2f} mm，进1法取整后 t_flange = {t_flange_ceil} mm")
        else:
            print(f"  法兰板厚度 t_flange = N/A (无法计算)")
    
    print_section("设计完成")
    print("  详细验算报告可调用 check_bolt_strength、check_flange_bending、check_stiffener_weld 查看。")
    print()


if __name__ == "__main__":
    main()
