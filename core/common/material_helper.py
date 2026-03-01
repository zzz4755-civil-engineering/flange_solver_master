"""材料库辅助：为规范引擎与优化提供材料设计强度查询。"""

from typing import Optional
from .problem import MaterialSpec
from utils.material_library import (
    get_steel_design_strength,
    get_bolt_design_strength,
    get_weld_f_w,
    SteelDesignStrength,
    BoltDesignStrength,
)


class MaterialHelper:
    def __init__(self, material_spec: MaterialSpec, steel_thickness: Optional[float] = None):
        self.material_spec = material_spec
        self._steel_thickness = steel_thickness or material_spec.get_steel_thickness()
        self._steel_strength: Optional[SteelDesignStrength] = None
        self._bolt_strength: Optional[BoltDesignStrength] = None

    @property
    def steel_strength(self) -> SteelDesignStrength:
        if self._steel_strength is None:
            self._steel_strength = get_steel_design_strength(
                self.material_spec.steel_grade, self._steel_thickness
            )
        return self._steel_strength

    @property
    def bolt_strength(self) -> BoltDesignStrength:
        if self._bolt_strength is None:
            self._bolt_strength = get_bolt_design_strength(
                self.material_spec.bolt_grade, self.material_spec.steel_grade
            )
        return self._bolt_strength

    def update_steel_thickness(self, thickness: float):
        if abs(self._steel_thickness - thickness) > 1e-6:
            self._steel_thickness = thickness
            self._steel_strength = None

    def get_steel_f(self) -> float:
        return self.steel_strength.f

    def get_steel_f_for_thickness(self, thickness: float) -> float:
        strength = get_steel_design_strength(self.material_spec.steel_grade, thickness)
        return strength.f

    def get_steel_fv(self) -> float:
        return self.steel_strength.fv

    def get_steel_fce(self) -> float:
        return self.steel_strength.fce

    def get_bolt_ftb(self) -> float:
        return self.bolt_strength.ftb

    def get_bolt_fvb(self) -> float:
        return self.bolt_strength.fvb

    def get_bolt_fcb(self) -> float:
        return self.bolt_strength.fcb

    def get_steel_E(self) -> float:
        return self.steel_strength.E

    def get_steel_G(self) -> float:
        return self.steel_strength.G

    def get_steel_density(self) -> float:
        return self.steel_strength.density

    def get_weld_f_w(self) -> Optional[float]:
        return get_weld_f_w(self.material_spec.steel_grade)
