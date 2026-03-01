"""
螺栓规格库 - 包含螺栓尺寸、套筒扳手尺寸和推荐扭矩值

用于样本生成和构造要求验算
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class BoltSpecification:
    """螺栓规格信息"""
    bolt_size: str  # 螺栓尺寸，如 'M20'
    socket_size: float  # 套筒/扳手对边尺寸 (mm)
    torque: float  # 推荐扭矩值 (N·m)
    bolt_diameter: float  # 螺栓公称直径 (mm)，用于数值计算
    standard_hole_diameter: Optional[float] = None  # 标准孔直径 (mm)，根据GB规范
    socket_size_old: Optional[float] = None  # 旧标准尺寸（如仍在使用）
    pitch: Optional[float] = None  # 螺距 (mm)，粗牙螺纹，根据GB/T 193-2003
    effective_diameter: Optional[float] = None  # 有效直径/应力截面直径 (mm)，d₃
    stress_area: Optional[float] = None  # 应力截面积 (mm²)，A_s


# ============================================================================
# 螺栓规格数据表（根据提供的表格录入）
# ============================================================================

def _calculate_standard_hole_diameter(bolt_diameter: float) -> float:
    """
    计算标准孔直径
    规则：按照十分之一螺栓直径扩孔，四舍五入取整，且扩孔量不小于1mm
    
    Args:
        bolt_diameter: 螺栓直径 (mm)
    
    Returns:
        标准孔直径 (mm)
    """
    # 扩孔量 = max(螺栓直径/10, 1mm)
    expansion = max(bolt_diameter / 10.0, 1.0)
    # 标准孔直径 = 螺栓直径 + 扩孔量，然后四舍五入取整
    hole_diameter = round(bolt_diameter + expansion)
    return hole_diameter


def _calculate_effective_diameter(bolt_diameter: float, pitch: float) -> float:
    """
    计算螺栓有效直径（应力截面直径）
    公式：d₃ = d - 0.9382 × p （适用于粗牙螺纹）
    
    Args:
        bolt_diameter: 螺栓公称直径 (mm)
        pitch: 螺距 (mm)
    
    Returns:
        有效直径 d₃ (mm)
    """
    return bolt_diameter - 0.9382 * pitch


def _calculate_stress_area(effective_diameter: float) -> float:
    """
    计算螺栓应力截面积
    公式：A_s = π/4 × d₃²
    
    Args:
        effective_diameter: 有效直径 d₃ (mm)
    
    Returns:
        应力截面积 A_s (mm²)
    """
    import math
    return math.pi * (effective_diameter ** 2) / 4.0


BOLT_SPECS: List[BoltSpecification] = [
    # M3 - M14
    # 螺距根据GB/T 193-2003标准（粗牙螺纹）
    BoltSpecification(bolt_size='M3', socket_size=5.5, torque=1.14, bolt_diameter=3.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(3.0),
                     pitch=0.5, effective_diameter=_calculate_effective_diameter(3.0, 0.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(3.0, 0.5))),
    BoltSpecification(bolt_size='M4', socket_size=7.0, torque=2.7, bolt_diameter=4.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(4.0),
                     pitch=0.7, effective_diameter=_calculate_effective_diameter(4.0, 0.7),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(4.0, 0.7))),
    BoltSpecification(bolt_size='M5', socket_size=8.0, torque=5.4, bolt_diameter=5.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(5.0),
                     pitch=0.8, effective_diameter=_calculate_effective_diameter(5.0, 0.8),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(5.0, 0.8))),
    BoltSpecification(bolt_size='M6', socket_size=10.0, torque=9.2, bolt_diameter=6.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(6.0),
                     pitch=1.0, effective_diameter=_calculate_effective_diameter(6.0, 1.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(6.0, 1.0))),
    BoltSpecification(bolt_size='M8', socket_size=13.0, socket_size_old=14.0, torque=22.0, bolt_diameter=8.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(8.0),
                     pitch=1.25, effective_diameter=_calculate_effective_diameter(8.0, 1.25),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(8.0, 1.25))),
    BoltSpecification(bolt_size='M10', socket_size=16.0, socket_size_old=17.0, torque=44.0, bolt_diameter=10.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(10.0),
                     pitch=1.5, effective_diameter=_calculate_effective_diameter(10.0, 1.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(10.0, 1.5))),
    # M12: 根据GB规范表3.1.1，标准孔直径13.5mm（保留规范值）
    BoltSpecification(bolt_size='M12', socket_size=18.0, socket_size_old=19.0, torque=76.0, bolt_diameter=12.0, 
                     standard_hole_diameter=13.5,
                     pitch=1.75, effective_diameter=_calculate_effective_diameter(12.0, 1.75),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(12.0, 1.75))),
    BoltSpecification(bolt_size='M14', socket_size=21.0, socket_size_old=22.0, torque=122.0, bolt_diameter=14.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(14.0),
                     pitch=2.0, effective_diameter=_calculate_effective_diameter(14.0, 2.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(14.0, 2.0))),
    
    # M16 - M33
    # M16: 根据GB规范表3.1.1，标准孔直径17.5mm（保留规范值）
    BoltSpecification(bolt_size='M16', socket_size=24.0, torque=190.0, bolt_diameter=16.0, 
                     standard_hole_diameter=17.5,
                     pitch=2.0, effective_diameter=_calculate_effective_diameter(16.0, 2.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(16.0, 2.0))),
    # M18: 按新规则计算
    BoltSpecification(bolt_size='M18', socket_size=27.0, torque=270.0, bolt_diameter=18.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(18.0),
                     pitch=2.5, effective_diameter=_calculate_effective_diameter(18.0, 2.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(18.0, 2.5))),
    # M20: 根据GB规范表3.1.1，标准孔直径22mm（保留规范值）
    BoltSpecification(bolt_size='M20', socket_size=30.0, torque=370.0, bolt_diameter=20.0, 
                     standard_hole_diameter=22.0,
                     pitch=2.5, effective_diameter=_calculate_effective_diameter(20.0, 2.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(20.0, 2.5))),
    # M22: 根据GB规范表3.1.1，标准孔直径24mm（保留规范值）
    BoltSpecification(bolt_size='M22', socket_size=34.0, torque=500.0, bolt_diameter=22.0, 
                     standard_hole_diameter=24.0,
                     pitch=2.5, effective_diameter=_calculate_effective_diameter(22.0, 2.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(22.0, 2.5))),
    # M24: 根据GB规范表3.1.1，标准孔直径26mm（保留规范值）
    BoltSpecification(bolt_size='M24', socket_size=36.0, torque=650.0, bolt_diameter=24.0, 
                     standard_hole_diameter=26.0,
                     pitch=3.0, effective_diameter=_calculate_effective_diameter(24.0, 3.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(24.0, 3.0))),
    # M27: 根据GB规范表3.1.1，标准孔直径30mm（保留规范值）
    BoltSpecification(bolt_size='M27', socket_size=41.0, torque=940.0, bolt_diameter=27.0, 
                     standard_hole_diameter=30.0,
                     pitch=3.0, effective_diameter=_calculate_effective_diameter(27.0, 3.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(27.0, 3.0))),
    # M30: 根据GB规范表3.1.1，标准孔直径33mm（保留规范值）
    BoltSpecification(bolt_size='M30', socket_size=46.0, torque=1260.0, bolt_diameter=30.0, 
                     standard_hole_diameter=33.0,
                     pitch=3.5, effective_diameter=_calculate_effective_diameter(30.0, 3.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(30.0, 3.5))),
    # M33: 按新规则计算
    BoltSpecification(bolt_size='M33', socket_size=50.0, torque=1750.0, bolt_diameter=33.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(33.0),
                     pitch=3.5, effective_diameter=_calculate_effective_diameter(33.0, 3.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(33.0, 3.5))),
    
    # M36 - M60（按新规则计算）
    BoltSpecification(bolt_size='M36', socket_size=55.0, torque=2250.0, bolt_diameter=36.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(36.0),
                     pitch=4.0, effective_diameter=_calculate_effective_diameter(36.0, 4.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(36.0, 4.0))),
    BoltSpecification(bolt_size='M39', socket_size=60.0, torque=290.0, bolt_diameter=39.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(39.0),
                     pitch=4.0, effective_diameter=_calculate_effective_diameter(39.0, 4.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(39.0, 4.0))),  # 注意：扭矩值可能为表格错误
    BoltSpecification(bolt_size='M42', socket_size=65.0, torque=3600.0, bolt_diameter=42.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(42.0),
                     pitch=4.5, effective_diameter=_calculate_effective_diameter(42.0, 4.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(42.0, 4.5))),
    BoltSpecification(bolt_size='M45', socket_size=70.0, torque=4500.0, bolt_diameter=45.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(45.0),
                     pitch=4.5, effective_diameter=_calculate_effective_diameter(45.0, 4.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(45.0, 4.5))),
    BoltSpecification(bolt_size='M48', socket_size=75.0, torque=5300.0, bolt_diameter=48.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(48.0),
                     pitch=5.0, effective_diameter=_calculate_effective_diameter(48.0, 5.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(48.0, 5.0))),
    BoltSpecification(bolt_size='M52', socket_size=80.0, torque=680.0, bolt_diameter=52.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(52.0),
                     pitch=5.0, effective_diameter=_calculate_effective_diameter(52.0, 5.0),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(52.0, 5.0))),  # 注意：扭矩值可能为表格错误
    BoltSpecification(bolt_size='M56', socket_size=85.0, torque=8600.0, bolt_diameter=56.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(56.0),
                     pitch=5.5, effective_diameter=_calculate_effective_diameter(56.0, 5.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(56.0, 5.5))),
    BoltSpecification(bolt_size='M60', socket_size=90.0, torque=10600.0, bolt_diameter=60.0, 
                     standard_hole_diameter=_calculate_standard_hole_diameter(60.0),
                     pitch=5.5, effective_diameter=_calculate_effective_diameter(60.0, 5.5),
                     stress_area=_calculate_stress_area(_calculate_effective_diameter(60.0, 5.5))),
]

# 创建快速查询字典
_BOLT_SIZE_TO_SPEC: Dict[str, BoltSpecification] = {
    spec.bolt_size: spec for spec in BOLT_SPECS
}

_BOLT_DIAMETER_TO_SPEC: Dict[float, BoltSpecification] = {
    spec.bolt_diameter: spec for spec in BOLT_SPECS
}

# 标准螺栓直径列表（用于样本生成）
STANDARD_BOLT_DIAMETERS: List[float] = sorted([spec.bolt_diameter for spec in BOLT_SPECS])

# 标准螺栓尺寸字符串列表
STANDARD_BOLT_SIZES: List[str] = [spec.bolt_size for spec in BOLT_SPECS]


# ============================================================================
# 查询函数
# ============================================================================

def get_bolt_spec(bolt_size: Optional[str] = None, bolt_diameter: Optional[float] = None) -> Optional[BoltSpecification]:
    """
    根据螺栓尺寸或直径获取规格信息
    
    Args:
        bolt_size: 螺栓尺寸字符串，如 'M20'
        bolt_diameter: 螺栓公称直径 (mm)，如 20.0
    
    Returns:
        BoltSpecification对象，如果未找到返回None
    
    Examples:
        >>> spec = get_bolt_spec(bolt_size='M20')
        >>> print(spec.socket_size)  # 30.0
        >>> print(spec.torque)  # 370.0
        
        >>> spec = get_bolt_spec(bolt_diameter=20.0)
        >>> print(spec.bolt_size)  # 'M20'
    """
    if bolt_size:
        return _BOLT_SIZE_TO_SPEC.get(bolt_size.upper())
    elif bolt_diameter is not None:
        # 精确匹配
        if bolt_diameter in _BOLT_DIAMETER_TO_SPEC:
            return _BOLT_DIAMETER_TO_SPEC[bolt_diameter]
        # 近似匹配（允许0.5mm误差）
        for diameter, spec in _BOLT_DIAMETER_TO_SPEC.items():
            if abs(diameter - bolt_diameter) < 0.5:
                return spec
    return None


def get_socket_size(bolt_diameter: float) -> Optional[float]:
    """
    根据螺栓直径获取套筒扳手尺寸
    
    Args:
        bolt_diameter: 螺栓公称直径 (mm)
    
    Returns:
        套筒扳手对边尺寸 (mm)，如果未找到返回None
    """
    spec = get_bolt_spec(bolt_diameter=bolt_diameter)
    return spec.socket_size if spec else None


def get_recommended_torque(bolt_diameter: float) -> Optional[float]:
    """
    根据螺栓直径获取推荐扭矩值
    
    Args:
        bolt_diameter: 螺栓公称直径 (mm)
    
    Returns:
        推荐扭矩值 (N·m)，如果未找到返回None
    """
    spec = get_bolt_spec(bolt_diameter=bolt_diameter)
    return spec.torque if spec else None


def is_standard_bolt_diameter(bolt_diameter: float, tolerance: float = 0.5) -> bool:
    """
    检查螺栓直径是否为标准规格
    
    Args:
        bolt_diameter: 螺栓直径 (mm)
        tolerance: 允许误差 (mm)
    
    Returns:
        如果是标准规格返回True，否则返回False
    """
    for std_diameter in STANDARD_BOLT_DIAMETERS:
        if abs(std_diameter - bolt_diameter) <= tolerance:
            return True
    return False


def get_nearest_standard_diameter(bolt_diameter: float) -> Optional[float]:
    """
    获取最接近的标准螺栓直径
    
    Args:
        bolt_diameter: 螺栓直径 (mm)
    
    Returns:
        最接近的标准直径 (mm)，如果距离太远返回None
    """
    if not STANDARD_BOLT_DIAMETERS:
        return None
    
    nearest = min(STANDARD_BOLT_DIAMETERS, key=lambda x: abs(x - bolt_diameter))
    if abs(nearest - bolt_diameter) <= 1.0:  # 允许1mm误差
        return nearest
    return None


def get_bolt_diameter_range() -> Tuple[float, float]:
    """
    获取标准螺栓直径的范围
    
    Returns:
        (最小直径, 最大直径) 元组
    """
    if not STANDARD_BOLT_DIAMETERS:
        return (0.0, 0.0)
    return (min(STANDARD_BOLT_DIAMETERS), max(STANDARD_BOLT_DIAMETERS))


def get_available_bolt_diameters_in_range(min_diameter: float, max_diameter: float) -> List[float]:
    """
    获取指定范围内的所有标准螺栓直径
    
    Args:
        min_diameter: 最小直径 (mm)
        max_diameter: 最大直径 (mm)
    
    Returns:
        标准螺栓直径列表
    """
    return [d for d in STANDARD_BOLT_DIAMETERS if min_diameter <= d <= max_diameter]


def get_standard_hole_diameter(bolt_diameter: float) -> Optional[float]:
    """
    根据螺栓直径获取标准孔直径（根据GB规范表3.1.1）
    
    Args:
        bolt_diameter: 螺栓公称直径 (mm)
    
    Returns:
        标准孔直径 (mm)，如果未找到或未提供返回None
    
    Examples:
        >>> hole_d = get_standard_hole_diameter(20.0)
        >>> print(hole_d)  # 22.0
        
        >>> hole_d = get_standard_hole_diameter(16.0)
        >>> print(hole_d)  # 17.5
    """
    spec = get_bolt_spec(bolt_diameter=bolt_diameter)
    return spec.standard_hole_diameter if spec else None


def get_bolt_pitch(bolt_diameter: float) -> Optional[float]:
    """
    根据螺栓直径获取螺距（粗牙螺纹，GB/T 193-2003）
    
    Args:
        bolt_diameter: 螺栓公称直径 (mm)
    
    Returns:
        螺距 (mm)，如果未找到返回None
    
    Examples:
        >>> pitch = get_bolt_pitch(20.0)
        >>> print(pitch)  # 2.5
        
        >>> pitch = get_bolt_pitch(24.0)
        >>> print(pitch)  # 3.0
    """
    spec = get_bolt_spec(bolt_diameter=bolt_diameter)
    return spec.pitch if spec else None


def get_bolt_effective_diameter(bolt_diameter: float) -> Optional[float]:
    """
    根据螺栓直径获取有效直径（应力截面直径 d₃）
    
    Args:
        bolt_diameter: 螺栓公称直径 (mm)
    
    Returns:
        有效直径 d₃ (mm)，如果未找到返回None
    
    Examples:
        >>> d_eff = get_bolt_effective_diameter(20.0)
        >>> print(f"{d_eff:.3f}")  # 17.655
    """
    spec = get_bolt_spec(bolt_diameter=bolt_diameter)
    return spec.effective_diameter if spec else None


def get_bolt_stress_area(bolt_diameter: float) -> Optional[float]:
    """
    根据螺栓直径获取应力截面积 A_s
    
    Args:
        bolt_diameter: 螺栓公称直径 (mm)
    
    Returns:
        应力截面积 A_s (mm²)，如果未找到返回None
    
    Examples:
        >>> A_s = get_bolt_stress_area(20.0)
        >>> print(f"{A_s:.2f}")  # 244.79 mm²
        
        >>> A_s = get_bolt_stress_area(24.0)
        >>> print(f"{A_s:.2f}")  # 352.50 mm²
    """
    spec = get_bolt_spec(bolt_diameter=bolt_diameter)
    return spec.stress_area if spec else None
