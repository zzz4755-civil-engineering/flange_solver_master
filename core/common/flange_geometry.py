"""法兰板抗弯验算几何量（规范 5.9.2）：a, b1, b2, b, a_over_b。"""

from __future__ import annotations

import math
from typing import Tuple


def flange_geometry_a_b(R: float, R1: float, n: int) -> Tuple[float, float, float, float, float]:
    """b = (b1 + b2) / 2，a = R - R1。"""
    if n <= 0:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    a = R - R1
    b1 = 2.0 * math.pi * R1 / n
    b2 = 2.0 * math.pi * R / n
    b = (b1 + b2) / 2.0
    a_over_b = a / b if b > 0 else 0.0
    return a, b1, b2, b, a_over_b
