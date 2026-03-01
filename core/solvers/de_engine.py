"""差分进化（DE）求解器：与 GA 共用目标函数、约束与修复逻辑，返回与 GAResult 相同结构便于切换。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple
import math
import random

from core.common import DesignVars, DesignMode, ProblemDefinition
from .objective import Objective, ObjectiveBreakdown
from .ga_engine import GAResult, repair_construction
from .sampling import _is_high_strength_bolt


@dataclass(frozen=True)
class DEConfig:
    population_size: int = 80
    generations: int = 400
    F: float = 0.8   # 缩放因子（差分权重）
    CR: float = 0.9  # 交叉概率
    # 收敛模式："fixed"=固定代数停止，"convergence"=连续若干代无改进则停止
    stop_mode: str = "convergence"
    convergence_patience: int = 50  # 连续收敛代数（仅 stop_mode=="convergence" 时有效，应 >= 50）
    seed: Optional[int] = None


def _get_R_bounds(problem: ProblemDefinition, rules) -> Tuple[float, float]:
    """根据 problem 与 rules 得到 R 的上下界（浮点）。"""
    pipe_D = getattr(problem, "pipe_diameter_mm", None) or 0
    use_safety = getattr(problem, "design_mode", None) == DesignMode.SAFETY
    if pipe_D and pipe_D > 0:
        if use_safety:
            R_min = rules.R_ratio_to_D_min_safety * pipe_D
            R_max = rules.R_ratio_to_D_max_safety * pipe_D
        else:
            R_min = rules.R_ratio_to_D_min * pipe_D
            R_max = rules.R_ratio_to_D_max * pipe_D
    else:
        R_min, R_max = rules.R_range_fallback_safety if use_safety else rules.R_range_fallback
    return float(R_min), float(R_max)


def get_bounds(problem: ProblemDefinition, rules) -> Tuple[List[float], List[float]]:
    """返回 6 维向量的下界 lb 与上界 ub：[n, d, R, R1, h, t]。"""
    min_n = float(getattr(problem, "min_bolt_count", None) or 4)
    max_n = float(getattr(problem, "max_bolt_count", None) or 32)
    dm = list(rules.bolt_diameters_mm)
    d_min = float(min(dm)) if dm else 16.0
    d_max = float(max(dm)) if dm else 60.0
    R_min, R_max = _get_R_bounds(problem, rules)
    R1_min = R_min * rules.R1_ratio_range[0]
    R1_max = R_max * rules.R1_ratio_range[1]
    h_min, h_max = rules.h_range[0], rules.h_range[1]
    t_min, t_max = rules.t_range[0], rules.t_range[1]
    lb = [min_n, d_min, R_min, R1_min, h_min, t_min]
    ub = [max_n, d_max, R_max, R1_max, h_max, t_max]
    return lb, ub


def design_vars_to_vec(x: DesignVars) -> List[float]:
    """DesignVars -> 6 维连续向量。"""
    return [float(x.n), float(x.d), float(x.R), float(x.R1), float(x.h), float(x.t)]


def vec_to_design_vars(v: List[float]) -> DesignVars:
    """向量 -> DesignVars（未修复，仅取整/截断）。"""
    n = int(round(v[0]))
    d = float(v[1])
    R = int(round(v[2]))
    R1 = int(round(v[3]))
    h = int(round(v[4]))
    t = int(round(v[5]))
    return DesignVars(n=n, d=d, R=R, R1=R1, h=h, t=t)


class DEEngine:
    def __init__(
        self,
        problem: ProblemDefinition,
        objective: Objective,
        sampler,
        checker,
        rules,
        config: DEConfig,
        logger: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.problem = problem
        self.objective = objective
        self.sampler = sampler
        self.checker = checker
        self.rules = rules
        self.cfg = config
        self.rng = random.Random(config.seed if config.seed is not None else problem.seed)
        self.log = logger or (lambda _msg: None)

    def run(self) -> GAResult:
        lb, ub = get_bounds(self.problem, self.rules)
        npop = self.cfg.population_size
        F = self.cfg.F
        CR = self.cfg.CR

        # 初始种群：与 GA 一致，用 sampler 生成 DesignVars，再转成向量
        pop_design: List[DesignVars] = []
        for _ in range(npop):
            x = self.sampler.sample_one()
            pop_design.append(repair_construction(self.problem, self.rules, x, self.rng))
        while len(pop_design) < npop:
            pop_design.append(repair_construction(self.problem, self.rules, self.sampler.sample_one(), self.rng))

        pop = [design_vars_to_vec(x) for x in pop_design]
        dim = 6

        def evaluate_vec(v: List[float]) -> Tuple[float, ObjectiveBreakdown]:
            x = vec_to_design_vars(v)
            x = repair_construction(self.problem, self.rules, x, self.rng)
            b = self.objective.evaluate(x)
            return b.total, b

        fits: List[float] = []
        breakdowns: List[ObjectiveBreakdown] = []
        for i in range(npop):
            f, br = evaluate_vec(pop[i])
            fits.append(f)
            breakdowns.append(br)

        best_i = min(range(npop), key=lambda i: fits[i])
        best_x = pop_design[best_i]
        best_b = breakdowns[best_i]
        history_best: List[float] = [best_b.total]
        use_convergence_stop = (getattr(self.cfg, "stop_mode", "fixed") == "convergence")
        patience = getattr(self.cfg, "convergence_patience", 50)
        gens_without_improvement = 0
        prev_best = best_b.total

        for g in range(self.cfg.generations - 1):
            for i in range(npop):
                # 选三个互不相等且不等于 i 的索引
                idxs = [idx for idx in range(npop) if idx != i]
                r1, r2, r3 = self.rng.sample(idxs, 3)
                # 变异: v = x_r1 + F * (x_r2 - x_r3)
                v = [pop[r1][j] + F * (pop[r2][j] - pop[r3][j]) for j in range(dim)]
                # 边界处理
                for j in range(dim):
                    v[j] = max(lb[j], min(ub[j], v[j]))
                # 二项交叉: u 从 x_i 与 v 按 CR 交叉，至少一维来自 v
                u = list(pop[i])
                j_rand = self.rng.randrange(dim)
                for j in range(dim):
                    if self.rng.random() < CR or j == j_rand:
                        u[j] = v[j]
                # 解码、修复、评估
                x_cand = vec_to_design_vars(u)
                x_cand = repair_construction(self.problem, self.rules, x_cand, self.rng)
                br_cand = self.objective.evaluate(x_cand)
                f_cand = br_cand.total
                if f_cand < fits[i]:
                    pop[i] = design_vars_to_vec(x_cand)
                    pop_design[i] = x_cand
                    fits[i] = f_cand
                    breakdowns[i] = br_cand
                    if f_cand < best_b.total:
                        best_x = x_cand
                        best_b = br_cand
            history_best.append(best_b.total)
            # 有改进：目标值相对降低超过万分之一；否则视为无改进
            if prev_best > 0:
                improved = best_b.total < prev_best * (1.0 - 1e-4)
            else:
                improved = best_b.total < prev_best
            if improved:
                gens_without_improvement = 0
                prev_best = best_b.total
            else:
                gens_without_improvement += 1
            if (g + 2) % max(1, self.cfg.generations // 10) == 0:
                self.log(f"[DE] gen={g+2}/{self.cfg.generations}, best={best_b.total:.6g}, feasible={'yes' if best_b.penalty==0 else 'no'}")
            if use_convergence_stop and gens_without_improvement >= patience:
                self.log(f"[DE] 连续 {gens_without_improvement} 代无改进，提前停止 (gen={g+2})")
                break

        return GAResult(
            best_x=best_x,
            best_f=best_b.total,
            best_breakdown=best_b,
            history_best=tuple(history_best),
        )
