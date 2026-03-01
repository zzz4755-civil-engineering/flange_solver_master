"""高耸规 GB50135-2019 验算引擎。"""

from __future__ import annotations

from typing import Tuple, Any

from core.common import ProblemDefinition, DesignVars, MaterialHelper
from .bolt import check_bolt_strength
from .flange import check_flange_bending
from .stiffener import check_stiffener_weld


def run_tall_verification(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
) -> Tuple[bool, dict[str, Any]]:
    """高耸规完整验算：螺栓 → 法兰板（复用螺栓结果）→ 加劲板（复用螺栓结果）。"""
    ok_bolt, det_bolt = check_bolt_strength(problem, x, material_helper)
    if not ok_bolt and det_bolt.get("error"):
        return False, {"bolt": det_bolt, "flange": {}, "stiffener": {"skipped": True}}
    ok_flange, det_flange = check_flange_bending(problem, x, material_helper, det_bolt)
    if not ok_flange and det_flange.get("error") and not det_flange.get("skipped"):
        return False, {"bolt": det_bolt, "flange": det_flange, "stiffener": {"skipped": True}}
    ok_stiff, det_stiff = check_stiffener_weld(problem, x, material_helper, det_bolt)
    all_ok = ok_bolt and ok_flange and ok_stiff
    return all_ok, {"bolt": det_bolt, "flange": det_flange, "stiffener": det_stiff}
