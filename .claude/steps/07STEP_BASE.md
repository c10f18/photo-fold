# STEP 7 BASE - exe 빌드 및 검증

## 목표
`build.spec` PyInstaller 스펙 파일 작성. Windows 64bit 단일 exe 빌드.

---

## SPEC.md 빌드 요구사항

- `--onefile --windowed` 옵션
- `--add-data` 로 `app/i18n/*.json` 리소스 포함
- `--collect-submodules tkcalendar` 로 tkcalendar 포함
- Windows 10/11 64bit 타겟
- 아이콘: `--icon=icon.ico` (없으면 생략)

---

## build.spec 핵심 항목

```python
a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('app/i18n/*.json', 'app/i18n')],
    hiddenimports=[],
    hookspath=[],
    ...
)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    name='PhotoFold',
    debug=False,
    console=False,  # --windowed
    onefile=True,
    ...
)
```

## tkcalendar 수집

`collect_submodules('tkcalendar')` 호출로 동적 import 처리:
```python
from PyInstaller.utils.hooks import collect_submodules
hiddenimports = collect_submodules('tkcalendar')
```

---

## 검증 항목

1. `pyinstaller build.spec` 빌드 성공
2. `dist/PhotoFold.exe` 생성 확인
3. exe 실행 후 설정 화면 정상 표시
4. i18n 언어 전환 동작 확인
5. `logs/` 디렉토리 자동 생성 확인

---

## 참고

- build 시에는 `python -m PyInstaller build.spec` 명령어 사용
- `dist/`, `build/` 폴더는 .gitignore에 포함되어 있음
