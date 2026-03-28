# STEP 3 PLAN - 설정 화면 구현

## 상태: [✅ 완료]

---

## 파일: app/ui/step1_screen.py

### 클래스 구조

```
Step1Screen(tk.Frame)
  ├── __init__(parent, config, on_run_callback)
  ├── _build_top_bar()          # 언어 드롭다운
  ├── _build_delete_warning()   # ⚠️ 원본 삭제 경고
  ├── _build_path_section()     # 소스/타겟 경로
  ├── _build_separator_section() # 구분자 설정
  ├── _build_folder_table()     # 폴더 목록 Treeview
  ├── _build_dup_option()       # 중복 처리 옵션
  ├── _build_level_section()    # 폴더 레벨 + 날짜 형식
  ├── _build_run_button()       # 실행 버튼
  ├── _build_preview_panel()    # 우측 미리보기
  ├── _refresh_texts()          # i18n 전체 갱신
  ├── _validate()               # 실행 버튼 활성화 검사
  ├── _check_dup_dates()        # 날짜 중복 감지
  ├── _refresh_preview()        # 미리보기 갱신
  ├── _on_tree_cell_edit()      # 셀 더블클릭 편집
  ├── _on_import_calendar()     # 캘린더 가져오기
  └── _on_run()                 # 실행 버튼 클릭
```

---

## 주요 구현 포인트

### 인라인 셀 편집
```python
def _on_tree_cell_edit(self, event: tk.Event) -> None:
    # 클릭된 셀 좌표 계산 후 Entry 오버레이 배치
    row_id = self._tree.identify_row(event.y)
    col = self._tree.identify_column(event.x)
    # tilde 컬럼은 편집 불가
    if col == "#2":
        return
    # Entry 위젯 팝업
    x, y, w, h = self._tree.bbox(row_id, col)
    entry = ttk.Entry(self._tree)
    entry.place(x=x, y=y, width=w, height=h)
    entry.insert(0, self._tree.set(row_id, col))
    entry.focus_set()
    # Enter/FocusOut 처리
    entry.bind("<Return>", lambda e: self._commit_edit(entry, row_id, col))
    entry.bind("<FocusOut>", lambda e: self._commit_edit(entry, row_id, col))
    # 날짜 컬럼 키 입력 필터
    if col in ("#1", "#3"):
        entry.bind("<Key>", lambda e: self._filter_date_key(e))
```

### 구분자 콤보박스 + 직접입력
```python
# 콤보박스 값 목록
_SEP_BLOCK_OPTS = ["_", "-", ".", " ", "sep_custom", "sep_none"]
_SEP_RANGE_OPTS = ["-", "_", "~", "to", "sep_custom"]
_SEP_TEXT_OPTS = ["_", "-", ".", "sep_custom", "sep_none"]

def _on_sep_combo_change(self, sep_var, custom_entry, combo_var):
    # "직접입력" 선택 시 Entry 표시
    if combo_var.get() == t("sep_custom"):
        custom_entry.grid()
    else:
        custom_entry.grid_remove()
    self._update_config_sep()
    self._refresh_preview()
```

### 미리보기 갱신 (ScrolledText)
```python
_SAMPLE_ENTRIES = [
    FolderEntry("2026-01-01", "2026-01-04", "일본여행"),
    FolderEntry("2026-01-15", "2026-01-15", ""),
    FolderEntry("2026-03-10", "2026-03-10", ""),
]

def _refresh_preview(self) -> None:
    entries = self._config.folder_entries or _SAMPLE_ENTRIES
    # 샘플 날짜도 추가
    sample_dates = [d.date() for d in [datetime(2026,1,1), datetime(2026,1,15), datetime(2026,3,10)]]
    lines = _build_preview_lines(self._config, entries, sample_dates)
    self._preview_text.config(state="normal")
    self._preview_text.delete("1.0", "end")
    self._preview_text.insert("1.0", "\n".join(lines))
    self._preview_text.config(state="disabled")
```

### 날짜 중복 감지
```python
def _check_dup_dates(self) -> bool:
    # 각 행의 날짜 범위 set 구성 후 교집합 체크
    ranges: list[set[datetime.date]] = []
    dup_rows: set[str] = set()
    for row_id in self._tree.get_children():
        ...
    # 중복 있으면 행 배경 빨간색 + 경고 라벨 표시
    return len(dup_rows) > 0
```

### 폴더 레벨 동적 표시
```python
def _on_level_change(self) -> None:
    level = self._level_var.get()
    # 레벨에 따라 콤보박스 프레임 표시/숨김
    self._fmt_frame_l1.grid()
    if level >= 2:
        self._fmt_frame_l2.grid()
    else:
        self._fmt_frame_l2.grid_remove()
    if level >= 3:
        self._fmt_frame_l3.grid()
    else:
        self._fmt_frame_l3.grid_remove()
```

---

## 미리보기 생성 함수

```python
def _build_preview_lines(config: AppConfig, entries: list[FolderEntry], extra_dates: list[datetime.date]) -> list[str]:
    # 샘플 날짜 기준으로 예상 폴더 구조 트리 문자열 생성
    # build_target_path() 활용
    ...
```

---

## 툴팁 구현

```python
class _Tooltip:
    def __init__(self, widget: tk.Widget, text: str) -> None:
        self._widget = widget
        self._text = text
        self._tip: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)
    def _show(self, event: tk.Event) -> None:
        ...
    def _hide(self, event: tk.Event) -> None:
        ...
```

---

## 완료 체크리스트

- [✅] app/ui/step1_screen.py
- [✅] 언어 드롭다운 + i18n 갱신
- [✅] ⚠️ 원본 삭제 경고
- [✅] 소스/타겟 경로 입력 + 찾아보기
- [✅] 구분자 콤보박스 + 직접입력 + 금지 문자 필터
- [✅] 폴더 목록 Treeview + 인라인 편집
- [✅] 캘린더 정보 가져오기
- [✅] 날짜 중복 감지 + 빨간 강조
- [✅] 중복 처리 체크박스
- [✅] 폴더 레벨 + 날짜 형식 동적 표시
- [✅] 우측 미리보기 실시간 갱신
- [✅] 실행 버튼 유효성 검사
