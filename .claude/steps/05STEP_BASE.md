# STEP 5 BASE - 완료 화면 구현

## 목표
`app/ui/complete_screen.py` 구현. 진행 화면 완료 후 자동 전환되는 화면.

---

## 화면 구성 (SPEC.md 기반)

```
✅ 작업이 완료되었습니다.

총 처리 파일: 10,523개
성공: 10,520개
오류: 3개
소요 시간: 00:02:34
로그 파일: logs/20260325_143012.log

[로그 저장 경로 열기]

[닫기]
```

---

## 세부 구현 사항

### 통계 표시
- `OrganizerResult` 필드 기반: `total`, `success`, `error`, `elapsed`, `log_path`
- 소요 시간 포맷: `elapsed` (초) → `HH:MM:SS` 문자열 변환
- 로그 파일명: `log_path`에서 파일명만 추출 (`Path(log_path).name`)

### [로그 저장 경로 열기] 버튼
- `os.startfile(logs_dir)` 로 Windows 탐색기에서 `logs/` 폴더 열기
- `logs_dir`: `Path(log_path).parent`

### [닫기] 버튼
- `self.winfo_toplevel().destroy()` 로 앱 종료

### i18n
- 모든 라벨에 `t()` 키 적용
- 언어 변경은 이 화면에서는 불필요 (완료 화면이므로)

---

## 참고 파일

- `app/core/organizer.py`: `OrganizerResult`
- `app/i18n/__init__.py`: `t()`
