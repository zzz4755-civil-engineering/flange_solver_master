# 螺栓承载力计算更新总结

## 更新内容

将螺栓承载力计算从**占位实现**更新为使用**精确应力截面积**（基于GB/T 193-2003螺距数据和公式法）。

---

## 一、更新的文件

### 1. `core/ga/bolt_strength.py`

**函数名变更**：
- 旧：`calculate_bolt_tensile_capacity_placeholder()` （占位实现）
- 新：`calculate_bolt_tensile_capacity()` （精确实现）
- 保留旧函数名作为别名，保持向后兼容

**实现变更**：

#### 旧实现（占位）：
```python
# 简化系数法
d_eff = bolt_diameter * 0.85  # 占位：有效直径约为公称直径的85%
A_s = math.pi * (d_eff ** 2) / 4.0  # mm²
```

#### 新实现（精确）：
```python
from utils.bolt_specs import get_bolt_stress_area

# 从螺栓规格库获取精确应力截面积
A_s = get_bolt_stress_area(bolt_diameter)  # mm²
# 基于：d_eff = d - 0.9382*p, As = π/4*d_eff²
```

**数据来源**：
- 螺距 p：GB/T 193-2003（粗牙螺纹）
- 有效直径：d_eff = d - 0.9382×p
- 应力截面积：As = π/4×d_eff²

---

## 二、精度提升

### 1. 与标准值对比

| 规格 | 公式计算 As (mm²) | 标准 As (mm²) | 误差 | 状态 |
|------|-------------------|---------------|------|------|
| M12  | 84.27             | 84.27         | -0.0006 mm² | 匹配 |
| M16  | 156.67            | 156.67        | -0.0019 mm² | 匹配 |
| M20  | 244.79            | 244.79        | +0.0040 mm² | 匹配 |
| M24  | 352.50            | 352.50        | +0.0033 mm² | 匹配 |
| M27  | 459.41            | 459.41        | -0.0042 mm² | 匹配 |
| M30  | 560.59            | 560.59        | -0.0037 mm² | 匹配 |

**结论**：公式计算值与ISO/工程手册标准值误差 < 0.01%，完全匹配。

### 2. 与旧占位方法对比

| 规格 | As(精确) (mm²) | As(旧) (mm²) | As 差异 | Nf 差异* |
|------|----------------|--------------|---------|----------|
| M12  | 84.27          | 81.71        | +3.13%  | +3.13%   |
| M16  | 156.67         | 145.27       | +7.85%  | +7.85%   |
| M20  | 244.79         | 226.98       | +7.85%  | +7.85%   |
| M24  | 352.50         | 326.85       | +7.85%  | +7.85%   |
| M27  | 459.41         | 413.67       | +11.06% | +11.06%  |
| M30  | 560.59         | 510.71       | +9.77%  | +9.77%   |

*假设 ftb = 400 MPa（8.8级螺栓）

**结论**：
- 精确方法的 As 比旧方法大 **3%-11%**
- 承载力 Nf 相应提高 **3%-11%**
- 使设计更准确，避免过度保守

---

## 三、影响范围

### 1. 直接影响

- **螺栓强度验算**：`check_bolt_strength()` 函数
- **遗传算法优化**：通过 `BoltStrengthChecker` 影响约束检查
- **所有使用螺栓承载力的计算**

### 2. 覆盖规格

- **全覆盖**：M3 - M60 所有标准螺栓规格
- **数据完整性**：24 个规格全部有精确数据

### 3. 向后兼容

- 保留 `calculate_bolt_tensile_capacity_placeholder` 作为别名
- 现有代码无需修改即可使用新实现

---

## 四、验证测试

### 测试脚本

1. **`test_bolt_capacity_simple.py`**
   - 公式对比：精确 vs 旧占位
   - 承载力影响分析
   - 与标准值对比验证

2. **运行测试**：
   ```bash
   python test_bolt_capacity_simple.py
   ```

### 测试结果

