"""
钢结构材料库

数据来源：
1. GB 50017-2017《钢结构设计标准》- 钢材和螺栓的设计强度值
2. DL/T 架空输电线路杆塔结构设计技术规程 - C级镀锌粗制螺栓强度设计值
   （4.8级、6.8级、8.8级、10.9级）

包含钢材和螺栓的设计强度值
"""

from typing import Dict, Optional
from dataclasses import dataclass


@dataclass
class SteelDesignStrength:
    """钢材设计强度 (MPa) - GB 50017-2017"""
    # 抗拉、抗压、抗弯强度设计值
    f: float  # 抗拉、抗压、抗弯强度设计值
    fv: float  # 抗剪强度设计值
    fce: float  # 端面承压强度设计值（刨平顶紧）
    # 物理属性
    E: float = 206000.0  # 弹性模量 (MPa)
    G: float = 79000.0  # 剪切模量 (MPa)
    nu: float = 0.3  # 泊松比
    # 材料密度 (kg/m³)
    density: float = 7850.0


@dataclass
class BoltDesignStrength:
    """螺栓设计强度 (MPa) - GB 50017-2017"""
    # 抗拉强度设计值
    ftb: float
    # 抗剪强度设计值
    fvb: float
    # 承压强度设计值（构件）
    fcb: float
    # 物理属性
    E: float = 206000.0  # 弹性模量 (MPa)
    G: float = 79000.0  # 剪切模量 (MPa)
    nu: float = 0.3  # 泊松比


# ============================================================================
# 钢材设计强度库 - GB 50017-2017 表3.4.1-1
# ============================================================================

# Q235钢（厚度或直径 ≤ 16mm）
STEEL_Q235_T16 = SteelDesignStrength(
    f=215.0,      # 抗拉、抗压、抗弯强度设计值
    fv=125.0,     # 抗剪强度设计值
    fce=325.0,    # 端面承压强度设计值
)

# Q235钢（厚度或直径 16~40mm）
STEEL_Q235_T40 = SteelDesignStrength(
    f=205.0,
    fv=120.0,
    fce=325.0,
)

# Q235钢（厚度或直径 40~60mm）
STEEL_Q235_T60 = SteelDesignStrength(
    f=200.0,
    fv=115.0,
    fce=325.0,
)

# Q235钢（厚度或直径 60~100mm）
STEEL_Q235_T100 = SteelDesignStrength(
    f=190.0,
    fv=110.0,
    fce=325.0,
)

# Q355钢（厚度或直径 ≤ 16mm）
STEEL_Q355_T16 = SteelDesignStrength(
    f=310.0,
    fv=180.0,
    fce=400.0,
)

# Q355钢（厚度或直径 16~40mm）
STEEL_Q355_T40 = SteelDesignStrength(
    f=295.0,
    fv=170.0,
    fce=400.0,
)

# Q355钢（厚度或直径 40~63mm）
STEEL_Q355_T63 = SteelDesignStrength(
    f=290.0,
    fv=165.0,
    fce=400.0,
)

# Q355钢（厚度或直径 63~100mm）
STEEL_Q355_T100 = SteelDesignStrength(
    f=280.0,
    fv=160.0,
    fce=400.0,
)

# Q390钢（厚度或直径 ≤ 16mm）
STEEL_Q390_T16 = SteelDesignStrength(
    f=350.0,
    fv=205.0,
    fce=415.0,
)

# Q390钢（厚度或直径 16~40mm）
STEEL_Q390_T40 = SteelDesignStrength(
    f=335.0,
    fv=190.0,
    fce=415.0,
)

# Q390钢（厚度或直径 40~63mm）
STEEL_Q390_T63 = SteelDesignStrength(
    f=330.0,
    fv=185.0,
    fce=415.0,
)

# Q390钢（厚度或直径 63~100mm）
STEEL_Q390_T100 = SteelDesignStrength(
    f=320.0,
    fv=180.0,
    fce=415.0,
)

# Q420钢（厚度或直径 ≤ 16mm）
STEEL_Q420_T16 = SteelDesignStrength(
    f=380.0,
    fv=220.0,
    fce=440.0,
)

# Q420钢（厚度或直径 16~40mm）
STEEL_Q420_T40 = SteelDesignStrength(
    f=360.0,
    fv=210.0,
    fce=440.0,
)

# Q420钢（厚度或直径 40~63mm）
STEEL_Q420_T63 = SteelDesignStrength(
    f=350.0,
    fv=200.0,
    fce=440.0,
)

# Q420钢（厚度或直径 63~100mm）
STEEL_Q420_T100 = SteelDesignStrength(
    f=340.0,
    fv=195.0,
    fce=440.0,
)

