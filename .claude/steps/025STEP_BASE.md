# STEP 2.5 BASE - 핵심 로직 단위 테스트

## 목표
STEP 2에서 구현한 core 모듈의 pytest 단위 테스트를 작성하고 전체 통과시킴.

---

## 테스트 파일 목록

| 파일 | 대상 |
|------|------|
| `tests/test_date_utils.py` | `normalize_date()` 전체 케이스 |
| `tests/test_exif_reader.py` | `get_shoot_date()` 우선순위 케이스 |
| `tests/test_duplicate_handler.py` | `get_base_name()` 원본 추출 케이스 |
| `tests/test_calendar_parser.py` | ICS 파싱, 기간 필터, 이벤트 병합 케이스 |

---

## 1. test_date_utils.py

SPEC 명세의 테스트 케이스 전부 커버:

| 입력 | 기대 출력 |
|------|-----------|
| `"20260101"` | `"2026-01-01"` |
| `"260101"` | `"2026-01-01"` |
| `"2026/01/01"` | `"2026-01-01"` |
| `"2026-01-01"` | `"2026-01-01"` |
| `"26-01-01"` | `"2026-01-01"` |
| `"abcdefgh"` | `None` |
| `"20261301"` | `None` |

추가 케이스:
- `"26/01/01"` → `"2026-01-01"`
- `"260132"` → `None` (존재하지 않는 날짜)

---

## 2. test_exif_reader.py

테스트 픽스처 활용:
- `tests/fixtures/sample_with_exif.jpg` - DateTimeOriginal 있는 최소 JPEG
- `tests/fixtures/sample_no_exif.jpg` - EXIF 없는 최소 JPEG
- `tests/fixtures/20260115_photo.jpg` - EXIF 없고 파일명에 날짜 있는 JPEG

테스트 케이스:
1. `DateTimeOriginal` 있을 때 해당 날짜 반환
2. `DateTimeOriginal` 없고 `DateTimeDigitized` 있을 때 폴백
3. EXIF 없고 파일명에 `20260115` 패턴 있을 때 파일명 파싱
4. EXIF 없고 파일명에도 날짜 없을 때 `None` 반환

픽스처 생성 방법:
- `Pillow`로 1x1 픽셀 이미지 생성 후 `piexif`로 EXIF 주입

---

## 3. test_duplicate_handler.py

SPEC 명세의 테스트 케이스:

| 입력 | 기대 출력 |
|------|-----------|
| `"a(1).jpg"` | `"a.jpg"` |
| `"IMG_1234(2).JPG"` | `"IMG_1234.JPG"` |
| `"a.jpg"` | `"a.jpg"` |
| `"(album)(1).jpg"` | `"(album).jpg"` |

---

## 4. test_calendar_parser.py

픽스처: `tests/fixtures/sample.ics` - 테스트용 ICS 파일

테스트 케이스:
1. 기본 파싱: 이벤트 수, SUMMARY, 날짜 확인
2. 기간 필터:
   - 필터 범위 내 이벤트만 반환
   - 경계 날짜 inclusive 포함
   - 필터 미설정 시 전체 반환
3. 포함 관계 이벤트 병합: A ⊇ B 시 단일 행 병합 확인
4. `sep_text` 적용: 공백 → 구분자 치환 확인

---

## 픽스처 생성 전략

### sample_with_exif.jpg
```python
# piexif로 DateTimeOriginal 주입
import piexif
from PIL import Image
img = Image.new("RGB", (1, 1))
exif = piexif.dump({"Exif": {piexif.ExifIFD.DateTimeOriginal: b"2026:01:15 10:00:00"}})
img.save("sample_with_exif.jpg", exif=exif)
```

### sample.ics
```
BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:일본여행
DTSTART;VALUE=DATE:20260101
DTEND;VALUE=DATE:20260105
END:VEVENT
BEGIN:VEVENT
SUMMARY:도쿄관광
DTSTART;VALUE=DATE:20260102
DTEND;VALUE=DATE:20260104
END:VEVENT
BEGIN:VEVENT
SUMMARY:오사카여행
DTSTART;VALUE=DATE:20260110
DTEND;VALUE=DATE:20260115
END:VEVENT
END:VCALENDAR
```
