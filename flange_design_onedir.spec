# PyInstaller onedir: faster exe startup (dist folder with exe + dlls)
# Run: pyinstaller flange_design_onedir.spec
# Output: dist/flange_design/  (folder; copy whole folder to distribute)

# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

added_files = [
    ('assets/flange_diagram.png', 'assets'),
]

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
        'core', 'core.ga', 'core.verification', 'core.optimization',
        'core.ga.ga_engine', 'core.ga.de_engine', 'core.ga.problem', 'core.ga.objective',
        'core.ga.sampling', 'core.ga.bolt_strength', 'core.ga.flange_bending', 'core.ga.stiffener_weld',
        'core.ga.constraints', 'core.ga.placeholders', 'core.ga.material_helper', 'core.ga.flange_geometry',
        'utils', 'utils.bolt_categories', 'utils.bolt_specs', 'utils.constants',
        'utils.flange_coefficients', 'utils.material_library', 'utils.report_docx',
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
    [],
    exclude_binaries=True,
    name='flange_design',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='flange_design',
)
