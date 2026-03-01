# 加劲板参数 B 和 e 的计算验证报告

## 验证结果：✓ 计算正确

---

## 1. 公式定义（规范）

根据 GB 50017-2017 规范 5.9.2 节：

- **B（加劲板宽度）** = R − D/2
- **e（偏心距）** = R1 − D/2

其中：
- **R**：法兰盘外径（mm）
- **R1**：螺栓圆半径（mm）
- **D**：管径（mm）

---

## 2. 几何意义

```
              法兰盘外边缘
                  ↓
    ┌─────────────┴─────────────┐
    │                           │ ← 法兰板
    │         ●  ●  ●           │ ← 螺栓（在 R1 圆上）
    │       ●       ●           │
    │      ●         ●          │
    │       ●       ●           │
    │         ●  ●  ●           │
    │    ┌───────────┐          │
    │    │  管外壁   │          │ ← 管径 D
    │    └───────────┘          │
    │         ▲                 │
    └─────────┼─────────────────┘
              │
         管半径 D/2

    |←─ e ─→|  偏心距（管外壁到螺栓中心）
    |←───── B ─────→|  加劲板宽度（管外壁到法兰外边缘）
```

- **加劲板**从管外壁延伸到法兰盘外边缘，宽度为 **B**
- 螺栓拉力作用点（R1）到管外壁的距离为 **e**（偏心距）
- 管外壁半径 = D/2

---

## 3. 实际计算验证

### 测试用例（来自 flange_design.py 运行结果）

| 参数 | 值 |
|------|-----|
| 法兰盘外径 R | 192.1 mm |
| 螺栓圆半径 R1 | 129.2 mm |
| 管径 D | 200.0 mm |

### 计算过程

```
管半径 = D/2 = 200.0/2 = 100.0 mm

B = R - D/2
  = 192.1 - 100.0
  = 92.1 mm  ✓

e = R1 - D/2
  = 129.2 - 100.0
  = 29.2 mm  ✓
```

### 程序输出对比

| 参数 | 手算值 | 程序输出 | 结果 |
|------|--------|----------|------|
| B | 92.1 mm | 92.1 mm | ✓ 一致 |
| e | 29.2 mm | 29.2 mm | ✓ 一致 |

---

## 4. 代码实现检查

### 4.1 加劲板焊缝验算（stiffener_weld.py）

```python
# 第 39-40 行
B = getattr(problem, "stiffener_B", None)
e = getattr(problem, "stiffener_e", None)
```

- 从 `ProblemDefinition` 读取 `stiffener_B` 和 `stiffener_e`
- 若未设置，则跳过加劲板焊缝验算

### 4.2 重量计算（placeholders.py）

```python
# 第 120-122 行（FlangeRibWeightEvaluator.evaluate_weight）
B = getattr(problem, "stiffener_B", None)
if B is None or B <= 0:
    B = max(0.0, x.R - pipe_D / 2.0)  # 自动计算 B = R - D/2
```

- 若 `stiffener_B` 未设置，则自动按 **B = R − D/2** 计算
- 同理，`stiffener_e` 未设置时按 **e = R1 − D/2** 计算（第 108-109 行）

### 4.3 用户调用程序（flange_design.py）

```python
# 第 239-245 行
B_calc = x.R - PIPE_DIAMETER / 2.0
e_calc = x.R1 - PIPE_DIAMETER / 2.0

problem_temp = ProblemDefinition(
    ...
    stiffener_B=B_calc,
    stiffener_e=e_calc,
    ...
)
```

- 在输出"计算得到的几何参数"时，显式计算并设置 B 和 e
- 确保加劲板焊缝验算能够执行

---

## 5. 验算逻辑流程

### 5.1 加劲板焊缝验算（规范 5.9.2-5～5.9.2-8）

```python
# stiffener_weld.py 第 77-78 行
h_eff = x.h - S1_MM - 2.0 * t_stiff  # 竖向有效高度
B_eff = B - S2_MM - 2.0 * t_stiff    # 水平有效宽度
```

其中：
- **S1 = S2 = 20 mm**（规范图 5.9.2-2 扣除尺寸）
- **t_stiff = x.t**（加劲肋厚度）

### 5.2 验算公式

#### 竖向对接焊缝

```
τ_I = F / (t * h_eff)                    ≤ f_eff       (5.9.2-5)
σ_f = 6·F·e / (t * h_eff²)               ≤ f_eff       (5.9.2-6)
√(σ_f² + 3·τ_I²)                         ≤ 1.1·f_eff   (5.9.2-7)
```

#### 水平对接焊缝

```
σ_I = F / (t * B_eff)                    ≤ f_eff       (5.9.2-8)
```

其中：
- **F = α · N_tmax**（加劲板承受的力）
- **α**：由表 5.9.2 按 a/b 查表
- **f_eff = f_w · utilization_limit**（有效焊缝强度）

---

## 6. 测试结果

### 测试1：显式设置 stiffener_B 和 stiffener_e

```
输入:
  stiffener_B = 92.1 mm
  stiffener_e = 29.2 mm
  n=10, d=18, R=192.1, R1=129.2, h=80, t=5

计算:
  B_eff = 92.1 - 20 - 2×5 = 62.1 mm
  h_eff = 80 - 20 - 2×5 = 50.0 mm

结果: 验算通过 ✓
```

### 测试2：不设置 stiffener_B 和 stiffener_e

```
输入:
  stiffener_B = None
  stiffener_e = None

结果: 验算被跳过（预期行为）✓
原因: 未提供 B、e 或 f_w
```

---

## 7. 结论

### ✓ 验证通过

1. **公式正确**：B = R − D/2，e = R1 − D/2
2. **代码实现正确**：
   - `stiffener_weld.py` 正确读取 B 和 e
   - `placeholders.py` 正确自动计算 B 和 e（用于重量）
   - `flange_design.py` 正确显示计算结果
3. **验算逻辑正确**：
   - 有效尺寸扣除（S1、S2、2t）符合规范
   - 应力计算公式符合规范 5.9.2-5～5.9.2-8

### 使用建议

- 在 `flange_design.py` 中，程序已自动计算并设置 B 和 e
- 用户只需输入管径 D，程序会根据优化得到的 R、R1 自动计算 B 和 e
- 加劲板焊缝验算会自动执行（若材料表中有对应的 f_w）

---

## 8. 参考文件

- `core/ga/stiffener_weld.py`：加劲板焊缝验算
- `core/ga/placeholders.py`：重量计算（自动计算 B、e）
- `flange_design.py`：用户调用程序
- `docs/USER_INPUTS_SUMMARY.md`：用户输入值汇总
- `test_B_e_calculation.py`：本次验证测试程序