# Q460钢（厚度或直径 ≤ 16mm）
STEEL_Q460_T16 = SteelDesignStrength(
    f=410.0,
    fv=240.0,
    fce=470.0,
)

# Q460钢（厚度或直径 16~40mm）
STEEL_Q460_T40 = SteelDesignStrength(
    f=390.0,
    fv=225.0,
    fce=470.0,
)

# Q460钢（厚度或直径 40~63mm）
STEEL_Q460_T63 = SteelDesignStrength(
    f=380.0,
    fv=215.0,
    fce=470.0,
)

# Q460钢（厚度或直径 63~100mm）
STEEL_Q460_T100 = SteelDesignStrength(
    f=370.0,
    fv=210.0,
    fce=470.0,
)


# ============================================================================
# 螺栓设计强度库
# 抗拉和抗剪强度：采用架空输电线路杆塔结构设计技术规程（DL/T规程）
# 承压强度：采用GB 50017-2017《钢结构设计标准》
# ============================================================================

# C级粗制螺栓（4.8级）
# Q235钢构件
BOLT_C_48_Q235 = BoltDesignStrength(
    ftb=200.0,   # 抗拉强度设计值（DL/T规程）
    fvb=170.0,   # 抗剪强度设计值（DL/T规程）
    fcb=305.0,   # 承压强度设计值（GB 50017-2017）
)

# Q355钢构件
BOLT_C_48_Q355 = BoltDesignStrength(
    ftb=200.0,
    fvb=170.0,
    fcb=385.0,   # 承压强度设计值（GB 50017-2017）
)

# Q390钢构件
BOLT_C_48_Q390 = BoltDesignStrength(
    ftb=200.0,
    fvb=170.0,
    fcb=400.0,   # 承压强度设计值（GB 50017-2017）
)

# Q420钢构件
BOLT_C_48_Q420 = BoltDesignStrength(
    ftb=200.0,
    fvb=170.0,
    fcb=425.0,   # 承压强度设计值（GB 50017-2017）
)

# C级粗制螺栓（6.8级）
# Q235钢构件
BOLT_C_68_Q235 = BoltDesignStrength(
    ftb=300.0,   # 抗拉强度设计值（DL/T规程）
    fvb=240.0,   # 抗剪强度设计值（DL/T规程）
    fcb=305.0,   # 承压强度设计值（GB 50017-2017）
)

# Q355钢构件
BOLT_C_68_Q355 = BoltDesignStrength(
    ftb=300.0,
    fvb=240.0,
    fcb=385.0,   # 承压强度设计值（GB 50017-2017）
)

# Q390钢构件
BOLT_C_68_Q390 = BoltDesignStrength(
    ftb=300.0,
    fvb=240.0,
    fcb=400.0,   # 承压强度设计值（GB 50017-2017）
)

# Q420钢构件
BOLT_C_68_Q420 = BoltDesignStrength(
    ftb=300.0,
    fvb=240.0,
    fcb=425.0,   # 承压强度设计值（GB 50017-2017）
)

# C级粗制螺栓（8.8级）
# Q235钢构件
BOLT_C_88_Q235 = BoltDesignStrength(
    ftb=400.0,   # 抗拉强度设计值（DL/T规程）
    fvb=300.0,   # 抗剪强度设计值（DL/T规程）
    fcb=305.0,   # 承压强度设计值（GB 50017-2017）
)

# Q355钢构件
BOLT_C_88_Q355 = BoltDesignStrength(
    ftb=400.0,
    fvb=300.0,
    fcb=385.0,   # 承压强度设计值（GB 50017-2017）
)

# Q390钢构件
BOLT_C_88_Q390 = BoltDesignStrength(
    ftb=400.0,
    fvb=300.0,
    fcb=400.0,   # 承压强度设计值（GB 50017-2017）
)

# Q420钢构件
BOLT_C_88_Q420 = BoltDesignStrength(
    ftb=400.0,
    fvb=300.0,
    fcb=425.0,   # 承压强度设计值（GB 50017-2017）
)

# C级粗制螺栓（10.9级）
# Q235钢构件
BOLT_C_109_Q235 = BoltDesignStrength(
    ftb=500.0,   # 抗拉强度设计值（DL/T规程）
    fvb=380.0,   # 抗剪强度设计值（DL/T规程）
    fcb=305.0,   # 承压强度设计值（GB 50017-2017）
)

# Q355钢构件
BOLT_C_109_Q355 = BoltDesignStrength(
    ftb=500.0,
    fvb=380.0,
    fcb=385.0,   # 承压强度设计值（GB 50017-2017）
)

