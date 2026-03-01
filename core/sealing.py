"""密封性能计算模块"""

import numpy as np
from typing import Dict, Tuple
from models.flange import FlangeModel
from utils.constants import GASKET_M, GASKET_Y


class SealingCalculator:
    """密封性能计算器"""
    
    def __init__(self, flange: FlangeModel):
        """
        初始化密封性能计算器
        
        Args:
            flange: 法兰盘模型
        """
        self.flange = flange
        if flange.gasket is None:
            raise ValueError("未定义垫片参数")
    
    def calculate_sealing_pressure(self) -> Dict[str, float]:
        """
        计算密封压力
        
        Returns:
            包含密封压力信息的字典
        """
        gasket = self.flange.gasket
        P = self.flange.design_pressure
        G = gasket.effective_diameter
        b = gasket.effective_width
        
        # 1. 计算操作工况下的密封压力
        # 内压产生的轴向力
        H_p = np.pi * G**2 * P / 4.0
        
        # 垫片密封所需的最小压紧力
        W_m1 = H_p + 2 * np.pi * G * b * gasket.m_factor * P
        
        # 操作工况下的垫片压力
        A_gasket = np.pi * G * b  # 垫片有效面积
        p_seal_operating = W_m1 / A_gasket  # MPa
        
        # 2. 计算预紧工况下的密封压力
        W_m2 = np.pi * G * b * gasket.y_factor
        p_seal_preload = W_m2 / A_gasket  # MPa
        
        return {
            'operating_pressure': p_seal_operating,  # MPa
            'preload_pressure': p_seal_preload,  # MPa
            'required_sealing_pressure': gasket.y_factor,  # MPa
            'gasket_effective_area': A_gasket,  # mm²
        }
    
    def check_sealing_capacity(self) -> Tuple[bool, Dict[str, float]]:
        """
        校核密封能力
        
        Returns:
            (是否满足要求, 详细结果字典)
        """
        sealing_pressure = self.calculate_sealing_pressure()
        gasket = self.flange.gasket
        
        # 操作工况校核
        p_operating = sealing_pressure['operating_pressure']
        p_required = gasket.m_factor * self.flange.design_pressure
        is_ok_operating = p_operating >= p_required
        
        # 预紧工况校核
        p_preload = sealing_pressure['preload_pressure']
        p_required_preload = gasket.y_factor
        is_ok_preload = p_preload >= p_required_preload
        
        is_ok = is_ok_operating and is_ok_preload
        
        return is_ok, {
            'operating_pressure': p_operating,
            'preload_pressure': p_preload,
            'required_operating': p_required,
            'required_preload': p_required_preload,
            'operating_check': is_ok_operating,
            'preload_check': is_ok_preload,
            'safety_margin_operating': (p_operating - p_required) / p_required * 100 if p_required > 0 else 0,
            'safety_margin_preload': (p_preload - p_required_preload) / p_required_preload * 100 if p_required_preload > 0 else 0,
        }
    
    def calculate_leakage_rate(self) -> Dict[str, float]:
        """
        估算泄漏率（简化模型）
        
        Returns:
            包含泄漏率信息的字典
        """
        sealing_check = self.check_sealing_capacity()
        gasket = self.flange.gasket
        P = self.flange.design_pressure
        
        # 简化泄漏率计算（基于经验公式）
        G = gasket.effective_diameter
        b = gasket.effective_width
        
        # 密封压力比
        sealing_pressure = self.calculate_sealing_pressure()
        pressure_ratio = sealing_pressure['operating_pressure'] / (gasket.m_factor * P)
        
        # 估算泄漏率（简化，实际应使用更复杂的模型）
        if pressure_ratio >= 1.0:
            # 密封良好
            leakage_rate = 0.0  # 假设无泄漏
        else:
            # 密封不足，估算泄漏率
            leakage_rate = (1 - pressure_ratio) * P * np.pi * G * b * 1e-6  # L/min（简化）
        
        return {
            'leakage_rate': leakage_rate,  # L/min
            'pressure_ratio': pressure_ratio,
            'is_sealed': pressure_ratio >= 1.0,
        }
    
    def calculate_all(self) -> Dict:
        """
        执行所有密封性能计算
        
        Returns:
            包含所有计算结果的字典
        """
        sealing_pressure = self.calculate_sealing_pressure()
        sealing_check = self.check_sealing_capacity()
        leakage_rate = self.calculate_leakage_rate()
        
        return {
            'sealing_pressure': sealing_pressure,
            'sealing_check': {
                'is_ok': sealing_check[0],
                'details': sealing_check[1]
            },
            'leakage_rate': leakage_rate,
        }
