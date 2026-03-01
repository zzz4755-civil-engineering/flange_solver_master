"""
螺栓种类与等级 - 用户输入与内部材料库标识的映射

种类划分（仅标注等级，无“默认XX级”单独选项；AB级合并为通用，强度相同）：
- 高强螺栓：8.8级、10.9级、12.9级（对应材料库 高强-8.8级 / 高强-10.9级 / 12.9级）
- 粗制C级螺栓：4.8级、6.8级、8.8级、10.9级（对应材料库 4.8级 / 6.8级 / 8.8级 / 10.9级）
- 精制A、B级螺栓：5.6级、8.8级（A/B级通用，强度相同，合并为两档）
- 地脚螺栓：4.6级、5.6级、8.8级（续表4.4.2，抗拉设计强度 160/200/310 MPa）
"""

from typing import Dict, List, Tuple

# 种类名称 -> 该种类下的 (显示名称=仅等级, 内部 bolt_grade 值)
BOLT_CATEGORY_OPTIONS: Dict[str, List[Tuple[str, str]]] = {
    "高强螺栓": [
        ("8.8级", "高强-8.8级"),
        ("10.9级", "高强-10.9级"),
        ("12.9级", "12.9级"),
    ],
    "粗制C级螺栓": [
        ("4.8级", "4.8级"),
        ("6.8级", "6.8级"),
        ("8.8级", "8.8级"),
        ("10.9级", "10.9级"),
    ],
    "精制A、B级螺栓": [
        ("5.6级", "5.6级"),
        ("8.8级", "A-8.8级"),
    ],
    "地脚螺栓": [
        ("4.6级", "地脚-4.6级"),
        ("5.6级", "地脚-5.6级"),
        ("8.8级", "地脚-8.8级"),
    ],
}


def get_bolt_grade_internal(category: str, grade_display: str) -> str:
    """
    根据用户选择的种类与等级，返回材料库使用的 bolt_grade 字符串。

    Args:
        category: 种类名称，如 "高强螺栓"、"粗制C级螺栓"、"精制A、B级螺栓"
        grade_display: 该种类下的等级显示名，如 "8.8级"、"C级"、"5.6级"

    Returns:
        内部 bolt_grade，如 "高强-8.8级"、"C级"、"A级"
    """
    options = BOLT_CATEGORY_OPTIONS.get(category)
    if not options:
        return grade_display  # 兼容：未匹配种类时原样返回
    for display, internal in options:
        if display == grade_display:
            return internal
    return grade_display


def get_grade_options_for_category(category: str) -> List[Tuple[str, str]]:
    """返回某种类下的 (显示名, 内部值) 列表。"""
    return list(BOLT_CATEGORY_OPTIONS.get(category, []))


def get_default_bolt_category() -> str:
    return "高强螺栓"


def get_default_bolt_grade_display(category: str) -> str:
    """返回某种类的默认等级显示名（列表第一项）。"""
    opts = BOLT_CATEGORY_OPTIONS.get(category)
    if opts:
        return opts[0][0]
    return ""


def is_high_strength_bolt_grade(internal_bolt_grade: str) -> bool:
    """
    判断内部 bolt_grade 是否为高强螺栓（用于 R 约束等）。
    仅当明确为「高强螺栓」种类时返回 True（高强-8.8级、高强-10.9级、12.9级），
    C级下的 8.8级/10.9级 不算高强。
    """
    s = (internal_bolt_grade or "").strip()
    if s.startswith("高强-") or s.upper().startswith("HS-"):
        return True
    if "12.9" in s.replace("级", ""):
        return True
    return False
