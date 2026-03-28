# STEP 7 PLAN - exe 빌드 설정

## 상태: [✅ 완료]

---

## 파일: build.spec

```python
# build.spec
block_cipher = None

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = collect_submodules('tkcalendar') + collect_submodules('babel')

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('app/i18n/ko.json', 'app/i18n'),
        ('app/i18n/en.json', 'app/i18n'),
    ],
    hiddenimports=hiddenimports,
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
    # icon='icon.ico',  # TODO: 아이콘 파일 추가 시 주석 해제
)
```

---

## 빌드 명령어

```
python -m PyInstaller build.spec
```

빌드 결과: `dist/PhotoFold.exe`

---

## 완료 체크리스트

- [✅] build.spec 파일 작성
- [✅] 구문 검증
- [✅] pytest tests/ 회귀 없음 (41 passed)
