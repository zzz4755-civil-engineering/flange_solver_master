"""强度计算模块"""

import numpy as np
from typing import Dict, Tuple
from models.flange import FlangeModel, BoltModel, GasketModel
from utils.constants import (
    STEEL_E_MODULUS, STEEL_POISSON_RATIO,
    SAFETY_FACTOR_BOLT, SAFETY_FACTOR_FLANGE,
    ALLOWABLE_STRESS_BOLT, ALLOWABLE_STRESS_STEEL
)


class StrengthCalculator:
    """强度计算器"""
    
    def __init__(self, flange: FlangeModel):
        """
        初始化强度计算器
        
        Args:
            flange: 法兰盘模型
        """
        self.flange = flange
        self._validate_inputs()
    
    def _validate_inputs(self):
        """验证输入参数"""
        is_valid, errors = self.flange.validate()
        if not is_valid:
            raise ValueError(f"法兰模型参数无效: {', '.join(errors)}")
    
    def calculate_bolt_load(self) -> Dict[str, float]:
        """
        计算螺栓载荷
        
        Returns:
            包含螺栓载荷信息的字典
        """
        gasket = self.flange.gasket
        bolt = self.flange.bolt
        P = self.flange.design_pressure
        
        # 1. 计算垫片有效面积
        G = gasket.effective_diameter  # 有效密封直径
        A_gasket = np.pi * G**2 / 4.0
        
        # 2. 计算操作工况下的螺栓载荷
        # 内压产生的轴向力
        W_m1 = np.pi * G**2 * P / 4.0
        
        # 垫片密封所需的最小压紧力
        H_p = 2 * np.pi * G * gasket.effective_width * gasket.m_factor * P
        
        # 操作工况螺栓载荷
        W_m1_total = W_m1 + H_p
        
        # 3. 计算预紧工况下的螺栓载荷
        # 垫片初始压紧力
        W_m2 = np.pi * G * gasket.effective_width * gasket.y_factor
        
        # 4. 计算螺栓应力
        # 螺栓有效截面积（简化计算）
        d_bolt = bolt.diameter
        A_bolt_single = np.pi * (d_bolt - 0.9382 * 2.309)**2 / 4.0  # 简化计算
        A_bolt_total = A_bolt_single * bolt.number
        
        # 操作工况螺栓应力
        sigma_bolt_operating = W_m1_total / A_bolt_total
        
        # 预紧工况螺栓应力
        sigma_bolt_preload = W_m2 / A_bolt_total
        
        return {
            'operating_load': W_m1_total,  # N
            'preload_load': W_m2,  # N
            'bolt_stress_operating': sigma_bolt_operating,  # MPa
            'bolt_stress_preload': sigma_bolt_preload,  # MPa
            'bolt_area_total': A_bolt_total,  # mm²
            'gasket_effective_diameter': G,  # mm
        }
    
    def calculate_flange_stress(self) -> Dict[str, float]:
        """
        计算法兰盘应力
        
        Returns:
            包含法兰应力信息的字典
        """
        bolt_loads = self.calculate_bolt_load()
        W = bolt_loads['operating_load']  # 操作工况螺栓载荷
        P = self.flange.design_pressure
        D_i = self.flange.inner_diameter
        D_o = self.flange.outer_diameter
        t = self.flange.effective_thickness
        D_b = self.flange.bolt.pitch_circle_diameter
        G = self.flange.gasket.effective_diameter
        
        # 计算几何参数
        h_g = (D_b - G) / 2.0  # 螺栓中心到垫片中心的距离
        h_D = (D_b - (D_i + D_o) / 2.0) / 2.0  # 螺栓中心到法兰中心的距离
        
        # 计算载荷
        H_D = np.pi * D_i**2 * P / 4.0  # 内压产生的轴向力
        H_T = np.pi * (G**2 - D_i**2) * P / 4.0  # 垫片区域压力产生的力
        
        # 计算弯矩（简化计算）
        M_0 = H_D * h_D + H_T * h_g + (W - H_D - H_T) * h_g
        
        # 计算应力（基于ASME VIII Div.1方法简化）
        # 径向应力
        sigma_r = M_0 / (np.pi * D_b * t**2)
        
        # 环向应力（简化）
        sigma_t = P * D_i / (2 * t)
        
        # 当量应力（Von Mises）
        sigma_eq = np.sqrt(sigma_r**2 + sigma_t**2 - sigma_r * sigma_t)
        
        return {
            'radial_stress': sigma_r,  # MPa
            'hoop_stress': sigma_t,  # MPa
            'equivalent_stress': sigma_eq,  # MPa
            'bending_moment': M_0,  # N·mm
        }
    
    def check_bolt_strength(self) -> Tuple[bool, Dict[str, float]]:
        """
        校核螺栓强度
        
        Returns:
            (是否满足要求, 详细结果字典)
        """
        bolt_loads = self.calculate_bolt_load()
        bolt = self.flange.bolt
        
        # 许用应力
        sigma_allowable = min(bolt.yield_strength / SAFETY_FACTOR_BOLT, 
                             ALLOWABLE_STRESS_BOLT)
        
        # 操作工况校核
        sigma_operating = bolt_loads['bolt_stress_operating']
        is_ok_operating = sigma_operating <= sigma_allowable
        
        # 预紧工况校核
        sigma_preload = bolt_loads['bolt_stress_preload']
        is_ok_preload = sigma_preload <= sigma_allowable
        
        is_ok = is_ok_operating and is_ok_preload
        
        return is_ok, {
            'operating_stress': sigma_operating,
            'preload_stress': sigma_preload,
            'allowable_stress': sigma_allowable,
            'operating_check': is_ok_operating,
            'preload_check': is_ok_preload,
            'safety_factor_operating': sigma_allowable / sigma_operating if sigma_operating > 0 else float('inf'),
            'safety_factor_preload': sigma_allowable / sigma_preload if sigma_preload > 0 else float('inf'),
        }
    
    def check_flange_strength(self) -> Tuple[bool, Dict[str, float]]:
        """
        校核法兰盘强度
        
        Returns:
            (是否满足要求, 详细结果字典)
        """
        flange_stresses = self.calculate_flange_stress()
        sigma_allowable = self.flange.allowable_stress
        
        # 校核当量应力
        sigma_eq = flange_stresses['equivalent_stress']
        is_ok = sigma_eq <= sigma_allowable
        
        return is_ok, {
            'equivalent_stress': sigma_eq,
            'radial_stress': flange_stresses['radial_stress'],
            'hoop_stress': flange_stresses['hoop_stress'],
            'allowable_stress': sigma_allowable,
            'safety_factor': sigma_allowable / sigma_eq if sigma_eq > 0 else float('inf'),
        }
    
    def calculate_all(self) -> Dict:
        """
        执行所有强度计算
        
        Returns:
            包含所有计算结果的字典
        """
        bolt_loads = self.calculate_bolt_load()
        flange_stresses = self.calculate_flange_stress()
        bolt_check = self.check_bolt_strength()
        flange_check = self.check_flange_strength()
        
        return {
            'bolt_loads': bolt_loads,
            'flange_stresses': flange_stresses,
            'bolt_check': {
                'is_ok': bolt_check[0],
                'details': bolt_check[1]
            },
            'flange_check': {
                'is_ok': flange_check[0],
                'details': flange_check[1]
            }
        }