# Q390钢构件
BOLT_C_109_Q390 = BoltDesignStrength(
    ftb=500.0,
    fvb=380.0,
    fcb=400.0,   # 承压强度设计值（GB 50017-2017）
)

# Q420钢构件
BOLT_C_109_Q420 = BoltDesignStrength(
    ftb=500.0,
    fvb=380.0,
    fcb=425.0,   # 承压强度设计值（GB 50017-2017）
)

# ============================================================================
# 精制螺栓（A、B级螺栓）- GB 50017-2017 表4.4.6
# A级：d≤24mm 且 L≤10d 或 L≤150mm（取较小值）
# B级：d>24mm 且 L>10d 或 L>150mm（取较小值）
# ============================================================================

# A、B级螺栓（5.6级）
# Q235钢构件
BOLT_AB_56_Q235 = BoltDesignStrength(
    ftb=210.0,   # 抗拉强度设计值（GB 50017-2017 表4.4.6）
    fvb=190.0,   # 抗剪强度设计值（GB 50017-2017 表4.4.6）
    fcb=305.0,   # 承压强度设计值（GB 50017-2017，沿用C级螺栓承压值）
)

# Q355钢构件
BOLT_AB_56_Q355 = BoltDesignStrength(
    ftb=210.0,
    fvb=190.0,
    fcb=385.0,   # 承压强度设计值（GB 50017-2017）
)

# Q390钢构件
BOLT_AB_56_Q390 = BoltDesignStrength(
    ftb=210.0,
    fvb=190.0,
    fcb=400.0,   # 承压强度设计值（GB 50017-2017）
)

# Q420钢构件
BOLT_AB_56_Q420 = BoltDesignStrength(
    ftb=210.0,
    fvb=190.0,
    fcb=425.0,   # 承压强度设计值（GB 50017-2017）
)

# A、B级螺栓（8.8级）
# Q235钢构件
BOLT_AB_88_Q235 = BoltDesignStrength(
    ftb=400.0,   # 抗拉强度设计值（GB 50017-2017 表4.4.6）
    fvb=320.0,   # 抗剪强度设计值（GB 50017-2017 表4.4.6）
    fcb=305.0,   # 承压强度设计值（GB 50017-2017）
)

# Q355钢构件
BOLT_AB_88_Q355 = BoltDesignStrength(
    ftb=400.0,
    fvb=320.0,
    fcb=385.0,   # 承压强度设计值（GB 50017-2017）
)

# Q390钢构件
BOLT_AB_88_Q390 = BoltDesignStrength(
    ftb=400.0,
    fvb=320.0,
    fcb=400.0,   # 承压强度设计值（GB 50017-2017）
)

# Q420钢构件
BOLT_AB_88_Q420 = BoltDesignStrength(
    ftb=400.0,
    fvb=320.0,
    fcb=425.0,   # 承压强度设计值（GB 50017-2017）
)

# 为了向后兼容，保留旧的A级、B级命名（默认使用5.6级）
BOLT_A_Q235 = BOLT_AB_56_Q235
BOLT_B_Q235 = BOLT_AB_56_Q235
BOLT_A_Q355 = BOLT_AB_56_Q355
BOLT_B_Q355 = BOLT_AB_56_Q355
BOLT_A_Q390 = BOLT_AB_56_Q390
BOLT_B_Q390 = BOLT_AB_56_Q390
BOLT_A_Q420 = BOLT_AB_56_Q420
BOLT_B_Q420 = BOLT_AB_56_Q420

# 为了向后兼容，保留旧的C级螺栓命名（默认使用6.8级）
BOLT_C_Q235 = BOLT_C_68_Q235
BOLT_C_Q355 = BOLT_C_68_Q355
BOLT_C_Q390 = BOLT_C_68_Q390
BOLT_C_Q420 = BOLT_C_68_Q420


# ============================================================================
# 地脚螺栓 - 续表4.4.2（外径≥16mm）
# 抗拉 ft 按表取值；表中未给出抗剪、螺杆承压，抗剪取 0，承压沿用构件钢材
# ============================================================================

# 地脚螺栓 4.6级 - ft = 160 MPa
BOLT_ANCHOR_46_Q235 = BoltDesignStrength(ftb=160.0, fvb=0.0, fcb=305.0)
BOLT_ANCHOR_46_Q355 = BoltDesignStrength(ftb=160.0, fvb=0.0, fcb=385.0)
BOLT_ANCHOR_46_Q390 = BoltDesignStrength(ftb=160.0, fvb=0.0, fcb=400.0)
BOLT_ANCHOR_46_Q420 = BoltDesignStrength(ftb=160.0, fvb=0.0, fcb=425.0)

