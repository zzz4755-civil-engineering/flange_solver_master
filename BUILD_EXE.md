# 打包成 exe 说明

将「法兰盘大师」GUI 打包成 exe，便于在没有安装 Python 的电脑上运行。打包后的 exe 会先显示启动画面和**真实加载进度**（按模块分阶段 0%～100%），再进入主界面，避免用户误以为卡死。  
说明：单文件 exe 在解压到临时目录时还无法运行 Python，因此进度条要等解压完成后才会出现；若希望一启动就有画面，可改用目录模式打包（见下方「为什么 exe 启动慢」）。

## 环境要求

- 已安装 Python 3.8+ 及项目依赖（`pip install -r requirements.txt`）
- Windows 系统（在要运行 exe 的 Windows 上打包即可）

## 方法一：一键打包（推荐）

在项目根目录双击运行：

```
build_exe.bat
```

或在命令行执行：

```
build_exe.bat
```

脚本会自动检查并安装 PyInstaller，然后执行打包。完成后 exe 位于：

```
dist\法兰盘大师.exe
```

## 方法二：手动打包

1. 安装 PyInstaller（若未安装）：
   ```bash
   pip install pyinstaller
   ```

2. 在项目根目录执行：
   ```bash
   pyinstaller flange_design.spec
   ```

3. 生成的 exe 路径：`dist\法兰盘大师.exe`（入口为 `run_gui.py`，会先显示启动画面再加载主程序）

## 分发给他人

- 只需把 **`dist\法兰盘大师.exe`** 复制给对方即可。
- 对方无需安装 Python、无需安装任何依赖，双击即可运行。
- 若杀毒软件提示“未知发布者”，属正常（未签名），选择“仍要运行”即可。

## 若打包失败

- 确保在**项目根目录**执行（目录下能看到 `flange_design_gui.py`、`assets` 等）。
- 确保已安装全部依赖：`pip install -r requirements.txt`，再 `pip install pyinstaller`。
- 若报错缺少某模块，可在 `flange_design.spec` 的 `hiddenimports` 中追加该模块名，然后重新执行 `pyinstaller flange_design.spec`。

## 为什么 exe 启动慢？如何加快？

**单文件模式（当前 build_exe.bat 使用的）**：  
每次双击 exe 时，会先把整包解压到临时目录再运行，所以启动要几秒到十几秒，属正常现象。

**若希望启动明显加快**，请用**目录模式**打包（启动通常 1～2 秒内）：

1. 在项目根目录执行：
   ```bash
   pyinstaller --noconfirm flange_design_onedir.spec
   ```
2. 完成后会得到 **`dist\flange_design\`** 文件夹，内含 `flange_design.exe` 和若干依赖文件。
3. 分发给他人时：**整个 `dist\flange_design` 文件夹**一起复制给对方，让对方运行该文件夹里的 `flange_design.exe` 即可。

- **单文件**：一个 exe，方便拷贝，但每次启动会慢（解压）。
- **目录模式**：一个文件夹，启动快，需整体拷贝文件夹。
