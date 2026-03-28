# STEP 6 BASE - 메인 앱 통합

## 목표
`main.py` 구현. tkinter 메인 윈도우와 3개 화면 간 전환 컨트롤러.

---

## 화면 전환 흐름 (SPEC.md)

```
[설정 화면] → [실행] → [진행 화면] → (자동) → [완료 화면] → [닫기]
```

---

## main.py 구조

### AppController 클래스

```
AppController
  ├── __init__()
  │     - tk.Tk() 생성
  │     - 윈도우 제목, 크기 설정
  │     - AppConfig 생성
  │     - logs/ 디렉토리 초기화
  │     - show_step1() 호출
  ├── show_step1()       # 설정 화면 표시
  ├── show_progress(config)  # 진행 화면 표시
  ├── show_complete(result)  # 완료 화면 표시
  └── _clear_screen()    # 현재 화면 제거
```

### 화면 전환 방식
- `Frame.grid(row=0, column=0, sticky="nsew")` 로 화면 마운트
- 전환 시 이전 Frame `destroy()`

### 윈도우 설정
- 제목: "PhotoFold"
- 기본 크기: `900x650`
- `resizable(True, True)`
- `minsize(700, 500)`

### logs/ 디렉토리 초기화
- exe 위치 기준으로 `logs/` 폴더 생성
- `Path(sys.executable).parent / "logs"` (frozen) 또는 `Path(__file__).parent / "logs"` (개발)

---

## 진입점

```python
if __name__ == "__main__":
    controller = AppController()
    controller.root.mainloop()
```

---

## 의존성

- `app/config.py`: `AppConfig`
- `app/ui/step1_screen.py`: `Step1Screen`
- `app/ui/progress_screen.py`: `ProgressScreen`
- `app/ui/complete_screen.py`: `CompleteScreen`
- `app/i18n`: `set_language`
