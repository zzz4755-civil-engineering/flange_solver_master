"""优化算法模块"""

import numpy as np
from typing import Dict, List, Tuple, Optional
from scipy.optimize import minimize, differential_evolution
from models.flange import FlangeModel, BoltModel, GasketModel
from core.strength import StrengthCalculator
from core.sealing import SealingCalculator


class OptimizationEngine:
    """优化引擎"""
    
    def __init__(self, flange: FlangeModel):
        """
        初始化优化引擎
        
        Args:
            flange: 法兰盘模型（作为初始设计）
        """
        self.flange = flange
        self.strength_calc = StrengthCalculator(flange)
        self.sealing_calc = SealingCalculator(flange)
    
    def optimize_bolt_number(self, 
                             min_bolts: int = 4,
                             max_bolts: int = 32,
                             step: int = 4) -> Dict:
        """
        优化螺栓数量
        
        Args:
            min_bolts: 最小螺栓数量
            max_bolts: 最大螺栓数量
            step: 螺栓数量步长
        
        Returns:
            优化结果字典
        """
        best_result = None
        best_score = float('inf')
        results = []
        
        for n_bolts in range(min_bolts, max_bolts + 1, step):
            # 创建新的螺栓模型
            new_bolt = BoltModel(
                diameter=self.flange.bolt.diameter,
                number=n_bolts,
                material=self.flange.bolt.material,
                yield_strength=self.flange.bolt.yield_strength,
                tensile_strength=self.flange.bolt.tensile_strength,
                pitch_circle_diameter=self.flange.bolt.pitch_circle_diameter
            )
            
            # 创建临时法兰模型
            temp_flange = FlangeModel(
                inner_diameter=self.flange.inner_diameter,
                outer_diameter=self.flange.outer_diameter,
                thickness=self.flange.thickness,
                design_pressure=self.flange.design_pressure,
                design_temperature=self.flange.design_temperature,
                material=self.flange.material,
                yield_strength=self.flange.yield_strength,
                tensile_strength=self.flange.tensile_strength,
                allowable_stress=self.flange.allowable_stress,
                bolt=new_bolt,
                gasket=self.flange.gasket
            )
            
            try:
                # 计算强度
                strength_calc = StrengthCalculator(temp_flange)
                strength_results = strength_calc.calculate_all()
                
                # 计算密封性能
                sealing_calc = SealingCalculator(temp_flange)
                sealing_results = sealing_calc.calculate_all()
                
                # 计算评分（越小越好）
                # 考虑强度安全系数、密封性能、螺栓数量（成本）
                bolt_check = strength_results['bolt_check']
                flange_check = strength_results['flange_check']
                sealing_check = sealing_results['sealing_check']
                
                # 如果所有检查都通过，计算评分
                if (bolt_check['is_ok'] and flange_check['is_ok'] and 
                    sealing_check['is_ok']):
                    
                    # 评分：安全系数越大越好，螺栓数量越少越好
                    score = (
                        1.0 / bolt_check['details']['safety_factor_operating'] +
                        1.0 / flange_check['details']['safety_factor'] +
                        1.0 / (sealing_check['details']['safety_margin_operating'] / 100 + 1) +
                        n_bolts / 100.0  # 螺栓数量成本项
                    )
                    
                    if score < best_score:
                        best_score = score
                        best_result = {
                            'bolt_number': n_bolts,
                            'strength_results': strength_results,
                            'sealing_results': sealing_results,
                            'score': score
                        }
                    
                    results.append({
                        'bolt_number': n_bolts,
                        'is_valid': True,
                        'score': score
                    })
                else:
                    results.append({
                        'bolt_number': n_bolts,
                        'is_valid': False,
                        'score': None
                    })
            except Exception as e:
                results.append({
                    'bolt_number': n_bolts,
                    'is_valid': False,
                    'error': str(e)
                })
        
        return {
            'best_result': best_result,
            'all_results': results,
            'optimization_type': 'bolt_number'
        }
    
    def optimize_flange_thickness(self,
                                  min_thickness: float = 10.0,
                                  max_thickness: float = 100.0,
                                  step: float = 5.0) -> Dict:
        """
        优化法兰厚度
        
        Args:
            min_thickness: 最小厚度 (mm)
            max_thickness: 最大厚度 (mm)
            step: 厚度步长 (mm)
        
        Returns:
            优化结果字典
        """
        best_result = None
        best_score = float('inf')
        results = []
        
        thicknesses = np.arange(min_thickness, max_thickness + step, step)
        
        for thickness in thicknesses:
            # 创建临时法兰模型
            temp_flange = FlangeModel(
                inner_diameter=self.flange.inner_diameter,
                outer_diameter=self.flange.outer_diameter,
                thickness=thickness,
                design_pressure=self.flange.design_pressure,
                design_temperature=self.flange.design_temperature,
                material=self.flange.material,
                yield_strength=self.flange.yield_strength,
                tensile_strength=self.flange.tensile_strength,
                allowable_stress=self.flange.allowable_stress,
                bolt=self.flange.bolt,
                gasket=self.flange.gasket
            )
            
            try:
                # 计算强度
                strength_calc = StrengthCalculator(temp_flange)
                strength_results = strength_calc.calculate_all()
                
                # 计算密封性能
                sealing_calc = SealingCalculator(temp_flange)
                sealing_results = sealing_calc.calculate_all()
                
                # 计算评分
                bolt_check = strength_results['bolt_check']
                flange_check = strength_results['flange_check']
                sealing_check = sealing_results['sealing_check']
                
                if (bolt_check['is_ok'] and flange_check['is_ok'] and 
                    sealing_check['is_ok']):
                    
                    # 评分：安全系数越大越好，厚度越小越好（成本）
                    score = (
                        1.0 / bolt_check['details']['safety_factor_operating'] +
                        1.0 / flange_check['details']['safety_factor'] +
                        thickness / 1000.0  # 厚度成本项
                    )
                    
                    if score < best_score:
                        best_score = score
                        best_result = {
                            'thickness': thickness,
                            'strength_results': strength_results,
                            'sealing_results': sealing_results,
                            'score': score
                        }
                    
                    results.append({
                        'thickness': thickness,
                        'is_valid': True,
                        'score': score
                    })
                else:
                    results.append({
                        'thickness': thickness,
                        'is_valid': False,
                        'score': None
                    })
            except Exception as e:
                results.append({
                    'thickness': thickness,
                    'is_valid': False,
                    'error': str(e)
                })
        
        return {
            'best_result': best_result,
            'all_results': results,
            'optimization_type': 'flange_thickness'
        }
    
    def optimize_comprehensive(self,
                              thickness_range: Tuple[float, float] = (10.0, 100.0),
                              bolt_number_range: Tuple[int, int] = (4, 32)) -> Dict:
        """
        综合优化（厚度和螺栓数量）
        
        Args:
            thickness_range: 厚度范围 (min, max)
            bolt_number_range: 螺栓数量范围 (min, max)
        
        Returns:
            优化结果字典
        """
        best_result = None
        best_score = float('inf')
        
        thicknesses = np.arange(thickness_range[0], thickness_range[1] + 5, 5)
        bolt_numbers = range(bolt_number_range[0], bolt_number_range[1] + 1, 4)
        
        for thickness in thicknesses:
            for n_bolts in bolt_numbers:
                # 创建新的螺栓模型
                new_bolt = BoltModel(
                    diameter=self.flange.bolt.diameter,
                    number=n_bolts,
                    material=self.flange.bolt.material,
                    yield_strength=self.flange.bolt.yield_strength,
                    tensile_strength=self.flange.bolt.tensile_strength,
                    pitch_circle_diameter=self.flange.bolt.pitch_circle_diameter
                )
                
                # 创建临时法兰模型
                temp_flange = FlangeModel(
                    inner_diameter=self.flange.inner_diameter,
                    outer_diameter=self.flange.outer_diameter,
                    thickness=thickness,
                    design_pressure=self.flange.design_pressure,
                    design_temperature=self.flange.design_temperature,
                    material=self.flange.material,
                    yield_strength=self.flange.yield_strength,
                    tensile_strength=self.flange.tensile_strength,
                    allowable_stress=self.flange.allowable_stress,
                    bolt=new_bolt,
                    gasket=self.flange.gasket
                )
                
                try:
                    # 计算强度
                    strength_calc = StrengthCalculator(temp_flange)
                    strength_results = strength_calc.calculate_all()
                    
                    # 计算密封性能
                    sealing_calc = SealingCalculator(temp_flange)
                    sealing_results = sealing_calc.calculate_all()
                    
                    # 计算评分
                    bolt_check = strength_results['bolt_check']
                    flange_check = strength_results['flange_check']
                    sealing_check = sealing_results['sealing_check']
                    
                    if (bolt_check['is_ok'] and flange_check['is_ok'] and 
                        sealing_check['is_ok']):
                        
                        # 综合评分
                        score = (
                            1.0 / bolt_check['details']['safety_factor_operating'] +
                            1.0 / flange_check['details']['safety_factor'] +
                            thickness / 1000.0 +  # 厚度成本
                            n_bolts / 100.0  # 螺栓数量成本
                        )
                        
                        if score < best_score:
                            best_score = score
                            best_result = {
                                'thickness': thickness,
                                'bolt_number': n_bolts,
                                'strength_results': strength_results,
                                'sealing_results': sealing_results,
                                'score': score
                            }
                except Exception:
                    continue
        
        return {
            'best_result': best_result,
            'optimization_type': 'comprehensive'
        }
