# 螺栓螺距和应力截面积数据补充说明

## 更新概述

根据GB/T 193-2003标准，为螺栓规格库补充了**螺距（pitch）**、**有效直径（effective_diameter）**和**应力截面积（stress_area）**数据，用于精确计算螺栓抗拉承载力。

## 数据来源

- **标准依据**：GB/T 193-2003《普通螺纹 直径与螺距系列》
- **螺纹类型**：粗牙螺纹（常用于结构连接）
- **适用范围**：M3 - M60 全系列标准螺栓

## 计算公式

### 1. 有效直径（应力截面直径）
```
d₃ = d - 0.9382 × p
```
其中：
- `d₃`：有效直径（mm）
- `d`：螺栓公称直径（mm）
- `p`：螺距（mm）
- `0.9382`：粗牙螺纹系数

### 2. 应力截面积
```
As = π/4 × d₃²
```
其中：
- `As`：应力截面积（mm²）
- `d₃`：有效直径（mm）

### 3. 螺栓抗拉承载力
```
Nf = ftb × As
```
其中：
- `Nf`：螺栓抗拉设计承载力（N）
- `ftb`：螺栓抗拉强度设计值（MPa）
- `As`：应力截面积（mm²）

## 常用规格数据示例

| 规格 | 公称直径 d (mm) | 螺距 p (mm) | 有效直径 d₃ (mm) | 应力截面积 As (mm²) |
|------|----------------|-------------|------------------|---------------------|
| M12  | 12.0           | 1.75        | 10.358           | 84.27               |
| M16  | 16.0           | 2.00        | 14.124           | 156.67              |
| M20  | 20.0           | 2.50        | 17.654           | 244.79              |
| M24  | 24.0           | 3.00        | 21.185           | 352.50              |
| M27  | 27.0           | 3.00        | 24.185           | 459.41              |
| M30  | 30.0           | 3.50        | 26.716           | 560.59              |

## 代码更新

### 1. 数据结构扩展

在 `utils/bolt_specs.py` 中的 `BoltSpecification` 数据类新增字段：

```python
@dataclass
class BoltSpecification:
    # ... 原有字段 ...
    pitch: Optional[float] = None                    # 螺距 (mm)
    effective_diameter: Optional[float] = None       # 有效直径 (mm)
    stress_area: Optional[float] = None              # 应力截面积 (mm²)
```

### 2. 新增查询函数

```python
# 获取螺距
pitch = get_bolt_pitch(bolt_diameter=20.0)  # 返回 2.5

# 获取有效直径
d_eff = get_bolt_effective_diameter(bolt_diameter=20.0)  # 返回 17.654

# 获取应力截面积
As = get_bolt_stress_area(bolt_diameter=20.0)  # 返回 244.79
```

### 3. 计算辅助函数

```python
def _calculate_effective_diameter(bolt_diameter: float, pitch: float) -> float:
    """计算有效直径：d₃ = d - 0.9382 × p"""
    return bolt_diameter - 0.9382 * pitch

def _calculate_stress_area(effective_diameter: float) -> float:
    """计算应力截面积：As = π/4 × d₃²"""
    import math
    return math.pi * (effective_diameter ** 2) / 4.0
```

## 与旧方法的对比

### 旧方法（占位实现）
```python
d_eff = bolt_diameter * 0.85  # 简化系数
```

### 新方法（精确计算）
```python
d_eff = bolt_diameter - 0.9382 * pitch  # 基于标准螺距
```

### 差异分析

| 规格 | 旧方法 d_eff (mm) | 新方法 d₃ (mm) | 差异 (mm) | 差异率 |
|------|-------------------|----------------|-----------|--------|
| M12  | 10.200            | 10.358         | +0.158    | +1.55% |
| M16  | 13.600            | 14.124         | +0.524    | +3.85% |
| M20  | 17.000            | 17.654         | +0.654    | +3.85% |
| M24  | 20.400            | 21.185         | +0.785    | +3.85% |
| M27  | 22.950            | 24.185         | +1.235    | +5.38% |
| M30  | 25.500            | 26.716         | +1.216    | +4.77% |

**结论**：新方法计算的有效直径普遍大于旧方法，差异率在1.5%-5.4%之间。

## 对承载力计算的影响

以8.8级螺栓（ftb = 400 MPa）为例：

| 规格 | 应力截面积 As (mm²) | 承载力（旧）(kN) | 承载力（新）(kN) | 差异 (kN) |
|------|---------------------|------------------|------------------|-----------|
| M12  | 84.27               | 32.69            | 33.71            | +1.02     |
| M16  | 156.67              | 58.11            | 62.67            | +4.56     |
| M20  | 244.79              | 90.79            | 97.92            | +7.13     |
| M24  | 352.50              | 130.74           | 141.00           | +10.26    |
| M27  | 459.41              | 165.47           | 183.76           | +18.29    |
| M30  | 560.59              | 204.28           | 224.23           | +19.95    |

**结论**：使用精确的应力截面积计算，螺栓承载力普遍提高3%-11%，对大直径螺栓影响更显著。

## 使用示例

### 在强度计算中使用

修改 `core/ga/bolt_strength.py` 中的 `calculate_bolt_tensile_capacity_placeholder()` 函数：

```python
def calculate_bolt_tensile_capacity(
    bolt_diameter: float,
    material_helper: MaterialHelper
) -> float:
    """
    计算螺栓抗拉设计承载力 N_f^b（精确实现）
    
    公式：N_f^b = f_tb * A_s
    """
    from utils.bolt_specs import get_bolt_stress_area
    
    # 获取螺栓抗拉强度设计值 (MPa)
    f_tb = material_helper.get_bolt_ftb()
    
    # 获取螺栓应力截面积（从规格库查询）
    A_s = get_bolt_stress_area(bolt_diameter)
    
    if A_s is None:
        raise ValueError(f"未找到螺栓直径 {bolt_diameter}mm 的应力截面积数据")
    
    # 计算抗拉设计承载力
    N_f_b = f_tb * A_s  # N
    
    return N_f_b
```

## 后续工作

1. ✅ 已完成：补充螺距和应力截面积数据
2. ⏳ 待完成：更新 `bolt_strength.py` 中的占位函数，使用精确数据
3. ⏳ 待完成：运行完整测试，验证对优化结果的影响

## 测试验证

运行测试脚本验证数据正确性：

```bash
python test_bolt_pitch_data.py
```

测试内容包括：
- ✅ 螺距数据完整性
- ✅ 计算公式正确性
- ✅ 与旧方法的对比
- ✅ 对承载力计算的影响

## 参考标准

1. GB/T 193-2003《普通螺纹 直径与螺距系列》
2. GB/T 196-2003《普通螺纹 基本尺寸》
3. GB/T 16823.1《紧固件 扭矩-夹紧力试验》
4. GB 50017-2017《钢结构设计标准》

---

**更新日期**：2026-01-23  
**更新内容**：补充M3-M60全系列螺栓的螺距、有效直径和应力截面积数据  
**数据来源**：GB/T 193-2003标准（粗牙螺纹）
