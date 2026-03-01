"""验算模块"""

from typing import Dict, List
from models.flange import FlangeModel
from core.strength import StrengthCalculator
from core.stiffness import StiffnessCalculator
from core.sealing import SealingCalculator


class VerificationEngine:
    """验算引擎"""
    
    def __init__(self, flange: FlangeModel):
        """
        初始化验算引擎
        
        Args:
            flange: 法兰盘模型
        """
        self.flange = flange
        self.strength_calc = StrengthCalculator(flange)
        self.stiffness_calc = StiffnessCalculator(flange)
        self.sealing_calc = SealingCalculator(flange)
    
    def verify_all(self) -> Dict:
        """
        执行全面验算
        
        Returns:
            包含所有验算结果的字典
        """
        # 1. 强度验算
        strength_results = self.strength_calc.calculate_all()
        
        # 2. 刚度验算
        stiffness_results = self.stiffness_calc.calculate_all()
        
        # 3. 密封性能验算
        sealing_results = self.sealing_calc.calculate_all()
        
        # 4. 综合判断（使用 .get 避免某项缺失时抛错，确保三项均参与判断）
        is_ok = (
            strength_results.get('bolt_check', {}).get('is_ok', False) and
            strength_results.get('flange_check', {}).get('is_ok', False) and
            sealing_results.get('sealing_check', {}).get('is_ok', False)
        )
        
        # 5. 收集所有问题
        issues = []
        warnings = []
        
        if not strength_results.get('bolt_check', {}).get('is_ok', True):
            issues.append("螺栓强度不满足要求")
            details = strength_results.get('bolt_check', {}).get('details', {})
            if details.get('safety_factor_operating', 2.0) < 1.2:
                issues.append(f"操作工况螺栓安全系数过低: {details.get('safety_factor_operating', 0):.2f}")
            if details.get('safety_factor_preload', 2.0) < 1.2:
                issues.append(f"预紧工况螺栓安全系数过低: {details.get('safety_factor_preload', 0):.2f}")
        
        if not strength_results.get('flange_check', {}).get('is_ok', True):
            issues.append("法兰强度不满足要求")
            details = strength_results.get('flange_check', {}).get('details', {})
            if details.get('safety_factor', 2.0) < 1.2:
                issues.append(f"法兰安全系数过低: {details.get('safety_factor', 0):.2f}")
        
        if not sealing_results.get('sealing_check', {}).get('is_ok', True):
            issues.append("密封性能不满足要求")
            details = sealing_results.get('sealing_check', {}).get('details', {})
            if not details.get('operating_check', True):
                issues.append("操作工况密封压力不足")
            if not details.get('preload_check', True):
                issues.append("预紧工况密封压力不足")
        
        # 警告信息
        if strength_results.get('bolt_check', {}).get('is_ok', False):
            details = strength_results.get('bolt_check', {}).get('details', {})
            if details.get('safety_factor_operating', 2.0) < 1.5:
                warnings.append(f"螺栓安全系数偏低: {details.get('safety_factor_operating', 0):.2f}")
        
        if strength_results.get('flange_check', {}).get('is_ok', False):
            details = strength_results.get('flange_check', {}).get('details', {})
            if details.get('safety_factor', 2.0) < 1.5:
                warnings.append(f"法兰安全系数偏低: {details.get('safety_factor', 0):.2f}")
        
        leak_val = (sealing_results.get('leakage_rate') or {}).get('leakage_rate', 0)
        if leak_val > 0:
            warnings.append(f"存在泄漏风险，估算泄漏率: {leak_val:.6f} L/min")
        
        return {
            'is_ok': is_ok,
            'strength': strength_results,
            'stiffness': stiffness_results,
            'sealing': sealing_results,
            'issues': issues,
            'warnings': warnings,
            'summary': self._generate_summary(is_ok, issues, warnings)
        }
    
    def _generate_summary(self, is_ok: bool, issues: List[str], warnings: List[str]) -> str:
        """
        生成验算摘要
        
        Args:
            is_ok: 是否通过验算
            issues: 问题列表
            warnings: 警告列表
        
        Returns:
            摘要字符串
        """
        if is_ok:
            summary = "[通过] 验算通过：所有项目均满足设计要求"
        else:
            summary = "[未通过] 验算未通过：存在以下问题需要解决"
        
        if warnings:
            summary += f"\n[警告] 警告：{len(warnings)} 项"
        
        return summary
    
    def get_detailed_report(self) -> str:
        """
        生成详细报告
        
        Returns:
            详细报告字符串
        """
        results = self.verify_all()
        report = []
        
        report.append("=" * 60)
        report.append("法兰盘大师验算报告")
        report.append("=" * 60)
        report.append("")
        
        # 基本信息
        report.append("【基本信息】")
        report.append(f"法兰内径: {self.flange.inner_diameter:.2f} mm")
        report.append(f"法兰外径: {self.flange.outer_diameter:.2f} mm")
        report.append(f"法兰厚度: {self.flange.thickness:.2f} mm")
        report.append(f"设计压力: {self.flange.design_pressure:.2f} MPa")
        report.append(f"设计温度: {self.flange.design_temperature:.2f} °C")
        report.append(f"材料: {self.flange.material}")
        report.append("")
        
        # 螺栓信息
        if self.flange.bolt:
            report.append("【螺栓信息】")
            report.append(f"螺栓直径: {self.flange.bolt.diameter:.2f} mm")
            report.append(f"螺栓数量: {self.flange.bolt.number}")
            report.append(f"螺栓孔中心圆直径: {self.flange.bolt.pitch_circle_diameter:.2f} mm")
            report.append("")
        
        # 垫片信息
        if self.flange.gasket:
            report.append("【垫片信息】")
            report.append(f"垫片内径: {self.flange.gasket.inner_diameter:.2f} mm")
            report.append(f"垫片外径: {self.flange.gasket.outer_diameter:.2f} mm")
            report.append(f"垫片宽度: {self.flange.gasket.width:.2f} mm")
            report.append("")
        
        # 强度验算结果（使用 .get 避免某项缺失时中断报告生成）
        report.append("【强度验算结果】")
        bolt_check = results.get('strength', {}).get('bolt_check', {})
        flange_check = results.get('strength', {}).get('flange_check', {})
        
        report.append(f"螺栓强度: {'[通过]' if bolt_check.get('is_ok') else '[不通过]'}")
        if bolt_check.get('is_ok'):
            details = bolt_check.get('details', {})
            report.append(f"  操作工况应力: {details.get('operating_stress', 0):.2f} MPa")
            report.append(f"  操作工况安全系数: {details.get('safety_factor_operating', 0):.2f}")
            report.append(f"  预紧工况应力: {details.get('preload_stress', 0):.2f} MPa")
            report.append(f"  预紧工况安全系数: {details.get('safety_factor_preload', 0):.2f}")
        
        report.append(f"法兰强度: {'[通过]' if flange_check.get('is_ok') else '[不通过]'}")
        if flange_check.get('is_ok'):
            details = flange_check.get('details', {})
            report.append(f"  当量应力: {details.get('equivalent_stress', 0):.2f} MPa")
            report.append(f"  安全系数: {details.get('safety_factor', 0):.2f}")
        report.append("")
        
        # 密封性能验算结果
        report.append("【密封性能验算结果】")
        sealing_check = results.get('sealing', {}).get('sealing_check', {})
        report.append(f"密封性能: {'[通过]' if sealing_check.get('is_ok') else '[不通过]'}")
        if sealing_check.get('is_ok'):
            details = sealing_check.get('details', {})
            report.append(f"  操作工况密封压力: {details.get('operating_pressure', 0):.2f} MPa")
            report.append(f"  预紧工况密封压力: {details.get('preload_pressure', 0):.2f} MPa")
        report.append("")
        
        # 综合结论
        report.append("【综合结论】")
        report.append(results.get('summary', ''))
        report.append("")
        
        if results.get('issues'):
            report.append("【问题列表】")
            for i, issue in enumerate(results.get('issues', []), 1):
                report.append(f"{i}. {issue}")
            report.append("")
        
        if results.get('warnings'):
            report.append("【警告信息】")
            for i, warning in enumerate(results.get('warnings', []), 1):
                report.append(f"{i}. {warning}")
            report.append("")
        
        report.append("=" * 60)
        
        return "\n".join(report)
