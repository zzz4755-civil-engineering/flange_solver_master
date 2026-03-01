# 法兰盘大师

基于 Python 的刚性法兰盘设计、优化与验算软件，支持**高耸结构设计标准 GB 50135-2019**与**架空输电线路杆塔结构设计技术规程 DL/T 5486-2020**，可进行螺栓承载力、法兰板抗弯、加劲板/焊缝验算，并输出 Word 计算书。

---

## 功能概览

- **规范**：高耸规（5.9.2）、杆塔规（7.3.1）
- **验算**：螺栓抗拉、法兰板抗弯（a/b 或 Ly/Lx 查表）、加劲板板材强度与焊缝
- **优化**：GA/DE 求解设计变量（螺栓数 n、直径 d、R、R1、加劲肋 h/t、法兰厚度），目标为应力比 + 重量 + 螺栓中置
- **材料**：钢材 Q235/Q355/Q390/Q420/Q460；螺栓类型含高强、C级、精制 A/B 级、地脚螺栓（4.6/5.6/8.8 级）
- **输出**：控制台结果、Word 计算书（含几何、验算过程、重量与目标函数）

---

## 快速开始

### 方式一：运行打包好的程序（推荐）

1. 进入目录 `dist\launcher\`
2. 双击 **`launcher.exe`**（带启动画面）或 **`法兰盘大师.exe`**
3. 在界面左侧填写弯矩 M、轴力 N、管径 D、螺栓类型、钢材牌号等，选择「优化设计」或「验算模式」后点击运行

### 方式二：从源码运行

**环境**：Python 3.8+，安装依赖：

```bash
pip install -r requirements.txt
```

**启动 GUI**（推荐）：

```bash
python run_gui.py
```

或直接启动主界面（无启动画面）：

```bash
python flange_design_gui.py
```

**命令行版**（在脚本内改参数后运行）：

```bash
python flange_design.py
```

---

## 打包为 EXE

在项目根目录执行：

```bash
build_exe.bat
```

或先运行 `python write_build_bat.py` 生成/修复 `build_exe.bat` 编码后再双击 `build_exe.bat`。

打包完成后：

- 主程序：`dist\法兰盘大师.exe`
- 启动器（推荐）：`dist\launcher\launcher.exe`（可将整个 `dist\launcher` 文件夹拷贝到其他电脑使用）

---

## 项目结构

```
flange_solver_master/
├── run_gui.py              # 带启动画面的 GUI 入口
├── run_launcher.py         # 打包用启动器（先显示等待再调主 exe）
├── flange_design_gui.py    # 主界面与优化/验算流程
├── flange_design.py        # 命令行版入口（可配置后直接运行）
├── build_exe.bat           # 一键打包脚本
├── flange_design.spec      # PyInstaller 主程序配置
├── launcher.spec           # PyInstaller 启动器配置
├── requirements.txt
│
├── core/
│   ├── common/             # 设计变量、问题定义、材料助手、几何
│   ├── solvers/            # GA/DE、约束、目标函数、采样、重量/利用率占位
│   ├── ga/                 # 对 common + solvers 的兼容层与验算封装
│   ├── tall_engine/        # 高耸规：螺栓、法兰、加劲板焊缝
│   ├── tower_engine/       # 杆塔规：螺栓、法兰、加劲板
│   ├── verification_facade.py
│   └── optimization.py
│
├── utils/
│   ├── bolt_categories.py  # 螺栓种类与等级（高强/C级/AB级/地脚）
│   ├── bolt_specs.py       # 螺栓规格与应力截面积
│   ├── material_library.py # 钢材/螺栓设计强度
│   ├── flange_coefficients.py  # 高耸规 a/b 系数表
│   ├── tower_code_params.py    # 杆塔规 λR 等
│   └── report_docx.py      # Word 计算书生成
│
├── config/
│   └── settings.py
├── models/
│   └── flange.py
└── assets/                 # 可选：flange_diagram.png 示意图
```

---

## 依赖

- Python 3.8+
- numpy、scipy、matplotlib
- python-docx（Word 报告）

见 `requirements.txt`。

---

## 许可证

（待定）