# 地脚螺栓 5.6级 - ft = 200 MPa
BOLT_ANCHOR_56_Q235 = BoltDesignStrength(ftb=200.0, fvb=0.0, fcb=305.0)
BOLT_ANCHOR_56_Q355 = BoltDesignStrength(ftb=200.0, fvb=0.0, fcb=385.0)
BOLT_ANCHOR_56_Q390 = BoltDesignStrength(ftb=200.0, fvb=0.0, fcb=400.0)
BOLT_ANCHOR_56_Q420 = BoltDesignStrength(ftb=200.0, fvb=0.0, fcb=425.0)

# 地脚螺栓 8.8级 - ft = 310 MPa
BOLT_ANCHOR_88_Q235 = BoltDesignStrength(ftb=310.0, fvb=0.0, fcb=305.0)
BOLT_ANCHOR_88_Q355 = BoltDesignStrength(ftb=310.0, fvb=0.0, fcb=385.0)
BOLT_ANCHOR_88_Q390 = BoltDesignStrength(ftb=310.0, fvb=0.0, fcb=400.0)
BOLT_ANCHOR_88_Q420 = BoltDesignStrength(ftb=310.0, fvb=0.0, fcb=425.0)


# ============================================================================
# 高强度螺栓（承压型连接）- GB 50017-2017 表11.4.1-1, 11.4.1-2
# 注意：与C级粗制螺栓的8.8级、10.9级不同，这是用于承压型连接的高强螺栓
# ============================================================================

# 高强度螺栓（8.8级）- 承压型连接
# Q235钢构件
BOLT_HS_88_Q235 = BoltDesignStrength(
    ftb=400.0,   # 抗拉强度设计值（GB 50017-2017）
    fvb=250.0,   # 抗剪强度设计值（GB 50017-2017）
    fcb=305.0,   # 承压强度设计值（Q235构件）
)

# Q355钢构件
BOLT_HS_88_Q355 = BoltDesignStrength(
    ftb=400.0,
    fvb=250.0,
    fcb=385.0,   # 承压强度设计值（Q355构件）
)

# Q390钢构件
BOLT_HS_88_Q390 = BoltDesignStrength(
    ftb=400.0,
    fvb=250.0,
    fcb=400.0,   # 承压强度设计值（Q390构件）
)

# Q420钢构件
BOLT_HS_88_Q420 = BoltDesignStrength(
    ftb=400.0,
    fvb=250.0,
    fcb=425.0,   # 承压强度设计值（Q420构件）
)

# 高强度螺栓（10.9级）- 承压型连接
# Q235钢构件
BOLT_HS_109_Q235 = BoltDesignStrength(
    ftb=500.0,   # 抗拉强度设计值（GB 50017-2017）
    fvb=310.0,   # 抗剪强度设计值（GB 50017-2017）
    fcb=305.0,   # 承压强度设计值（Q235构件）
)

# Q355钢构件
BOLT_HS_109_Q355 = BoltDesignStrength(
    ftb=500.0,
    fvb=310.0,
    fcb=385.0,   # 承压强度设计值（Q355构件）
)

# Q390钢构件
BOLT_HS_109_Q390 = BoltDesignStrength(
    ftb=500.0,
    fvb=310.0,
    fcb=400.0,   # 承压强度设计值（Q390构件）
)

# Q420钢构件
BOLT_HS_109_Q420 = BoltDesignStrength(
    ftb=500.0,
    fvb=310.0,
    fcb=425.0,   # 承压强度设计值（Q420构件）
)

# 高强度螺栓（12.9级）- 承压型连接
# Q235钢构件
BOLT_HS_129_Q235 = BoltDesignStrength(
    ftb=600.0,   # 抗拉强度设计值（GB 50017-2017）
    fvb=375.0,   # 抗剪强度设计值（GB 50017-2017）
    fcb=305.0,   # 承压强度设计值（Q235构件）
)

# Q355钢构件
BOLT_HS_129_Q355 = BoltDesignStrength(
    ftb=600.0,
    fvb=375.0,
    fcb=385.0,   # 承压强度设计值（Q355构件）
)

# Q390钢构件
BOLT_HS_129_Q390 = BoltDesignStrength(
    ftb=600.0,
    fvb=375.0,
    fcb=400.0,   # 承压强度设计值（Q390构件）
)

# Q420钢构件
BOLT_HS_129_Q420 = BoltDesignStrength(
    ftb=600.0,
    fvb=375.0,
    fcb=425.0,   # 承压强度设计值（Q420构件）
)

