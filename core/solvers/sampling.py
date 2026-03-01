"""初始样本生成：根据构造规律生成"有规则的随机样本"。

生成顺序：
1. n（螺栓个数）先确定 - 偶数且不小于4
2. d（螺栓直径）由 n 决定 - 按照已录入规格进行选取
3. h（加劲板高度）确定 - 10的倍数，且不小于80mm
4. t（加劲板厚度）由 h 决定 - 大于 h/15，且不小于 5mm，且为整数
5. R1（螺栓排布半径）由 d、t、n 决定 - 需满足套筒操作空间和螺栓中心距要求
6. R（法兰盘外径）由 R1 和 d0 决定 - 根据螺栓等级确定：
   - ABC级普通螺栓：R-R1 >= 1.2d0 且 <= 4d0
   - 高强螺栓：R-R1 >= 1.5d0 且 <= 4d0

注意：加劲板与管壁、法兰交汇处切角 S（默认 20mm）由 problem.stiffener_cut_mm 提供，用于焊缝与重量计算。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple
import math

import random

from core.common import DesignVars, ProblemDefinition
from utils.bolt_categories import is_high_strength_bolt_grade
from utils.bolt_specs import (
    STANDARD_BOLT_DIAMETERS,
    get_available_bolt_diameters_in_range,
    get_bolt_diameter_range,
    get_bolt_spec,
    get_standard_hole_diameter,
    get_socket_size,
)


def _get_default_bolt_diameters() -> tuple[float, ...]:
    """获取默认螺栓直径列表（M16-M60，适合法兰连接）"""
    return tuple(get_available_bolt_diameters_in_range(16.0, 60.0))


def _get_default_bolt_counts(min_n: int = 4, max_n: int = 32) -> Tuple[int, ...]:
    """获取默认螺栓数量列表（偶数，4~32）"""
    min_n = max(4, min_n)
    if min_n % 2 != 0:
        min_n += 1
    max_n = max(min_n, max_n)
    if max_n % 2 != 0:
        max_n -= 1
    return tuple(range(min_n, max_n + 1, 2))


def _is_high_strength_bolt(bolt_grade: str) -> bool:
    """判断是否为高强螺栓（仅「高强螺栓」种类：高强-8.8级、高强-10.9级、12.9级；C级下的8.8/10.9级不算）。
    
    Args:
        bolt_grade: 内部螺栓等级字符串，如 '高强-8.8级', 'C级', '8.8级'
    
    Returns:
        True 表示高强螺栓（R 约束用 1.5d0），False 表示普通螺栓（1.2d0）
    """
    return is_high_strength_bolt_grade(bolt_grade)


@dataclass(frozen=True)
class SamplingRules:
    # n（螺栓个数）：偶数且不小于4
    min_bolt_count: int = 4  # 最小螺栓数量
    max_bolt_count: int = 32  # 最大螺栓数量（可根据需要调整）
    bolt_counts: Tuple[int, ...] = (4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32)  # GA 变异用

    # 使用标准螺栓直径列表（从螺栓规格库获取）
    # 默认使用标准规格库中M16-M60的直径（适合法兰连接）
    bolt_diameters_mm: Sequence[float] = _get_default_bolt_diameters()

    # h（加劲板高度）：10的倍数，且不小于80mm
    h_min: float = 80.0  # 最小高度 (mm)
    h_max: float = 300.0  # 最大高度 (mm)，可根据需要调整
    h_step: float = 10.0  # 高度步长（10的倍数）
    
    # t（加劲板厚度）：大于 h/15，且不小于 5mm，且为整数
    t_min: float = 5.0  # 最小厚度 (mm)
    t_h_min_ratio: float = 1.0 / 15.0  # t > h/15（取整后为 floor(h/15)+1）
    t_step: float = 1.0  # 厚度步长（整数 mm）
    
    # R1约束参数
    r_redundancy: float = 10.0  # δ冗余度 (mm)，默认10mm
    # 注意：R1-r中的r需要从设计输入中获取，如果未提供则假设r=0
    
    # R约束参数（相对于R1和d0）
    # 注意：最小比值会根据螺栓等级动态调整
    # - ABC级普通螺栓：R-R1 >= 1.2*d0
    # - 高强螺栓：R-R1 >= 1.5*d0
    R_R1_min_ratio_d0_normal: float = 1.2  # 普通螺栓的最小比值
    R_R1_min_ratio_d0_high_strength: float = 1.5  # 高强螺栓的最小比值
    R_R1_max_ratio_d0: float = 4.0  # R-R1 <= 4.0*d0（两种螺栓等级相同）

    # GA 变异/修复时 R、R1 的范围（经济模式）
    # R 取值范围：管直径 D 的 0.55 倍至 1.25 倍（D 未给时用 R_range_fallback）
    R_ratio_to_D_min: float = 0.55  # R >= 0.55*D
    R_ratio_to_D_max: float = 1.25  # R <= 1.25*D
    R_range_fallback: Tuple[float, float] = (200.0, 800.0)  # 管径 D 未给时 R 的上下限 (mm)
    # 安全模式：允许更大 R（更大法兰、更低应力比），与经济模式区分
    R_ratio_to_D_min_safety: float = 0.55  # 与经济一致
    R_ratio_to_D_max_safety: float = 1.5   # R <= 1.5*D，比经济模式 1.25 更宽
    R_range_fallback_safety: Tuple[float, float] = (200.0, 1000.0)  # 管径未给时安全模式 R 上限 1000 mm
    R1_ratio_range: Tuple[float, float] = (0.5, 0.95)  # R1/R 比值范围
    h_range: Tuple[float, float] = (80.0, 300.0)  # 加劲肋高度 h (mm)
    t_range: Tuple[float, float] = (5.0, 30.0)  # 加劲肋厚度 t (mm)


class InitialSampler:
    def __init__(
        self, 
        rules: SamplingRules, 
        seed: Optional[int] = None, 
        r: float = 0.0,
        bolt_grade: Optional[str] = None,
        min_bolt_count: Optional[int] = None,
        max_bolt_count: Optional[int] = None,
    ) -> None:
        """
        初始化采样器
        
        Args:
            rules: 采样规则
            seed: 随机种子
            r: 法兰盘内径或基准半径 (mm)，用于R1约束计算，默认0.0
            bolt_grade: 螺栓等级，如 '8.8级', '10.9级', 'C级'，用于确定R的约束条件，默认None（使用普通螺栓规则）
            min_bolt_count: 螺栓数下限（用户规定），None 表示不限制（使用规则默认 4）
            max_bolt_count: 螺栓数上限（用户规定），None 表示不限制
        """
        self.rules = rules
        self.rng = random.Random(seed)
        self.r = r  # 法兰盘内径或基准半径
        self.bolt_grade = bolt_grade  # 螺栓等级
        self.min_bolt_count = min_bolt_count  # 螺栓数下限（用户规定）
        self.max_bolt_count = max_bolt_count  # 螺栓数上限（用户规定）

    def _sample_bolt_count(self) -> int:
        """生成螺栓数量n：偶数且不小于用户下限（或4），不超过用户规定的螺栓数上限"""
        min_n = max(self.rules.min_bolt_count, 4)
        if self.min_bolt_count is not None:
            min_n = max(min_n, self.min_bolt_count)
        if min_n % 2 != 0:
            min_n += 1

        max_n = self.rules.max_bolt_count
        if self.max_bolt_count is not None:
            max_n = min(max_n, self.max_bolt_count)
        if max_n % 2 != 0:
            max_n -= 1
        max_n = max(max_n, min_n)

        even_counts = list(range(min_n, max_n + 1, 2))
        if not even_counts:
            even_counts = [min_n]
        return self.rng.choice(even_counts)

    def _sample_bolt_diameter(self) -> float:
        """从螺栓规格表中随机选取一个规格（仅表内规格，用于优化与验算一致）。"""
        return float(self.rng.choice(list(self.rules.bolt_diameters_mm)))
    
    def _determine_d_from_n(self, n: int) -> float:
        """根据螺栓数量 n 确定螺栓直径 d：仅从螺栓规格表内选取，对应有效直径用于验算。"""
        return self._sample_bolt_diameter()
    
    def _sample_h(self) -> int:
        """生成加劲板高度h：10的倍数，且不小于80mm，以整数 (mm) 返回"""
        min_h_steps = int(math.ceil(self.rules.h_min / self.rules.h_step))
        max_h_steps = int(self.rules.h_max / self.rules.h_step)
        h_steps = self.rng.randint(min_h_steps, max_h_steps)
        return int(h_steps * self.rules.h_step)
    
    def _determine_t_from_h(self, h: float) -> int:
        """根据加劲板高度h确定厚度t（整数 mm）：t > h/15，t >= 5。"""
        t_min_from_h = math.floor(h * self.rules.t_h_min_ratio) + 1
        t_min_int = int(max(t_min_from_h, self.rules.t_min))
        t_max = min(h / 5.0, 40.0)
        t_max_int = max(t_min_int, int(math.floor(t_max)))
        return int(self.rng.randint(t_min_int, t_max_int))
    
    def _determine_R1_from_d_t_n(self, d: float, t: float, n: int) -> int:
        """根据螺栓直径d、加劲板厚度t和螺栓数量n确定螺栓排布半径R1（整数 mm）。"""
        bolt_spec = get_bolt_spec(bolt_diameter=d)
        if not bolt_spec:
            raise ValueError(f"未找到螺栓直径 {d}mm 的规格信息")
        d0 = get_standard_hole_diameter(d)
        if d0 is None:
            raise ValueError(f"未找到螺栓直径 {d}mm 的标准孔直径")
        R1_min_from_socket = self.r + 0.5 * bolt_spec.socket_size + self.rules.r_redundancy
        min_center_distance = 3.0 * d0 + t
        R1_min_from_center = n * min_center_distance / (2.0 * math.pi)
        R1_min = max(R1_min_from_socket, R1_min_from_center)
        R1_max = R1_min * 1.5
        R1 = self.rng.uniform(R1_min, R1_max)
        return int(round(R1))
    
    def _determine_R_from_R1_d0(self, R1: float, d0: float) -> int:
        """根据螺栓排布半径R1和标准孔直径d0确定法兰盘外径R（整数 mm）。"""
        if self.bolt_grade and _is_high_strength_bolt(self.bolt_grade):
            min_ratio = self.rules.R_R1_min_ratio_d0_high_strength
        else:
            min_ratio = self.rules.R_R1_min_ratio_d0_normal
        min_gap = min_ratio * d0
        max_gap = self.rules.R_R1_max_ratio_d0 * d0
        gap = self.rng.uniform(min_gap, max_gap)
        return int(round(R1 + gap))

    def sample_one(self) -> DesignVars:
        """
        按照指定顺序生成样本：
        1. n（螺栓个数）- 偶数且不小于4
        2. d（由n决定）- 按照已录入规格进行选取
        3. h（加劲板高度）- 10的倍数，且不小于80mm
        4. t（由h决定）- 大于 h/15，且不小于 5mm，且为整数
        5. R1（由d、t、n决定）- 需满足套筒操作空间和螺栓中心距要求
        6. R（由R1和d0决定）- 根据螺栓等级确定：
           - ABC级普通螺栓：R-R1 >= 1.2d0 且 <= 4d0
           - 高强螺栓：R-R1 >= 1.5d0 且 <= 4d0
        """
        # 步骤1：确定螺栓数量n（偶数且不小于4）
        n = self._sample_bolt_count()
        
        # 步骤2：根据n确定螺栓直径d（按照已录入规格进行选取）
        d = self._determine_d_from_n(n)
        
        # 获取标准孔直径d0（用于后续计算）
        d0 = get_standard_hole_diameter(d)
        if d0 is None:
            raise ValueError(f"未找到螺栓直径 {d}mm 的标准孔直径")
        
        # 步骤3：确定加劲板高度h（10的倍数，且不小于80mm）
        h = self._sample_h()
        
        # 步骤4：根据h确定加劲板厚度t（大于 h/15，且不小于 5mm，且为整数）
        t = self._determine_t_from_h(h)
        
        # 步骤5：根据d、t、n确定螺栓排布半径R1（整数）
        R1 = self._determine_R1_from_d_t_n(d, t, n)
        # 步骤6：根据R1和d0确定法兰盘外径R（整数）
        R = self._determine_R_from_R1_d0(float(R1), d0)
        h = int(h)
        t = int(t)
        return DesignVars(n=n, d=d, R=R, R1=R1, h=h, t=t)

    def sample_initial_population(
        self,
        problem: ProblemDefinition,
        size: int,
        checker,
        max_tries: int = 20000,
    ) -> List[DesignVars]:
        """生成满足“基本构造规则”的初始种群。

        说明：这里优先保证“可行性”，后续你要的“规律初始样本”可以在 sample_one() 中做更强的结构化生成。
        """
        # 如果初始化时未提供 bolt_grade，从 problem 中获取
        if self.bolt_grade is None:
            self.bolt_grade = problem.materials.bolt_grade
        pop: List[DesignVars] = []
        tries = 0
        while len(pop) < size and tries < max_tries:
            tries += 1
            x = self.sample_one()
            if not checker.check(problem, x):
                pop.append(x)
        return pop
