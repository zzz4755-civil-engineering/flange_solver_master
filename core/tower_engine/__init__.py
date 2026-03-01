"""
杆塔规 DL/T5486-2020 独立验算引擎
与高耸规完全分离，不混用。按 design_code 选择时调用本引擎或高耸规模块。
"""

from __future__ import annotations

from typing import Optional, Tuple, Any

from core.common import ProblemDefinition, DesignVars, MaterialHelper
from .bolt import check_bolt_strength_tower
from .flange import check_flange_bending_tower, check_flange_bending_tower_with_bolt_details
from .stiffener import check_stiffener_weld_tower


def is_tower_code(design_code: Optional[str]) -> bool:
    """是否为杆塔规（架空输电线路杆塔结构设计技术规程）。"""
    if not design_code:
        return False
    s = (design_code or "").strip()
    return "架空" in s or "杆塔" in s or "DL/T5486" in s


def run_tower_verification(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
) -> Tuple[bool, dict[str, Any]]:
    """
    杆塔规完整验算：螺栓 → 法兰板 → 加劲板（板材强度 7.3.1-6～8 + 焊缝验算）。
    返回 (全部通过, details_dict)，details_dict 含 "bolt", "flange", "stiffener"。
    """
    ok_bolt, det_bolt = check_bolt_strength_tower(problem, x, material_helper)
    if not ok_bolt and det_bolt.get("error"):
        return False, {"bolt": det_bolt, "flange": {}, "stiffener": {"skipped": True}}

    ok_flange, det_flange = check_flange_bending_tower_with_bolt_details(
        problem, x, material_helper, det_bolt
    )
    if not ok_flange and det_flange.get("error") and not det_flange.get("skipped"):
        return False, {"bolt": det_bolt, "flange": det_flange, "stiffener": {"skipped": True}}

    ok_stiff, det_stiff = check_stiffener_weld_tower(problem, x, material_helper, det_bolt)

    details = {
        "bolt": det_bolt,
        "flange": det_flange,
        "stiffener": det_stiff,
    }
    all_ok = ok_bolt and ok_flange and ok_stiff
    return all_ok, details
