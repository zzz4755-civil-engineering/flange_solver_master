# -*- coding: utf-8 -*-
"""
启动入口：一启动就显示加载画面，并按阶段导入显示真实进度。
- 直接运行主程序：python flange_design_gui.py（无启动画面）
- 带启动画面与进度：python run_gui.py 或 运行打包后的 exe（推荐）
"""

import sys
import tkinter as tk
from tkinter import ttk


def _set_windows_dpi_aware():
    if sys.platform != "win32":
        return
    try:
        ctypes = __import__("ctypes")
        shcore = getattr(ctypes.windll, "shcore", None)
        if shcore is not None:
            shcore.SetProcessDpiAwareness(2)
            return
        user32 = getattr(ctypes.windll, "user32", None)
        if user32 is not None and hasattr(user32, "SetProcessDPIAware"):
            user32.SetProcessDPIAware()
    except Exception:
        pass


def _center_window(win, w, h):
    win.update_idletasks()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    x = (sw - w) // 2
    y = (sh - h) // 2
    win.geometry(f"{w}x{h}+{x}+{y}")


def _show_splash(root):
    """创建启动窗口，带标题、当前步骤文案、确定进度条（0-100）。"""
    splash = tk.Toplevel(root)
    splash.title("")
    splash.geometry("440x180")
    splash.resizable(False, False)
    splash.overrideredirect(True)
    _center_window(splash, 440, 180)

    frame = ttk.Frame(splash, padding=24)
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(frame, text="法兰盘大师", font=("", 14, "bold")).pack(pady=(0, 6))
    msg_var = tk.StringVar(value="正在启动...")
    ttk.Label(frame, textvariable=msg_var, font=("", 10)).pack(pady=(0, 8))

    prog = ttk.Progressbar(frame, mode="determinate", length=360, maximum=100)
    prog.pack(pady=(0, 4))
    pct_var = tk.StringVar(value="0%")
    ttk.Label(frame, textvariable=pct_var, font=("", 9)).pack(pady=(0, 4))

    splash.update()
    return splash, msg_var, prog, pct_var


def _update_progress(splash, msg_var, prog, pct_var, percent, message):
    msg_var.set(message)
    prog["value"] = percent
    pct_var.set(f"{int(percent)}%")
    try:
        splash.update()
    except tk.TclError:
        pass


def _load_modules(splash, msg_var, prog, pct_var):
    """按依赖顺序分阶段导入，每步更新进度。导入完成后 flange_design_gui 的顶层 import 会命中缓存，几乎不耗时。"""
    def up(pct, msg):
        _update_progress(splash, msg_var, prog, pct_var, pct, msg)

    up(5, "加载螺栓与规格数据...")
    import utils.bolt_categories  # noqa: F401
    import utils.bolt_specs  # noqa: F401

    up(15, "加载问题与材料...")
    import core.ga.problem  # noqa: F401
    import core.ga.material_helper  # noqa: F401

    up(28, "加载约束与目标...")
    import core.ga.constraints  # noqa: F401
    import core.ga.objective  # noqa: F401
    import core.ga.flange_geometry  # noqa: F401
    import core.ga.sampling  # noqa: F401
    import core.ga.placeholders  # noqa: F401

    up(52, "加载验算与强度...")
    import core.ga.bolt_strength  # noqa: F401
    import core.ga.flange_bending  # noqa: F401
    import core.ga.stiffener_weld  # noqa: F401

    up(75, "加载优化引擎...")
    import core.ga.ga_engine  # noqa: F401
    import core.ga.de_engine  # noqa: F401

    up(88, "加载主程序...")
    import core.ga  # noqa: F401
    import flange_design_gui  # noqa: F401

    up(100, "启动界面...")
    return flange_design_gui


def main():
    _set_windows_dpi_aware()
    root = tk.Tk()
    root.withdraw()

    splash, msg_var, prog, pct_var = _show_splash(root)
    _update_progress(splash, msg_var, prog, pct_var, 0, "正在启动...")
    try:
        root.update()
    except tk.TclError:
        pass

    flange_design_gui = _load_modules(splash, msg_var, prog, pct_var)

    try:
        splash.destroy()
    except tk.TclError:
        pass
    try:
        root.destroy()
    except tk.TclError:
        pass

    flange_design_gui.build_gui()


if __name__ == "__main__":
    main()
