# -*- mode: python ; coding: utf-8 -*-
# PhotoFold PyInstaller 빌드 스펙

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = collect_submodules('tkcalendar') + collect_submodules('babel')

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('app/i18n/ko.json', 'app/i18n'),
        ('app/i18n/en.json', 'app/i18n'),
        ('assets/favicon.ico', 'assets'),
        ('assets/icon.png', 'assets'),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='PhotoFold',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/favicon.ico',
)