# 为了向后兼容，保留旧的命名（默认指向高强螺栓）
BOLT_129_Q235 = BOLT_HS_129_Q235
BOLT_129_Q355 = BOLT_HS_129_Q355
BOLT_129_Q390 = BOLT_HS_129_Q390
BOLT_129_Q420 = BOLT_HS_129_Q420


# ============================================================================
# 材料库查询函数
# ============================================================================

def get_steel_design_strength(grade: str, thickness: float = 16.0) -> SteelDesignStrength:
    """
    根据钢材牌号和厚度获取设计强度
    
    Args:
        grade: 钢材牌号，如 'Q235', 'Q355' 等
        thickness: 构件厚度或直径 (mm)，默认16mm
    
    Returns:
        SteelDesignStrength对象
    
    Examples:
        >>> strength = get_steel_design_strength('Q235', 20.0)
        >>> print(strength.f)  # 205.0
    """
    # 提取钢材等级（去除后缀字母）
    base_grade = grade.upper().rstrip('ABCDEFGH')
    if base_grade == 'Q345':
        base_grade = 'Q355'  # 兼容旧牌号
    
    if base_grade == 'Q235':
        if thickness <= 16:
            return STEEL_Q235_T16
        elif thickness <= 40:
            return STEEL_Q235_T40
        elif thickness <= 60:
            return STEEL_Q235_T60
        else:
            return STEEL_Q235_T100
    elif base_grade == 'Q355':
        if thickness <= 16:
            return STEEL_Q355_T16
        elif thickness <= 40:
            return STEEL_Q355_T40
        elif thickness <= 63:
            return STEEL_Q355_T63
        else:
            return STEEL_Q355_T100
    elif base_grade == 'Q390':
        if thickness <= 16:
            return STEEL_Q390_T16
        elif thickness <= 40:
            return STEEL_Q390_T40
        elif thickness <= 63:
            return STEEL_Q390_T63
        else:
            return STEEL_Q390_T100
    elif base_grade == 'Q420':
        if thickness <= 16:
            return STEEL_Q420_T16
        elif thickness <= 40:
            return STEEL_Q420_T40
        elif thickness <= 63:
            return STEEL_Q420_T63
        else:
            return STEEL_Q420_T100
    elif base_grade == 'Q460':
        if thickness <= 16:
            return STEEL_Q460_T16
        elif thickness <= 40:
            return STEEL_Q460_T40
        elif thickness <= 63:
            return STEEL_Q460_T63
        else:
            return STEEL_Q460_T100
    else:
        raise ValueError(f"不支持的钢材牌号: {grade}")


def get_weld_f_w(grade: str) -> Optional[float]:
    """
    根据钢材牌号获取对接焊缝抗拉/抗剪强度设计值 f_w (MPa)。

    取值：Q235 -> 415；Q355、Q390 -> 480；Q420、Q460 -> 540。
    材料表中若有 Q355GJ 类别则取 480，无则忽略；当前材料表无 Q355GJ，故未单独列出。

    Args:
        grade: 钢材牌号，如 'Q235', 'Q355'

    Returns:
        对接焊缝强度设计值 (MPa)，不支持的牌号返回 None（调用方可跳过加劲板焊缝验算或使用 problem.weld_f_w 覆盖）。
    """
    base_grade = grade.upper().rstrip('ABCDEFGH')
    if base_grade == 'Q235':
        return 415.0
    if base_grade == 'Q355' or base_grade == 'Q390':
        return 480.0
    if base_grade == 'Q420' or base_grade == 'Q460':
        return 540.0
    return None


