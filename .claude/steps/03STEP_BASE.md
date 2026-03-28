# STEP 3 BASE - 설정 화면 구현

## 목표
SPEC.md 설정 화면 섹션 전체를 `app/ui/step1_screen.py`로 구현함.
좌우 분할 레이아웃: 좌측 설정 옵션(스크롤), 우측 폴더 구조 트리 미리보기.

---

## 레이아웃 구조

```
[윈도우]
  ├── 우상단 언어 드롭다운
  ├── ⚠️ 원본 삭제 경고 옵션 (빨간 테두리)
  └── PanedWindow (좌우 분할)
        ├── 좌측: 스크롤가능 Frame
        │     ├── 경로 설정 (소스/타겟 + 찾아보기)
        │     ├── 구분자 설정 (블록/범위/텍스트)
        │     ├── 폴더 목록 테이블 (ttk.Treeview)
        │     │     └── 상단 버튼 바
        │     ├── 중복 처리 옵션
        │     ├── 폴더 레벨 선택 + 날짜 형식
        │     └── [실행] 버튼
        └── 우측: 트리 미리보기 패널
```

---

## 섹션별 구현 세부사항

### 1. 언어 드롭다운 (우상단)
- `ttk.Combobox`, 값: `["한국어", "English"]`
- 선택 시 `app.i18n.set_language()` 호출 후 전체 UI 텍스트 갱신 (`_refresh_texts()`)

### 2. ⚠️ 원본 삭제 경고 옵션
- `LabelFrame` 배경 강조, 텍스트: `t("warning_delete_title")`
- `relief="solid"`, `foreground="red"` 스타일 적용
- `ttk.Checkbutton`으로 체크박스, 기본값 OFF
- 설명 라벨 빨간색

### 3. 경로 설정
- 소스 폴더/타겟 폴더 각 행: `Label` + `ttk.Entry` + `ttk.Button`
- 필수 항목 레이블 옆 빨간 점(`●`)
- 버튼 클릭 시 `filedialog.askdirectory()` 호출
- 경로 변경 시 `_validate()` 호출

### 4. 구분자 설정
각 구분자마다:
- `ttk.Combobox` (선택 목록)
- 직접입력 선택 시 `ttk.Entry` 표시
- `Entry` 키 입력 시 금지 문자(`\ / : * ? " < > |`) 차단
- 금지 문자 안내 라벨 항상 표시

### 5. 폴더 목록 테이블 (Treeview)

#### 컬럼
- `start` (편집), `tilde` (읽기전용), `end` (편집), `folder` (편집)

#### 인라인 편집
- 셀 더블클릭 시 `ttk.Entry` 오버레이 팝업
- Enter/FocusOut 시 값 검증/저장
- 날짜 컬럼: `normalize_date()` 적용, 실패 시 이전 값 복원
- 날짜 컬럼 키 입력: `0-9`, `-`, `/`, `~` 만 허용

#### 행 색상
- 단일 날짜 행 (start==end 또는 end 없음): `tag_configure("single", foreground="#999999")`
- 날짜 중복 행: `tag_configure("dup", background="red")`

#### 버튼 바
```
[가져올 기간 라벨] [DateEntry 시작] [~] [DateEntry 종료] [캘린더 정보 가져오기] ─── [+] [-]
```
- DateEntry: `tkcalendar.DateEntry` 위젯
- 두 DateEntry 모두 설정 시 [캘린더 정보 가져오기] 버튼 활성화
- 비활성 시 마우스 오버 툴팁 표시

#### 캘린더 정보 가져오기 플로우
1. `.ics` 파일 선택 다이얼로그
2. 확인 다이얼로그 표시
3. [예] 시 `calendar_parser.parse_ics()` 호출
4. 기존 행과 기간 동일 시 폴더명 덮어쓰기, 다르면 새 행 추가

#### 날짜 중복 감지
- 행 추가/수정 시마다 전체 날짜 범위 겹침 체크
- 겹치는 행 배경 빨간색
- 중복 있으면 [실행] 버튼 비활성화 + 경고 문구

### 6. 중복 처리 옵션
- `ttk.Checkbutton`, 기본값 ON

### 7. 폴더 레벨 + 날짜 형식
- `ttk.Radiobutton` 3개 (1/2/3)
- 레벨 선택에 따라 날짜 형식 콤보박스 동적 표시/숨김
- 각 콤보박스 선택 변경 시 미리보기 갱신

### 8. 우측 미리보기 패널
- `ScrolledText` 또는 `ttk.Treeview`로 구현 (ScrolledText 선택)
- 폴더 목록 테이블 비어있으면 가상 샘플 데이터 사용:
  ```
  샘플 날짜: 2026-01-01, 2026-01-15, 2026-03-10
  이벤트: 2026-01-01~2026-01-04 일본여행
  ```
- 변경 트리거 목록: 구분자/레벨/날짜형식/폴더목록 변경 시

### 9. 실행 버튼
- 유효성 검사: 소스/타겟 경로 + 날짜 형식 콤보박스 + 날짜 중복
- 조건 충족 시 NORMAL, 아니면 DISABLED
- 원본 삭제 ON이면 추가 확인 다이얼로그

---

## i18n 갱신 패턴

`_refresh_texts()` 메서드에서 모든 위젯의 `config(text=t(...))` 일괄 갱신.
위젯 참조를 인스턴스 변수로 저장해야 함.

---

## 의존성 참조

- `app.config.AppConfig`, `app.config.FolderEntry`
- `app.i18n.t`, `app.i18n.set_language`
- `app.core.date_utils.normalize_date`
- `app.core.calendar_parser.parse_ics`
- `tkcalendar.DateEntry`
