# -*- coding: utf-8 -*-
"""
启动器：双击后立即显示「正在启动，请耐心等待…」，再在后台启动主程序 exe。
主程序解压期间用户看到的是启动器窗口，不会误以为卡死。

用法：将本脚本打成 onedir（launcher.spec），并把「法兰盘大师.exe」放到
与 launcher.exe 同一目录；用户运行 launcher.exe 即可。
"""

import os
import subprocess
import sys
import tkinter as tk
from tkinter import ttk

# 主程序 exe 文件名（与 flange_design.spec 中 name 一致）
MAIN_EXE_NAME = "法兰盘大师.exe"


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


def _center(win, w, h):
    win.update_idletasks()
    x = (win.winfo_screenwidth() - w) // 2
    y = (win.winfo_screenheight() - h) // 2
    win.geometry(f"{w}x{h}+{x}+{y}")


def main():
    _set_windows_dpi_aware()
    root = tk.Tk()
    root.withdraw()
    root.title("")

    splash = tk.Toplevel(root)
    splash.title("")
    splash.geometry("420x140")
    splash.resizable(False, False)
    splash.overrideredirect(True)
    _center(splash, 420, 140)

    f = ttk.Frame(splash, padding=28)
    f.pack(fill=tk.BOTH, expand=True)
    ttk.Label(f, text="法兰盘大师", font=("", 14, "bold")).pack(pady=(0, 10))
    ttk.Label(f, text="正在启动，请耐心等待…", font=("", 11)).pack(pady=(0, 8))
    ttk.Label(f, text="（首次启动解压需数秒至十几秒）", font=("", 9)).pack()
    splash.update()

    # 主 exe 与 launcher.exe 同目录
    base_dir = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    main_exe = os.path.join(base_dir, MAIN_EXE_NAME)

    if not os.path.isfile(main_exe):
        splash.destroy()
        root.destroy()
        try:
            import run_gui
            run_gui.main()
        except Exception:
            sys.exit(1)
        return

    # 后台启动主程序（不弹控制台）
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NO_WINDOW
    proc = subprocess.Popen(
        [main_exe],
        cwd=base_dir,
        creationflags=creationflags,
    )

    # 定时检查主进程，主程序退出后关闭启动器
    def check():
        if proc.poll() is not None:
            try:
                splash.destroy()
                root.destroy()
            except tk.TclError:
                pass
            root.quit()
        else:
            root.after(300, check)

    root.after(300, check)
    root.mainloop()


if __name__ == "__main__":
    main()