def get_bolt_design_strength(bolt_grade: str, steel_grade: str = 'Q235', is_high_strength: bool = False) -> BoltDesignStrength:
    """
    根据螺栓等级和构件钢材等级获取螺栓设计强度
    
    Args:
        bolt_grade: 螺栓等级，支持以下格式：
            - C级螺栓：'C级', 'C', '普通螺栓', '4.8级', '6.8级', 'C-8.8级', 'C-10.9级'
            - A/B级螺栓：'A级', 'B级'
            - 高强螺栓：'高强-8.8级', '高强-10.9级', '高强-12.9级' 或设置 is_high_strength=True
        steel_grade: 构件钢材牌号，如 'Q235', 'Q355' 等
        is_high_strength: 是否为高强螺栓（承压型连接），默认False
            - False: 8.8级/10.9级指向C级粗制螺栓（DL/T规程数值）
            - True: 8.8级/10.9级指向高强螺栓（GB 50017-2017数值）
    
    Returns:
        BoltDesignStrength对象
    
    Examples:
        >>> # C级粗制螺栓（DL/T规程）
        >>> strength = get_bolt_design_strength('8.8级', 'Q355')
        >>> print(strength.fvb)  # 300.0 (DL/T规程)
        
        >>> # 高强螺栓（GB规范）
        >>> strength = get_bolt_design_strength('高强-8.8级', 'Q355')
        >>> print(strength.fvb)  # 250.0 (GB 50017-2017)
        
        >>> # 或使用参数指定
        >>> strength = get_bolt_design_strength('8.8级', 'Q355', is_high_strength=True)
        >>> print(strength.fvb)  # 250.0 (GB 50017-2017)
    """
    base_steel = steel_grade.upper().rstrip('ABCDEFGH')
    if base_steel == 'Q345':
        base_steel = 'Q355'  # 兼容旧牌号
    
    # 检查是否明确指定为高强螺栓
    if bolt_grade.startswith('高强-') or bolt_grade.startswith('HS-'):
        is_high_strength = True
        # 去掉前缀
        bolt_grade = bolt_grade.replace('高强-', '').replace('HS-', '')

    # 地脚螺栓 - 续表4.4.2（抗拉 ft：4.6级160、5.6级200、8.8级310 MPa）
    if bolt_grade in ['地脚-4.6级', '地脚4.6级', '地脚-4.6', '地脚4.6']:
        if base_steel == 'Q235':
            return BOLT_ANCHOR_46_Q235
        elif base_steel == 'Q355':
            return BOLT_ANCHOR_46_Q355
        elif base_steel == 'Q390':
            return BOLT_ANCHOR_46_Q390
        elif base_steel == 'Q420':
            return BOLT_ANCHOR_46_Q420
        else:
            return BOLT_ANCHOR_46_Q235
    if bolt_grade in ['地脚-5.6级', '地脚5.6级', '地脚-5.6', '地脚5.6']:
        if base_steel == 'Q235':
            return BOLT_ANCHOR_56_Q235
        elif base_steel == 'Q355':
            return BOLT_ANCHOR_56_Q355
        elif base_steel == 'Q390':
            return BOLT_ANCHOR_56_Q390
        elif base_steel == 'Q420':
            return BOLT_ANCHOR_56_Q420
        else:
            return BOLT_ANCHOR_56_Q235
    if bolt_grade in ['地脚-8.8级', '地脚8.8级', '地脚-8.8', '地脚8.8']:
        if base_steel == 'Q235':
            return BOLT_ANCHOR_88_Q235
        elif base_steel == 'Q355':
            return BOLT_ANCHOR_88_Q355
        elif base_steel == 'Q390':
            return BOLT_ANCHOR_88_Q390
        elif base_steel == 'Q420':
            return BOLT_ANCHOR_88_Q420
        else:
            return BOLT_ANCHOR_88_Q235

    # C级螺栓 - 默认6.8级
    if bolt_grade in ['C级', 'C', '普通螺栓']:
        if base_steel == 'Q235':
            return BOLT_C_Q235
        elif base_steel == 'Q355':
            return BOLT_C_Q355
        elif base_steel == 'Q390':
            return BOLT_C_Q390
        elif base_steel == 'Q420':
            return BOLT_C_Q420
        else:
            return BOLT_C_Q235  # 默认Q235
    
    # C级螺栓 - 4.8级
    elif bolt_grade in ['4.8级', '4.8', 'C-4.8级', 'C4.8']:
        if base_steel == 'Q235':
            return BOLT_C_48_Q235
        elif base_steel == 'Q355':
            return BOLT_C_48_Q355
        elif base_steel == 'Q390':
            return BOLT_C_48_Q390
        elif base_steel == 'Q420':
            return BOLT_C_48_Q420
        else:
            return BOLT_C_48_Q235  # 默认Q235
    
    # C级螺栓 - 6.8级
    elif bolt_grade in ['6.8级', '6.8', 'C-6.8级', 'C6.8']:
        if base_steel == 'Q235':
            return BOLT_C_68_Q235
        elif base_steel == 'Q355':
            return BOLT_C_68_Q355
        elif base_steel == 'Q390':
            return BOLT_C_68_Q390
        elif base_steel == 'Q420':
            return BOLT_C_68_Q420
        else:
            return BOLT_C_68_Q235  # 默认Q235
    
    # 8.8级 - 根据is_high_strength区分C级粗制螺栓和高强螺栓
    elif bolt_grade in ['8.8级', '8.8', 'C-8.8级', 'C8.8', '8.8S']:
        if is_high_strength:
            # 高强螺栓（承压型连接，GB 50017-2017）
            if base_steel == 'Q235':
                return BOLT_HS_88_Q235
            elif base_steel == 'Q355':
                return BOLT_HS_88_Q355
            elif base_steel == 'Q390':
                return BOLT_HS_88_Q390
            elif base_steel == 'Q420':
                return BOLT_HS_88_Q420
            else:
                return BOLT_HS_88_Q235  # 默认Q235
        else:
            # C级粗制螺栓（DL/T规程）
            if base_steel == 'Q235':
                return BOLT_C_88_Q235
            elif base_steel == 'Q355':
                return BOLT_C_88_Q355
            elif base_steel == 'Q390':
                return BOLT_C_88_Q390
            elif base_steel == 'Q420':
                return BOLT_C_88_Q420
            else:
                return BOLT_C_88_Q235  # 默认Q235
    
    # 10.9级 - 根据is_high_strength区分C级粗制螺栓和高强螺栓
    elif bolt_grade in ['10.9级', '10.9', 'C-10.9级', 'C10.9', '10.9S']:
        if is_high_strength:
            # 高强螺栓（承压型连接，GB 50017-2017）
            if base_steel == 'Q235':
                return BOLT_HS_109_Q235
            elif base_steel == 'Q355':
                return BOLT_HS_109_Q355
            elif base_steel == 'Q390':
                return BOLT_HS_109_Q390
            elif base_steel == 'Q420':
                return BOLT_HS_109_Q420
            else:
                return BOLT_HS_109_Q235  # 默认Q235
        else:
            # C级粗制螺栓（DL/T规程）
            if base_steel == 'Q235':
                return BOLT_C_109_Q235
            elif base_steel == 'Q355':
                return BOLT_C_109_Q355
            elif base_steel == 'Q390':
                return BOLT_C_109_Q390
            elif base_steel == 'Q420':
                return BOLT_C_109_Q420
            else:
                return BOLT_C_109_Q235  # 默认Q235
    
    # A级精制螺栓 - 5.6级（默认）
    elif bolt_grade in ['A级', 'A', '精制螺栓A级', 'A-5.6级', 'A5.6']:
        if base_steel == 'Q235':
            return BOLT_A_Q235
        elif base_steel == 'Q355':
            return BOLT_A_Q355
        elif base_steel == 'Q390':
            return BOLT_A_Q390
        elif base_steel == 'Q420':
            return BOLT_A_Q420
        else:
            return BOLT_A_Q235  # 默认Q235
    
    # A级精制螺栓 - 8.8级
    elif bolt_grade in ['A-8.8级', 'A8.8', 'AB-8.8级', 'AB8.8']:
        if base_steel == 'Q235':
            return BOLT_AB_88_Q235
        elif base_steel == 'Q355':
            return BOLT_AB_88_Q355
        elif base_steel == 'Q390':
            return BOLT_AB_88_Q390
        elif base_steel == 'Q420':
            return BOLT_AB_88_Q420
        else:
            return BOLT_AB_88_Q235  # 默认Q235
    
    # B级精制螺栓 - 5.6级（默认）
    elif bolt_grade in ['B级', 'B', '精制螺栓B级', 'B-5.6级', 'B5.6']:
        if base_steel == 'Q235':
            return BOLT_B_Q235
        elif base_steel == 'Q355':
            return BOLT_B_Q355
        elif base_steel == 'Q390':
            return BOLT_B_Q390
        elif base_steel == 'Q420':
            return BOLT_B_Q420
        else:
            return BOLT_B_Q235  # 默认Q235
    
    # B级精制螺栓 - 8.8级
    elif bolt_grade in ['B-8.8级', 'B8.8']:
        if base_steel == 'Q235':
            return BOLT_AB_88_Q235
        elif base_steel == 'Q355':
            return BOLT_AB_88_Q355
        elif base_steel == 'Q390':
            return BOLT_AB_88_Q390
        elif base_steel == 'Q420':
            return BOLT_AB_88_Q420
        else:
            return BOLT_AB_88_Q235  # 默认Q235
    
    # 5.6级 - AB级精制螺栓
    elif bolt_grade in ['5.6级', '5.6']:
        if base_steel == 'Q235':
            return BOLT_AB_56_Q235
        elif base_steel == 'Q355':
            return BOLT_AB_56_Q355
        elif base_steel == 'Q390':
            return BOLT_AB_56_Q390
        elif base_steel == 'Q420':
            return BOLT_AB_56_Q420
        else:
            return BOLT_AB_56_Q235  # 默认Q235
    
    # 高强度螺栓 - 12.9级（只有高强螺栓版本）
    elif bolt_grade in ['12.9级', '12.9', '12.9S']:
        if base_steel == 'Q235':
            return BOLT_HS_129_Q235
        elif base_steel == 'Q355':
            return BOLT_HS_129_Q355
        elif base_steel == 'Q390':
            return BOLT_HS_129_Q390
        elif base_steel == 'Q420':
            return BOLT_HS_129_Q420
        else:
            return BOLT_HS_129_Q235  # 默认Q235
    
    else:
        raise ValueError(f"不支持的螺栓等级: {bolt_grade}")


