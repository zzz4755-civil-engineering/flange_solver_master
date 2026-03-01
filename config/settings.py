"""配置文件"""

# 默认材料属性
DEFAULT_MATERIALS = {
    'Q235': {
        'yield_strength': 235.0,  # MPa
        'tensile_strength': 375.0,  # MPa
        'allowable_stress': 170.0,  # MPa
    },
    'Q355': {
        'yield_strength': 355.0,  # MPa（GB/T 1591-2018）
        'tensile_strength': 470.0,  # MPa
        'allowable_stress': 250.0,  # MPa
    },
}

# 默认螺栓材料属性
DEFAULT_BOLT_MATERIALS = {
    '8.8级': {
        'yield_strength': 640.0,  # MPa
        'tensile_strength': 800.0,  # MPa
    },
    '10.9级': {
        'yield_strength': 900.0,  # MPa
        'tensile_strength': 1000.0,  # MPa
    },
}

# 默认垫片材料属性
DEFAULT_GASKET_MATERIALS = {
    '石棉橡胶板': {
        'm_factor': 2.0,
        'y_factor': 10.0,  # MPa
    },
    '金属缠绕垫': {
        'm_factor': 3.0,
        'y_factor': 69.0,  # MPa
    },
}
