"""
杆塔规 DL/T5486-2020 专用参数

表 4.4.1-2 钢材抗力分项系数选用表：λR 为根据板材厚度和钢号修正钢材抗力的系数，后续杆塔规验算中使用。
"""

from typing import Optional

# 表 4.4.1-2 钢材抗力分项系数 λR
# 结构: (钢材牌号, 厚度分组) -> λR
# 厚度分组: "t40" 表示 t≤40mm, "t100" 表示 40 < t ≤ 100mm
_TOWER_STEEL_LAMBDA_R: dict[tuple[str, str], float] = {
    ("Q235", "t40"): 1.090,
    ("Q235", "t100"): 1.090,
    ("Q355", "t40"): 1.150,
    ("Q355", "t100"): 1.150,
    ("Q420", "t40"): 1.125,
    ("Q420", "t100"): 1.125,
    ("Q460", "t100"): 1.180,
}


def get_steel_resistance_partial_factor(steel_grade: str, thickness_mm: float) -> Optional[float]:
    """
    杆塔规 表4.4.1-2：根据钢材牌号和板材厚度 (mm) 返回钢材抗力分项系数 λR。

    - Q235: t ≤ 40 mm → 1.090
    - Q355: t ≤ 40 mm → 1.150
    - Q420: t ≤ 40 mm → 1.125
    - Q460: 40 < t ≤ 100 mm → 1.180
    表中未给出的 (牌号, 厚度) 组合返回 None，由调用方决定是否采用默认或跳过杆塔规修正。

    Args:
        steel_grade: 钢材牌号，如 'Q235', 'Q355', 'Q420', 'Q460'
        thickness_mm: 板材厚度 (mm)

    Returns:
        λR 或 None（表中无对应取值时）
    """
    grade = (steel_grade or "").strip().upper()
    # 兼容旧输入：Q345 按 Q355 处理
    if grade == "Q345":
        grade = "Q355"
    if not grade or thickness_mm <= 0:
        return None
    t = float(thickness_mm)
    if t <= 40:
        key = (grade, "t40")
    elif t <= 100:
        key = (grade, "t100")
    else:
        return None
    return _TOWER_STEEL_LAMBDA_R.get(key)
