"""常量定义模块"""

import numpy as np

# 材料属性常量（示例数据，实际应使用标准材料库）
# 钢材弹性模量 (MPa)
STEEL_E_MODULUS = 2.06e5  # 206 GPa

# 钢材泊松比
STEEL_POISSON_RATIO = 0.3

# 螺栓材料属性
BOLT_E_MODULUS = 2.06e5  # MPa
BOLT_YIELD_STRENGTH = 640  # MPa (8.8级螺栓)

# 安全系数
SAFETY_FACTOR_BOLT = 1.5  # 螺栓安全系数
SAFETY_FACTOR_FLANGE = 1.5  # 法兰安全系数
SAFETY_FACTOR_SEALING = 2.0  # 密封安全系数

# 密封垫片参数（示例）
GASKET_M = 2.0  # 垫片系数
GASKET_Y = 10.0  # 垫片比压力 (MPa)

# 许用应力（示例，实际应根据材料牌号查表）
ALLOWABLE_STRESS_STEEL = 170  # MPa (Q235)
ALLOWABLE_STRESS_BOLT = 400  # MPa

# 设计压力范围（MPa）
MIN_DESIGN_PRESSURE = 0.1
MAX_DESIGN_PRESSURE = 10.0

# 温度系数（示例）
TEMPERATURE_FACTOR = 1.0  # 常温下为1.0

# 圆周率
PI = np.pi
