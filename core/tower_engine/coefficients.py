"""
杆塔规 DL/T5486-2020 表 7.3.1 弯矩系数 β 和加劲板反力比 α
按 Ly/Lx 查表，线性插值。
"""

from typing import Optional
import bisect

# 表 7.3.1：(Ly/Lx, β, α)
_TOWER_TABLE_7_3_1 = [
    (0.35, 0.0785, 0.67),
    (0.40, 0.0834, 0.71),
    (0.45, 0.0874, 0.73),
    (0.50, 0.0895, 0.74),
    (0.55, 0.09, 0.76),
    (0.60, 0.0901, 0.79),
    (0.65, 0.09, 0.80),
    (0.70, 0.0897, 0.80),
    (0.75, 0.0892, 0.81),
    (0.80, 0.0884, 0.82),
    (0.85, 0.0872, 0.83),
    (0.90, 0.086, 0.83),
    (0.95, 0.0848, 0.84),
    (1.00, 0.0843, 0.85),
    (1.10, 0.084, 0.86),
    (1.20, 0.0838, 0.87),
    (1.30, 0.0836, 0.88),
    (1.40, 0.0835, 0.89),
    (1.50, 0.0834, 0.90),
    (1.75, 0.0833, 0.91),
    (2.00, 0.0833, 0.92),
    (999.0, 0.0833, 1.0),  # ≥2.0
]
_ly_lx = [r[0] for r in _TOWER_TABLE_7_3_1]


def get_beta(ly_over_lx: float) -> Optional[float]:
    """表 7.3.1：按 Ly/Lx 查弯矩系数 β。Ly/Lx < 0.35 时按表中 0.35 对应值取值（调用方应提示比值小于 0.35）。"""
    if ly_over_lx < 0.35:
        return _TOWER_TABLE_7_3_1[0][1]  # 按 0.35 对应值 0.0785
    idx = bisect.bisect_left(_ly_lx, ly_over_lx)
    if idx >= len(_TOWER_TABLE_7_3_1):
        return _TOWER_TABLE_7_3_1[-1][1]
    if idx == 0 or _ly_lx[idx] == ly_over_lx:
        return _TOWER_TABLE_7_3_1[idx][1]
    low, high = _ly_lx[idx - 1], _ly_lx[idx]
    t = (ly_over_lx - low) / (high - low)
    return _TOWER_TABLE_7_3_1[idx - 1][1] + t * (_TOWER_TABLE_7_3_1[idx][1] - _TOWER_TABLE_7_3_1[idx - 1][1])


def get_alpha_tower(ly_over_lx: float) -> Optional[float]:
    """表 7.3.1：按 Ly/Lx 查加劲板反力比 α。Ly/Lx < 0.35 时按表中 0.35 对应值取值（调用方应提示比值小于 0.35）。"""
    if ly_over_lx < 0.35:
        return _TOWER_TABLE_7_3_1[0][2]  # 按 0.35 对应值 0.67
    idx = bisect.bisect_left(_ly_lx, ly_over_lx)
    if idx >= len(_TOWER_TABLE_7_3_1):
        return _TOWER_TABLE_7_3_1[-1][2]
    if idx == 0 or _ly_lx[idx] == ly_over_lx:
        return _TOWER_TABLE_7_3_1[idx][2]
    low, high = _ly_lx[idx - 1], _ly_lx[idx]
    t = (ly_over_lx - low) / (high - low)
    return _TOWER_TABLE_7_3_1[idx - 1][2] + t * (_TOWER_TABLE_7_3_1[idx][2] - _TOWER_TABLE_7_3_1[idx - 1][2])
