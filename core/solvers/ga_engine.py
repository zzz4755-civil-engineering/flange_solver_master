"""遗传算法求解器（骨架实现，支持离散+连续混合变量）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple
import math
import random

from core.common import DesignVars, DesignMode, ProblemDefinition
from .objective import Objective, ObjectiveBreakdown
from .sampling import _is_high_strength_bolt
from utils.bolt_specs import (
    get_bolt_spec,
    get_nearest_standard_diameter,
    get_standard_hole_diameter,
)


def _normalize_bolt_diameter_static(rules, d: float, rng: random.Random) -> float:
    """确保螺栓直径必为螺栓规格表中的规格（表内精确值），供 GA/DE 共用；优化与验算只用表内规格及对应有效直径。"""
    nearest = get_nearest_standard_diameter(d)
    if nearest is not None:
        return nearest
    return float(rng.choice(list(rules.bolt_diameters_mm)))


def repair_construction(problem: ProblemDefinition, rules, x: DesignVars, rng: random.Random) -> DesignVars:
    """
    使个体满足构造要求（与 sampling 规则一致）。供 GA 与 DE 共用。
    """
    n = int(x.n)
    d = _normalize_bolt_diameter_static(rules, x.d, rng)
    h, t, R, R1 = x.h, x.t, x.R, x.R1

    min_n = getattr(problem, "min_bolt_count", None) or 4
    max_n = getattr(problem, "max_bolt_count", None) or 32
    n = max(min_n, min(max_n, n))
    if n % 2 != 0:
        n = max(min_n, n - 1)
    if n % 2 != 0:
        n = min(max_n, n + 1)
    n = max(min_n, min(max_n, n))

    h = int(round(float(h) / rules.h_step) * rules.h_step)
    h = max(int(rules.h_min), min(int(rules.h_max), h))

    t_min_valid = max(rules.t_min, math.floor(h / 15.0) + 1)
    t = max(t_min_valid, min(rules.t_range[1], float(t)))
    t = int(round(t))

    r = (getattr(problem, "pipe_diameter_mm", None) or 0) / 2.0
    bolt_spec = get_bolt_spec(bolt_diameter=d)
    d0 = get_standard_hole_diameter(d)
    R, R1 = int(round(float(R))), int(round(float(R1)))
    if bolt_spec is not None and d0 is not None:
        R1_min_socket = r + 0.5 * bolt_spec.socket_size + rules.r_redundancy
        R1_min_center = n * (3.0 * d0 + t) / (2.0 * math.pi)
        R1_min = int(math.ceil(max(R1_min_socket, R1_min_center)))
        bolt_grade = getattr(problem.materials, "bolt_grade", None) or ""
        min_ratio = (
            rules.R_R1_min_ratio_d0_high_strength
            if _is_high_strength_bolt(bolt_grade)
            else rules.R_R1_min_ratio_d0_normal
        )
        gap_min = int(math.ceil(min_ratio * d0))
        gap_max = int(math.floor(rules.R_R1_max_ratio_d0 * d0))
        R1 = max(R1_min, min(R - gap_min, R1))
        gap = max(gap_min, min(gap_max, R - R1))
        R = R1 + gap
        pipe_D = 2.0 * r
        use_safety_range = getattr(problem, "design_mode", None) == DesignMode.SAFETY
        if pipe_D > 0:
            if use_safety_range:
                R_min = int(math.ceil(rules.R_ratio_to_D_min_safety * pipe_D))
                R_max = int(math.floor(rules.R_ratio_to_D_max_safety * pipe_D))
            else:
                R_min = int(math.ceil(rules.R_ratio_to_D_min * pipe_D))
                R_max = int(math.floor(rules.R_ratio_to_D_max * pipe_D))
        else:
            if use_safety_range:
                R_min = int(rules.R_range_fallback_safety[0])
                R_max = int(rules.R_range_fallback_safety[1])
            else:
                R_min = int(rules.R_range_fallback[0])
                R_max = int(rules.R_range_fallback[1])
        R = max(R_min, min(R_max, R))
        R1 = R - gap
        if R1 < R1_min:
            R = R1_min + gap
            R1 = R1_min
    else:
        pipe_D = getattr(problem, "pipe_diameter_mm", None) or 0
        use_safety_range = getattr(problem, "design_mode", None) == DesignMode.SAFETY
        if pipe_D and pipe_D > 0:
            if use_safety_range:
                R_min = int(math.ceil(rules.R_ratio_to_D_min_safety * pipe_D))
                R_max = int(math.floor(rules.R_ratio_to_D_max_safety * pipe_D))
            else:
                R_min = int(math.ceil(rules.R_ratio_to_D_min * pipe_D))
                R_max = int(math.floor(rules.R_ratio_to_D_max * pipe_D))
        else:
            if use_safety_range:
                R_min = int(rules.R_range_fallback_safety[0])
                R_max = int(rules.R_range_fallback_safety[1])
            else:
                R_min = int(rules.R_range_fallback[0])
                R_max = int(rules.R_range_fallback[1])
            R = max(R_min, min(R_max, R))
            R1 = max(0, min(R - 1, R1))

    return DesignVars(n=n, d=d, R=R, R1=R1, h=h, t=t)


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 80
    generations: int = 400
    elite_ratio: float = 0.1
    tournament_k: int = 3
    crossover_rate: float = 0.9
    mutation_rate: float = 0.2

    # 变异幅度：R 步长 5 mm；R1 由 R 的比值生成（比值扰动后 R1=ratio*R）
    mutate_R_sigma: float = 5.0
    mutate_R1_sigma: float = 5.0
    mutate_h_sigma: float = 10.0
    mutate_t_sigma: float = 2.0

    # 收敛模式："fixed"=固定代数停止，"convergence"=连续若干代无改进则停止
    stop_mode: str = "convergence"
    convergence_patience: int = 50  # 连续收敛代数（仅 stop_mode=="convergence" 时有效，应 >= 50）

    seed: Optional[int] = None


@dataclass(frozen=True)
class GAResult:
    best_x: DesignVars
    best_f: float
    best_breakdown: ObjectiveBreakdown
    history_best: Tuple[float, ...]


class GAEngine:
    def __init__(
        self,
        problem: ProblemDefinition,
        objective: Objective,
        sampler,
        checker,
        rules,
        config: GAConfig,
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

    def _tournament_select(self, pop: List[DesignVars], fits: List[float]) -> DesignVars:
        k = max(2, int(self.cfg.tournament_k))
        idxs = [self.rng.randrange(len(pop)) for _ in range(k)]
        best_i = min(idxs, key=lambda i: fits[i])
        return pop[best_i]

    def _normalize_bolt_diameter(self, d: float) -> float:
        """确保螺栓直径是标准规格值"""
        return _normalize_bolt_diameter_static(self.rules, d, self.rng)

    def _repair_construction(self, x: DesignVars) -> DesignVars:
        """使个体满足构造要求（委托共用函数）。"""
        return repair_construction(self.problem, self.rules, x, self.rng)

    def _crossover(self, a: DesignVars, b: DesignVars) -> Tuple[DesignVars, DesignVars]:
        # 简单的"按变量交换"交叉（离散变量也可以交换）
        if self.rng.random() > self.cfg.crossover_rate:
            return a, b

        mask = [self.rng.random() < 0.5 for _ in range(6)]
        aa = [a.n, a.d, a.R, a.R1, a.h, a.t]
        bb = [b.n, b.d, b.R, b.R1, b.h, b.t]
        for i, m in enumerate(mask):
            if m:
                aa[i], bb[i] = bb[i], aa[i]
        
        # 确保螺栓直径是标准规格值；R、R1、h、t 以整数参与
        d_a = self._normalize_bolt_diameter(float(aa[1]))
        d_b = self._normalize_bolt_diameter(float(bb[1]))
        def to_int_vars(aa_i):
            R_i = int(round(float(aa_i[2])))
            R1_i = int(round(float(aa_i[3])))
            h_i = int(round(float(aa_i[4]) / 10.0) * 10)
            h_i = max(80, min(300, h_i))
            t_i = int(round(float(aa_i[5])))
            return (int(aa_i[0]), R_i, R1_i, h_i, t_i)
        na, Ra, R1a, ha, ta = to_int_vars(aa)
        nb, Rb, R1b, hb, tb = to_int_vars(bb)
        return (
            DesignVars(n=na, d=d_a, R=Ra, R1=R1a, h=ha, t=ta),
            DesignVars(n=nb, d=d_b, R=Rb, R1=R1b, h=hb, t=tb),
        )

    def _mutate(self, x: DesignVars) -> DesignVars:
        if self.rng.random() > self.cfg.mutation_rate:
            return self._repair_construction(x)

        n = x.n
        d = x.d
        R = x.R
        R1 = x.R1
        h = x.h
        t = x.t

        # 离散变量：随机跳到标准值（螺栓数在用户规定的下限与上限之间）
        if self.rng.random() < 0.3:
            min_n = getattr(self.problem, "min_bolt_count", None)
            max_n = getattr(self.problem, "max_bolt_count", None)
            counts = [
                c for c in self.rules.bolt_counts
                if (min_n is None or c >= min_n) and (max_n is None or c <= max_n)
            ]
            if counts:
                n = int(self.rng.choice(counts))
        if self.rng.random() < 0.3:
            d = float(self.rng.choice(list(self.rules.bolt_diameters_mm)))
        else:
            d = self._normalize_bolt_diameter(d)

        # 连续变量：R 高斯扰动后取整；R1 由 R 的比值生成（ratio = R1/R，比值在 R1_ratio_range 内扰动）
        R = int(round(float(R) + self.rng.gauss(0.0, self.cfg.mutate_R_sigma)))
        ratio = R1 / R if R > 0 else 0.8
        ratio = max(self.rules.R1_ratio_range[0], min(self.rules.R1_ratio_range[1], ratio + self.rng.gauss(0.0, 0.03)))
        R1 = int(round(ratio * R))
        h = int(round(float(h) / 10.0) * 10) + int(round(self.rng.gauss(0.0, self.cfg.mutate_h_sigma)))
        h = int(round(h / 10.0) * 10)
        t = int(round(float(t) + self.rng.gauss(0.0, self.cfg.mutate_t_sigma)))

        x_mut = DesignVars(n=n, d=d, R=R, R1=R1, h=h, t=t)
        return self._repair_construction(x_mut)

    def run(self) -> GAResult:
        # 初始化种群（尽量可行）
        pop = self.sampler.sample_initial_population(
            self.problem,
            size=self.cfg.population_size,
            checker=self.checker,
        )
        if len(pop) < max(4, int(self.cfg.population_size * 0.3)):
            # 允许少量不可行体进入，让hard penalty淘汰；避免卡死
            while len(pop) < self.cfg.population_size:
                pop.append(self.sampler.sample_one())

        def eval_pop(p: List[DesignVars]) -> Tuple[List[float], List[ObjectiveBreakdown]]:
            brs: List[ObjectiveBreakdown] = []
            fs: List[float] = []
            for x in p:
                b = self.objective.evaluate(x)
                brs.append(b)
                fs.append(b.total)
            return fs, brs

        fits, breakdowns = eval_pop(pop)
        best_i = min(range(len(pop)), key=lambda i: fits[i])
        best_x = pop[best_i]
        best_b = breakdowns[best_i]
        history_best = [best_b.total]

        elite_n = max(1, int(self.cfg.population_size * self.cfg.elite_ratio))
        use_convergence_stop = (getattr(self.cfg, "stop_mode", "fixed") == "convergence")
        patience = getattr(self.cfg, "convergence_patience", 50)
        gens_without_improvement = 0
        # 目标函数值相对降低超过万分之一才计为“有改进”，否则计为“无改进”
        rel_eps = 1e-4

        for g in range(self.cfg.generations):
            # 精英保留
            ranked = sorted(range(len(pop)), key=lambda i: fits[i])
            elites = [pop[i] for i in ranked[:elite_n]]

            # 生成子代
            children: List[DesignVars] = []
            while len(children) < self.cfg.population_size - elite_n:
                p1 = self._tournament_select(pop, fits)
                p2 = self._tournament_select(pop, fits)
                c1, c2 = self._crossover(p1, p2)
                c1 = self._mutate(c1)
                c2 = self._mutate(c2)
                children.append(c1)
                if len(children) < self.cfg.population_size - elite_n:
                    children.append(c2)

            pop = elites + children
            fits, breakdowns = eval_pop(pop)

            cur_i = min(range(len(pop)), key=lambda i: fits[i])
            cur_x = pop[cur_i]
            cur_b = breakdowns[cur_i]
            history_best.append(cur_b.total)

            # 有改进：目标值相对降低超过万分之一；否则视为无改进
            prev_best_val = best_b.total
            if prev_best_val > 0:
                improved = cur_b.total < prev_best_val * (1.0 - 1e-4)
            else:
                improved = cur_b.total < prev_best_val
            if improved:
                best_x, best_b = cur_x, cur_b
                gens_without_improvement = 0
            else:
                gens_without_improvement += 1

            if (g + 1) % max(1, self.cfg.generations // 10) == 0:
                self.log(f"[GA] gen={g+1}/{self.cfg.generations}, best={best_b.total:.6g}, feasible={'yes' if best_b.penalty==0 else 'no'}")

            if use_convergence_stop and gens_without_improvement >= patience:
                self.log(f"[GA] 连续 {gens_without_improvement} 代无改进，提前停止 (gen={g+1})")
                break

        return GAResult(
            best_x=best_x,
            best_f=best_b.total,
            best_breakdown=best_b,
            history_best=tuple(history_best),
        )
