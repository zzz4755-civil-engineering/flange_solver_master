"""
有加劲肋法兰弯矩计算系数表 - 表5.9.2

均布荷载下有加劲肋法兰(一边简支,两边固结板)弯矩计算系数 m_b 和加劲板反力比 α

数据来源：规范表格
"""

from typing import Tuple, Optional
from dataclasses import dataclass
import bisect


@dataclass
class FlangeBendingCoefficients:
    """法兰板弯矩计算系数"""
    m_b: float  # 弯矩计算系数
    alpha: float  # 加劲板反力比


# 表5.9.2：均布荷载下有加劲肋法兰(一边简支,两边固结板)弯矩计算系数 m_b 和加劲板反力比 α
# 格式：(a/b, m_b, alpha)
FLANGE_BENDING_COEFFICIENTS_TABLE = [
    # a/b 从 0.35 到 0.85 (步长 0.05)
    (0.35, 0.0785, 0.67),
    (0.40, 0.0810, 0.70),
    (0.45, 0.0835, 0.72),
    (0.50, 0.0855, 0.75),
    (0.55, 0.0900, 0.77),
    (0.60, 0.0901, 0.79),
    (0.65, 0.0885, 0.80),
    (0.70, 0.0875, 0.81),
    (0.75, 0.0865, 0.82),
    (0.80, 0.0860, 0.82),
    (0.85, 0.0872, 0.83),
    
    # a/b 从 0.90 到 2.00
    (0.90, 0.0860, 0.83),
    (0.95, 0.0855, 0.84),
    (1.00, 0.0850, 0.85),
    (1.10, 0.0845, 0.87),
    (1.20, 0.0840, 0.89),
    (1.30, 0.0838, 0.91),
    (1.40, 0.0836, 0.93),
    (1.50, 0.0835, 0.94),
    (1.75, 0.0834, 0.97),
    (2.00, 0.0833, 1.00),
    
    # a/b > 2.00 使用 a/b = 2.00 的值
    (float('inf'), 0.0833, 1.00),  # 用于表示 > 2.00 的情况
]


def get_flange_bending_coefficients(a_over_b: float) -> Optional[FlangeBendingCoefficients]:
    """
    根据 a/b 比值获取弯矩计算系数 m_b 和加劲板反力比 α。
    a/b < 0.35 时按表中 0.35 对应值取值（调用方应提示比值小于 0.35）。
    """
    if a_over_b < 0.35:
        row = FLANGE_BENDING_COEFFICIENTS_TABLE[0]  # (0.35, 0.0785, 0.67)
        return FlangeBendingCoefficients(m_b=row[1], alpha=row[2])
    
    # 如果 a/b >= 2.00，直接返回 a/b = 2.00 的值
    if a_over_b >= 2.00:
        # 查找最后一个值（对应 > 2.00）
        for ab, mb, alpha in reversed(FLANGE_BENDING_COEFFICIENTS_TABLE):
            if ab != float('inf'):
                return FlangeBendingCoefficients(m_b=mb, alpha=alpha)
        # 如果找不到，返回最后一个非无穷大值
        return FlangeBendingCoefficients(m_b=0.0833, alpha=1.00)
    
    # 提取所有 a/b 值用于二分查找
    ab_values = [row[0] for row in FLANGE_BENDING_COEFFICIENTS_TABLE if row[0] != float('inf')]
    
    # 使用二分查找找到插入位置
    idx = bisect.bisect_left(ab_values, a_over_b)
    
    # 如果精确匹配
    if idx < len(ab_values) and ab_values[idx] == a_over_b:
        row = FLANGE_BENDING_COEFFICIENTS_TABLE[idx]
        return FlangeBendingCoefficients(m_b=row[1], alpha=row[2])
    
    # 需要插值
    if idx == 0:
        # 小于最小值，返回第一个值
        row = FLANGE_BENDING_COEFFICIENTS_TABLE[0]
        return FlangeBendingCoefficients(m_b=row[1], alpha=row[2])
    elif idx >= len(ab_values):
        # 大于最大值，返回最后一个值
        row = FLANGE_BENDING_COEFFICIENTS_TABLE[-2]  # -2 因为最后一个是 inf
        return FlangeBendingCoefficients(m_b=row[1], alpha=row[2])
    else:
        # 在两个值之间，进行线性插值
        ab_low = ab_values[idx - 1]
        ab_high = ab_values[idx]
        
        row_low = FLANGE_BENDING_COEFFICIENTS_TABLE[idx - 1]
        row_high = FLANGE_BENDING_COEFFICIENTS_TABLE[idx]
        
        # 线性插值
        t = (a_over_b - ab_low) / (ab_high - ab_low)
        m_b = row_low[1] + t * (row_high[1] - row_low[1])
        alpha = row_low[2] + t * (row_high[2] - row_low[2])
        
        return FlangeBendingCoefficients(m_b=m_b, alpha=alpha)


def get_m_b(a_over_b: float) -> Optional[float]:
    """获取弯矩计算系数 m_b。a/b < 0.35 时按表 0.35 对应值取值。"""
    coeffs = get_flange_bending_coefficients(a_over_b)
    return coeffs.m_b if coeffs else None


def get_alpha(a_over_b: float) -> Optional[float]:
    """获取加劲板反力比 α。a/b < 0.35 时按表 0.35 对应值取值。"""
    coeffs = get_flange_bending_coefficients(a_over_b)
    return coeffs.alpha if coeffs else None
