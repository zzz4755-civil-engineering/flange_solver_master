"""法兰盘数据模型"""

from dataclasses import dataclass
from typing import Optional
import numpy as np


@dataclass
class BoltModel:
    """螺栓模型"""
    diameter: float  # 螺栓直径 (mm)
    number: int  # 螺栓数量
    material: str = "8.8级"  # 螺栓材料
    yield_strength: float = 640.0  # 屈服强度 (MPa)
    tensile_strength: float = 800.0  # 抗拉强度 (MPa)
    pitch_circle_diameter: float = 0.0  # 螺栓孔中心圆直径 (mm)
    
    def __post_init__(self):
        """验证参数"""
        if self.diameter <= 0:
            raise ValueError("螺栓直径必须大于0")
        if self.number <= 0:
            raise ValueError("螺栓数量必须大于0")
        if self.pitch_circle_diameter <= 0:
            raise ValueError("螺栓孔中心圆直径必须大于0")


@dataclass
class GasketModel:
    """垫片模型"""
    inner_diameter: float  # 垫片内径 (mm)
    outer_diameter: float  # 垫片外径 (mm)
    material: str = "石棉橡胶板"  # 垫片材料
    m_factor: float = 2.0  # 垫片系数
    y_factor: float = 10.0  # 垫片比压力 (MPa)
    width: Optional[float] = None  # 垫片宽度 (mm)
    
    def __post_init__(self):
        """验证参数并计算垫片宽度"""
        if self.inner_diameter >= self.outer_diameter:
            raise ValueError("垫片外径必须大于内径")
        if self.width is None:
            self.width = (self.outer_diameter - self.inner_diameter) / 2.0
        
        # 计算有效密封宽度
        self.effective_width = self._calculate_effective_width()
        # 计算有效密封直径
        self.effective_diameter = self._calculate_effective_diameter()
    
    def _calculate_effective_width(self) -> float:
        """计算有效密封宽度"""
        b0 = self.width
        if b0 <= 6.35:  # 6.35mm
            return b0
        else:
            return np.sqrt(b0) * 2.54  # 转换为mm
    
    def _calculate_effective_diameter(self) -> float:
        """计算有效密封直径"""
        return self.outer_diameter - self.effective_width


@dataclass
class FlangeModel:
    """刚性法兰盘模型"""
    # 基本几何参数（无默认值）
    inner_diameter: float  # 法兰内径 (mm)
    outer_diameter: float  # 法兰外径 (mm)
    thickness: float  # 法兰厚度 (mm)
    design_pressure: float  # 设计压力 (MPa)
    
    # 基本几何参数（有默认值）
    hub_height: float = 0.0  # 法兰颈高度 (mm)
    hub_thickness: float = 0.0  # 法兰颈厚度 (mm)
    
    # 设计参数（有默认值）
    design_temperature: float = 20.0  # 设计温度 (°C)
    material: str = "Q235"  # 法兰材料
    yield_strength: float = 235.0  # 屈服强度 (MPa)
    tensile_strength: float = 375.0  # 抗拉强度 (MPa)
    allowable_stress: float = 170.0  # 许用应力 (MPa)
    
    # 螺栓和垫片（有默认值）
    bolt: Optional[BoltModel] = None
    gasket: Optional[GasketModel] = None
    
    # 其他参数（有默认值）
    corrosion_allowance: float = 1.0  # 腐蚀裕量 (mm)
    
    def __post_init__(self):
        """验证参数"""
        if self.inner_diameter >= self.outer_diameter:
            raise ValueError("法兰外径必须大于内径")
        if self.thickness <= 0:
            raise ValueError("法兰厚度必须大于0")
        if self.design_pressure <= 0:
            raise ValueError("设计压力必须大于0")
        
        # 计算有效厚度（考虑腐蚀裕量）
        self.effective_thickness = self.thickness - self.corrosion_allowance
    
    def get_mean_diameter(self) -> float:
        """计算平均直径"""
        return (self.inner_diameter + self.outer_diameter) / 2.0
    
    def get_effective_area(self) -> float:
        """计算有效面积"""
        return np.pi * (self.outer_diameter**2 - self.inner_diameter**2) / 4.0
    
    def validate(self) -> tuple[bool, list[str]]:
        """验证模型参数的有效性"""
        errors = []
        
        if self.inner_diameter >= self.outer_diameter:
            errors.append("法兰外径必须大于内径")
        
        if self.thickness <= 0:
            errors.append("法兰厚度必须大于0")
        
        if self.design_pressure <= 0:
            errors.append("设计压力必须大于0")
        
        if self.bolt is None:
            errors.append("未定义螺栓参数")
        
        if self.gasket is None:
            errors.append("未定义垫片参数")
        
        return len(errors) == 0, errors
