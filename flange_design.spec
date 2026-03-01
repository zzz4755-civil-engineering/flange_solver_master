# PyInstaller 打包配置：法兰盘大师 GUI
# 用法：pyinstaller flange_design.spec
# 或：python -m PyInstaller flange_design.spec

# -*- mode: python ; coding: utf-8 -*-
import os

block_cipher = None

# 需要打包的数据文件（示意图等）；若无则跳过，不影响打包
added_files = []
if os.path.isfile('assets/flange_diagram.png'):
    added_files.append(('assets/flange_diagram.png', 'assets'))

a = Analysis(
    ['run_gui.py'],
    pathex=[],
    binaries=[],
    datas=added_files,
    hiddenimports=[
        'tkinter',
        'numpy', 'scipy', 'matplotlib',
        'matplotlib.backends.backend_agg',
        'docx', 'docx.shared', 'docx.enum.text', 'docx.oxml.ns',
        'PIL', 'PIL.Image', 'PIL.ImageTk',
        'config', 'config.settings',
        'core', 'core.ga', 'core.common', 'core.solvers', 'core.tall_engine', 'core.tower_engine',
        'core.verification', 'core.verification_facade', 'core.optimization',
        'core.ga.ga_engine', 'core.ga.de_engine', 'core.ga.problem', 'core.ga.objective',
        'core.ga.sampling', 'core.ga.bolt_strength', 'core.ga.flange_bending', 'core.ga.stiffener_weld',
        'core.ga.constraints', 'core.ga.placeholders', 'core.ga.material_helper', 'core.ga.flange_geometry',
        'core.solvers.ga_engine', 'core.solvers.de_engine', 'core.solvers.constraints',
        'core.solvers.objective', 'core.solvers.sampling', 'core.solvers.placeholders',
        'core.common.problem', 'core.common.material_helper', 'core.common.flange_geometry',
        'core.tall_engine.bolt', 'core.tall_engine.flange', 'core.tall_engine.stiffener',
        'utils', 'utils.bolt_categories', 'utils.bolt_specs', 'utils.constants',
        'utils.flange_coefficients', 'utils.material_library', 'utils.report_docx',
        'utils.tower_code_params',
        'models', 'models.flange',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='法兰盘大师',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,   # 不显示黑色控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements=None,
)