# ============================================================================
# 材料库字典（便于快速查询）
# ============================================================================

STEEL_LIBRARY: Dict[str, Dict[str, SteelDesignStrength]] = {
    'Q235': {
        'T16': STEEL_Q235_T16,
        'T40': STEEL_Q235_T40,
        'T60': STEEL_Q235_T60,
        'T100': STEEL_Q235_T100,
    },
    'Q355': {
        'T16': STEEL_Q355_T16,
        'T40': STEEL_Q355_T40,
        'T63': STEEL_Q355_T63,
        'T100': STEEL_Q355_T100,
    },
    'Q390': {
        'T16': STEEL_Q390_T16,
        'T40': STEEL_Q390_T40,
        'T63': STEEL_Q390_T63,
        'T100': STEEL_Q390_T100,
    },
    'Q420': {
        'T16': STEEL_Q420_T16,
        'T40': STEEL_Q420_T40,
        'T63': STEEL_Q420_T63,
        'T100': STEEL_Q420_T100,
    },
    'Q460': {
        'T16': STEEL_Q460_T16,
        'T40': STEEL_Q460_T40,
        'T63': STEEL_Q460_T63,
        'T100': STEEL_Q460_T100,
    },
}

BOLT_LIBRARY: Dict[str, Dict[str, BoltDesignStrength]] = {
    # C级粗制螺栓（采用架空线路规范抗拉抗剪值 + 钢结构规范承压值）
    'C-4.8级': {
        'Q235': BOLT_C_48_Q235,
        'Q355': BOLT_C_48_Q355,
        'Q390': BOLT_C_48_Q390,
        'Q420': BOLT_C_48_Q420,
    },
    'C-6.8级': {
        'Q235': BOLT_C_68_Q235,
        'Q355': BOLT_C_68_Q355,
        'Q390': BOLT_C_68_Q390,
        'Q420': BOLT_C_68_Q420,
    },
    'C-8.8级': {
        'Q235': BOLT_C_88_Q235,
        'Q355': BOLT_C_88_Q355,
        'Q390': BOLT_C_88_Q390,
        'Q420': BOLT_C_88_Q420,
    },
    'C-10.9级': {
        'Q235': BOLT_C_109_Q235,
        'Q355': BOLT_C_109_Q355,
        'Q390': BOLT_C_109_Q390,
        'Q420': BOLT_C_109_Q420,
    },
    # C级默认（6.8级）
    'C级': {
        'Q235': BOLT_C_Q235,
        'Q355': BOLT_C_Q355,
        'Q390': BOLT_C_Q390,
        'Q420': BOLT_C_Q420,
    },
    # A/B级精制螺栓（GB 50017-2017 表4.4.6）
    'AB-5.6级': {
        'Q235': BOLT_AB_56_Q235,
        'Q355': BOLT_AB_56_Q355,
        'Q390': BOLT_AB_56_Q390,
        'Q420': BOLT_AB_56_Q420,
    },
    'AB-8.8级': {
        'Q235': BOLT_AB_88_Q235,
        'Q355': BOLT_AB_88_Q355,
        'Q390': BOLT_AB_88_Q390,
        'Q420': BOLT_AB_88_Q420,
    },
    # A级默认（5.6级）
    'A级': {
        'Q235': BOLT_A_Q235,
        'Q355': BOLT_A_Q355,
        'Q390': BOLT_A_Q390,
        'Q420': BOLT_A_Q420,
    },
    # B级默认（5.6级）
    'B级': {
        'Q235': BOLT_B_Q235,
        'Q355': BOLT_B_Q355,
        'Q390': BOLT_B_Q390,
        'Q420': BOLT_B_Q420,
    },
    # 高强螺栓（承压型连接，GB 50017-2017）
    '高强-8.8级': {
        'Q235': BOLT_HS_88_Q235,
        'Q355': BOLT_HS_88_Q355,
        'Q390': BOLT_HS_88_Q390,
        'Q420': BOLT_HS_88_Q420,
    },
    '高强-10.9级': {
        'Q235': BOLT_HS_109_Q235,
        'Q355': BOLT_HS_109_Q355,
        'Q390': BOLT_HS_109_Q390,
        'Q420': BOLT_HS_109_Q420,
    },
    '高强-12.9级': {
        'Q235': BOLT_HS_129_Q235,
        'Q355': BOLT_HS_129_Q355,
        'Q390': BOLT_HS_129_Q390,
        'Q420': BOLT_HS_129_Q420,
    },
}