✅ **通过**：所有测试验证成功
- 精确As与标准值误差 < 0.01%
- 承载力提高3%-11%
- 所有规格数据完整

---

## 五、使用示例

### 基本用法

```python
from core.ga.bolt_strength import calculate_bolt_tensile_capacity
from core.ga.material_helper import MaterialHelper
from core.ga.problem import MaterialSpec

# 创建材料规格
material_spec = MaterialSpec(
    bolt_grade='8.8级',
    steel_grade='Q345'
)

# 创建材料辅助类
material_helper = MaterialHelper(material_spec)

# 计算M20螺栓承载力
bolt_diameter = 20.0  # mm
Nf = calculate_bolt_tensile_capacity(bolt_diameter, material_helper)

print(f"M20螺栓抗拉承载力：{Nf/1000:.2f} kN")
# 输出：M20螺栓抗拉承载力：97.92 kN（8.8级，ftb=400 MPa）
```

### 在强度验算中使用

```python
from core.ga.bolt_strength import check_bolt_strength

# 执行螺栓强度验算
is_ok, details = check_bolt_strength(problem, design_vars, material_helper)

if is_ok:
    print(f"[通过] 螺栓强度满足要求")
    print(f"  单个螺栓最大拉力：{details['N_max_b']/1000:.2f} kN")
    print(f"  螺栓抗拉承载力：{details['N_f_b']/1000:.2f} kN")
    print(f"  利用率：{details['utilization']:.3f}")
else:
    print(f"[不通过] 螺栓强度不足")
```

---

## 六、技术细节

### 1. 应力截面积计算公式

```
d_eff = d - 0.9382 × p
As = π/4 × d_eff²
```

其中：
- `d`：螺栓公称直径 (mm)
- `p`：螺距 (mm)，来自 GB/T 193-2003
- `d_eff`：有效直径/应力截面直径 (mm)
- `As`：应力截面积 (mm²)

### 2. 承载力计算公式

```
Nf = ftb × As
```

其中：
- `Nf`：螺栓抗拉设计承载力 (N)
- `ftb`：螺栓抗拉强度设计值 (MPa)
- `As`：应力截面积 (mm²)

### 3. 数据存储

所有螺栓规格数据存储在 `utils/bolt_specs.py` 中的 `BoltSpecification` 数据类：

```python
@dataclass
class BoltSpecification:
    bolt_size: str                    # 'M20'
    bolt_diameter: float              # 20.0 mm
    pitch: float                      # 2.5 mm
    effective_diameter: float         # 17.654 mm
    stress_area: float                # 244.79 mm²
    # ... 其他字段
```

---

## 七、后续工作

### 已完成 ✅

1. ✅ 补充螺距数据（GB/T 193-2003）
2. ✅ 实现有效直径计算
3. ✅ 实现应力截面积计算
4. ✅ 更新螺栓承载力计算函数
5. ✅ 验证与标准值的一致性
6. ✅ 创建测试脚本

### 待完成 ⏳

1. ⏳ 运行完整的遗传算法优化，验证对优化结果的影响
2. ⏳ 更新相关文档和使用说明
3. ⏳ 继续开发其他强度验算模块（法兰板、加劲肋等）

---

## 八、参考标准

1. **GB/T 193-2003**《普通螺纹 直径与螺距系列》
2. **GB/T 196-2025**《普通螺纹 基本尺寸》
3. **ISO 898-1:2013**《紧固件机械性能 - 螺栓、螺钉和螺柱》
4. **GB/T 3098.1-2010**《紧固件机械性能 螺栓、螺钉和螺柱》
5. **Engineers Edge** - Metric Thread Stress and Shear Areas Table
6. **Machinery's Handbook** (工程手册)

---

**更新日期**：2026-01-23  
**更新内容**：螺栓承载力计算从占位实现更新为精确实现  
**影响**：承载力提高3%-11%，与ISO/工程手册标准值完全一致（误差<0.01%）
