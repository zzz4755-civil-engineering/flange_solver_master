# 规范公式 5.9.2-1：法兰盘螺栓承载力验算

## 一、验算公式

刚接法兰中，螺栓群同时受弯矩 M 和轴拉力 N 时，**单个螺栓最大拉力**应满足：

```
N_max^b <= N_f^b
```

### 1. 单个螺栓最大拉力 N_max^b（N）

```
N_max^b = (M * y_n) / (Σ y_i²) + N / n_0
```

| 符号 | 含义 | 单位 |
|------|------|------|
| M | 设计弯矩 | N·mm |
| N | 设计轴拉力 | N |
| y_n | 离中性轴最远螺栓到中性轴的距离 | mm |
| y_i | 第 i 个螺栓到中性轴的距离 | mm |
| Σ y_i² | 各螺栓到中性轴距离的平方和 | mm² |
| n_0 | 螺栓数量 | — |

### 2. 单个螺栓抗拉承载力设计值 N_f^b（N）

```
N_f^b = f_tb * A_s
```

| 符号 | 含义 | 单位 |
|------|------|------|
| f_tb | 螺栓抗拉强度设计值（材料库） | MPa |
| A_s | 螺栓应力截面积（规格库/公式法） | mm² |

### 3. 中性轴假定

- 中性轴通过螺栓圆心，为一条直径（取水平轴 y = 0）。
- 螺栓均匀分布在半径 R1 的圆周上。

---

## 二、应力比（利用率）判断

- **应力比** = N_max^b / N_f^b。
- 用户通过 **螺栓应力比上限**（`bolt_utilization_limit`，默认 1.0）设定允许的最大应力比。
- 当 **应力比 > 用户输入的上限** 时，视为验算不通过，同样终止验算并令目标函数返回 P。

## 三、验算不通过时的处理

当 **N_max^b > N_f^b**，或 **应力比 > bolt_utilization_limit** 时，视为验算不通过：

1. **终止该方案后续验算**（不再计算利用率项、重量项等）。
2. **目标函数惩罚项 P 取规定大数**：P = `penalty_big_m`（默认 1e100）。
3. **目标函数值**：O = P。

即：一旦螺栓承载力或应力比超限，该方案的目标函数值直接为规定的大数 P，并结束该方案验算。

---

## 四、用户输入

| 参数 | 含义 | 默认值 |
|------|------|--------|
| `bolt_utilization_limit` | 螺栓应力比上限（应力比 = N_max^b / N_f^b） | 1.0 |

在 `ProblemDefinition` 中传入，例如：`ProblemDefinition(..., bolt_utilization_limit=0.9)`。

---

## 五、代码位置

| 功能 | 文件 | 说明 |
|------|------|------|
| 公式实现 | `core/ga/bolt_strength.py` | `calculate_max_bolt_tension`, `calculate_bolt_tensile_capacity`, `check_bolt_strength` |
| 约束检查 | `core/ga/constraints.py` | `BoltStrengthChecker` |
| 目标函数 P | `core/ga/objective.py` | 存在违反时 `penalty = penalty_big_m`, `total = penalty_big_m` |
| 组合约束 | `ga_example.py` | `CombinedChecker` 含 `BoltStrengthChecker` |

---

## 六、参数来源

- **M, N**：`ProblemDefinition.inputs`（设计弯矩、设计轴拉力）。
- **n_0, R1, d**：`DesignVars`（螺栓数量、螺栓排布半径、螺栓直径）。
- **f_tb**：材料库（按螺栓等级、钢材等级）。
- **A_s**：螺栓规格库（M3–M60，公式 d_eff = d - 0.9382×p，As = π/4×d_eff²）。
