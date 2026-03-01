"""
验算调度门面：根据 design_code 选择高耸规或杆塔规引擎，不混用。
"""

from __future__ import annotations

from typing import Optional, Tuple, Any

from core.common import ProblemDefinition, DesignVars, MaterialHelper
from core.tall_engine import run_tall_verification
from core.tall_engine.bolt import check_bolt_strength as tall_check_bolt
from core.tall_engine.flange import check_flange_bending as tall_check_flange
from core.tall_engine.stiffener import check_stiffener_weld as tall_check_stiffener
from core.tower_engine import is_tower_code, run_tower_verification
from core.tower_engine.bolt import check_bolt_strength_tower
from core.tower_engine.flange import check_flange_bending_tower, check_flange_bending_tower_with_bolt_details
from core.tower_engine.stiffener import check_stiffener_weld_tower


def run_verification(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
) -> Tuple[bool, dict[str, Any]]:
    """按 problem.design_code 选择高耸规或杆塔规，执行完整验算。"""
    if is_tower_code(getattr(problem, "design_code", None)):
        return run_tower_verification(problem, x, material_helper)
    return run_tall_verification(problem, x, material_helper)


def run_bolt(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
) -> Tuple[bool, dict]:
    """按 design_code 选择引擎，仅验算螺栓。"""
    if is_tower_code(getattr(problem, "design_code", None)):
        return check_bolt_strength_tower(problem, x, material_helper)
    return tall_check_bolt(problem, x, material_helper)


def run_flange(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
    bolt_details: Optional[dict] = None,
) -> Tuple[bool, dict]:
    """按 design_code 选择引擎，验算法兰板。"""
    if is_tower_code(getattr(problem, "design_code", None)):
        if bolt_details is not None:
            return check_flange_bending_tower_with_bolt_details(problem, x, material_helper, bolt_details)
        return check_flange_bending_tower(problem, x, material_helper)
    return tall_check_flange(problem, x, material_helper, bolt_details)


def run_stiffener(
    problem: ProblemDefinition,
    x: DesignVars,
    material_helper: MaterialHelper,
    bolt_details: Optional[dict] = None,
) -> Tuple[bool, dict]:
    """按 design_code 选择引擎，验算加劲板焊缝。"""
    if is_tower_code(getattr(problem, "design_code", None)):
        return check_stiffener_weld_tower(problem, x, material_helper)
    return tall_check_stiffener(problem, x, material_helper, bolt_details)
