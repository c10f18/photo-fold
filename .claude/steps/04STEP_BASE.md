# STEP 4 BASE - 진행 화면 구현

## 목표
`app/ui/progress_screen.py` 구현. 설정 화면에서 [실행] 클릭 시 전환되는 화면.
백그라운드 스레드에서 organizer를 실행하고 콜백으로 UI를 업데이트함.

---

## 화면 구성

```
[진행 화면]
  ├── 진행 상태 텍스트: "처리 중: 2,341 / 총 10,523개   (22.2%)"
  ├── ttk.Progressbar (determinate 모드)
  └── ScrolledText 실시간 로그 영역
        - 로그 추가 시 자동 스크롤
        - 오류 로그: 빨간색 텍스트 태그
```

---

## 클래스 구조

```
ProgressScreen(tk.Frame)
  ├── __init__(parent, config, on_complete)
  ├── _build_ui()
  ├── _start_worker()         # 백그라운드 스레드 시작
  ├── _progress_cb(cur, tot)  # 진행률 콜백 (스레드 → UI)
  ├── _log_cb(msg, is_error)  # 로그 콜백 (스레드 → UI)
  └── _on_done(result)        # 완료 처리 → on_complete 호출
```

---

## 백그라운드 스레드 + UI 업데이트

tkinter는 스레드 안전하지 않으므로 콜백에서 `after(0, ...)` 사용:

```python
def _progress_cb(self, current: int, total: int) -> None:
    self._root.after(0, self._update_progress, current, total)

def _log_cb(self, msg: str, is_error: bool) -> None:
    self._root.after(0, self._append_log, msg, is_error)
```

---

## 로그 영역

- `scrolledtext.ScrolledText`
- 오류 태그: `tag_configure("error", foreground="red")`
- 로그 추가 후 `see("end")` 로 자동 스크롤
- 로그 포맷: `[HH:MM:SS] 원본경로 → 타겟경로` (organizer에서 이미 포맷팅)

---

## 완료 처리

`run_organize()` 완료 시 `on_complete(result: OrganizerResult)` 콜백 호출.
main.py에서 완료 화면으로 전환함.

---

## 참고 파일

- `app/core/organizer.py`: `run_organize()`, `OrganizerResult`
- `app/config.py`: `AppConfig`
