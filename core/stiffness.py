"""刚度计算模块"""

import numpy as np
from typing import Dict
from models.flange import FlangeModel
from utils.constants import STEEL_E_MODULUS, STEEL_POISSON_RATIO


class StiffnessCalculator:
    """刚度计算器"""
    
    def __init__(self, flange: FlangeModel):
        """
        初始化刚度计算器
        
        Args:
            flange: 法兰盘模型
        """
        self.flange = flange
        self.E = STEEL_E_MODULUS  # 弹性模量 (MPa)
        self.nu = STEEL_POISSON_RATIO  # 泊松比
    
    def calculate_flange_stiffness(self) -> Dict[str, float]:
        """
        计算法兰盘刚度
        
        Returns:
            包含刚度信息的字典
        """
        D_i = self.flange.inner_diameter
        D_o = self.flange.outer_diameter
        t = self.flange.effective_thickness
        
        # 计算惯性矩
        I = np.pi * (D_o**4 - D_i**4) / 64.0  # mm⁴
        
        # 计算抗弯刚度
        EI = self.E * I  # N·mm²
        
        # 计算抗扭刚度（简化）
        J = np.pi * (D_o**4 - D_i**4) / 32.0  # mm⁴
        GJ = self.E * J / (2 * (1 + self.nu))  # N·mm²
        
        # 计算轴向刚度
        A = np.pi * (D_o**2 - D_i**2) / 4.0  # mm²
        EA = self.E * A  # N
        
        return {
            'moment_of_inertia': I,  # mm⁴
            'bending_stiffness': EI,  # N·mm²
            'torsional_stiffness': GJ,  # N·mm²
            'axial_stiffness': EA,  # N
            'cross_sectional_area': A,  # mm²
        }
    
    def calculate_bolt_stiffness(self) -> Dict[str, float]:
        """
        计算螺栓刚度
        
        Returns:
            包含螺栓刚度信息的字典
        """
        if self.flange.bolt is None:
            raise ValueError("未定义螺栓参数")
        
        bolt = self.flange.bolt
        d = bolt.diameter
        
        # 螺栓有效截面积（简化）
        A_bolt = np.pi * (d - 0.9382 * 2.309)**2 / 4.0  # mm²
        
        # 估算螺栓长度（简化，实际应根据结构确定）
        L_bolt = self.flange.thickness * 2 + 20  # mm（假设值）
        
        # 螺栓轴向刚度
        k_bolt = self.E * A_bolt / L_bolt  # N/mm
        
        # 总螺栓刚度
        k_bolt_total = k_bolt * bolt.number  # N/mm
        
        return {
            'single_bolt_stiffness': k_bolt,  # N/mm
            'total_bolt_stiffness': k_bolt_total,  # N/mm
            'bolt_area': A_bolt,  # mm²
            'estimated_length': L_bolt,  # mm
        }
    
    def calculate_joint_stiffness(self) -> Dict[str, float]:
        """
        计算连接刚度
        
        Returns:
            包含连接刚度信息的字典
        """
        flange_stiffness = self.calculate_flange_stiffness()
        bolt_stiffness = self.calculate_bolt_stiffness()
        
        # 连接刚度（简化计算）
        # 实际应考虑垫片刚度、接触刚度等
        k_joint = 1 / (1 / bolt_stiffness['total_bolt_stiffness'] + 
                       1 / flange_stiffness['axial_stiffness'])  # N/mm
        
        return {
            'joint_stiffness': k_joint,  # N/mm
            'flange_stiffness': flange_stiffness,
            'bolt_stiffness': bolt_stiffness,
        }
    
    def calculate_deflection(self, load: float) -> Dict[str, float]:
        """
        计算在给定载荷下的变形
        
        Args:
            load: 载荷 (N)
        
        Returns:
            包含变形信息的字典
        """
        joint_stiffness = self.calculate_joint_stiffness()
        k = joint_stiffness['joint_stiffness']
        
        # 轴向变形
        delta_axial = load / k  # mm
        
        # 估算弯曲变形（简化）
        flange_stiffness = self.calculate_flange_stiffness()
        EI = flange_stiffness['bending_stiffness']
        D_b = self.flange.bolt.pitch_circle_diameter if self.flange.bolt else self.flange.outer_diameter
        
        # 简化为悬臂梁模型
        L = D_b / 2.0  # 简化长度
        delta_bending = load * L**3 / (3 * EI)  # mm
        
        return {
            'axial_deflection': delta_axial,  # mm
            'bending_deflection': delta_bending,  # mm
            'total_deflection': delta_axial + delta_bending,  # mm
        }
    
    def calculate_all(self) -> Dict:
        """
        执行所有刚度计算
        
        Returns:
            包含所有计算结果的字典
        """
        return {
            'flange_stiffness': self.calculate_flange_stiffness(),
            'bolt_stiffness': self.calculate_bolt_stiffness(),
            'joint_stiffness': self.calculate_joint_stiffness(),
        }
