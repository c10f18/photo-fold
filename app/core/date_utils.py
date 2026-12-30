import re
import datetime


def parse_flexible_date(value: str, default_year: int | None = None) -> datetime.date | None:
    # 구분자/형식이 달라도 날짜로 해석함 (20260105, 260105, 2026.1.5, 26-1-5, 1/5/2026, 2026년 1월 5일, 1/5 등)
    # 연도가 없는 형식(mmdd, m/d)은 default_year가 있을 때만 해석함
    tokens = re.findall(r"\d+", value)
    try:
        if len(tokens) == 1:
            digits = tokens[0]
            if len(digits) == 8:
                y, m, d = int(digits[:4]), int(digits[4:6]), int(digits[6:])
            elif len(digits) == 6:
                y, m, d = 2000 + int(digits[:2]), int(digits[2:4]), int(digits[4:])
            elif len(digits) == 4 and default_year is not None:
                y, m, d = default_year, int(digits[:2]), int(digits[2:])
            else:
                return None
        elif len(tokens) == 2 and default_year is not None:
            y, m, d = default_year, int(tokens[0]), int(tokens[1])
        elif len(tokens) == 3:
            a, b, c = tokens
            if len(c) == 4 and len(a) <= 2:      # m/d/yyyy
                y, m, d = int(c), int(a), int(b)
            elif len(a) in (2, 4):                # yy-m-d, yyyy-m-d
                y, m, d = (2000 + int(a) if len(a) == 2 else int(a)), int(b), int(c)
            else:
                return None
        else:
            return None
        return datetime.date(y, m, d)
    except ValueError:
        return None


def normalize_date(value: str) -> str | None:
    # 입력을 YYYY-MM-DD로 정규화 (해석할 수 없으면 None)
    parsed = parse_flexible_date(value)
    return parsed.isoformat() if parsed else None


def format_date_component(date: datetime.date, fmt: str, zero_day: bool = False) -> str:
    # 날짜 포맷 문자열에 따라 날짜 컴포넌트 반환 (zero_day: 일 자리를 0으로 채움. 월 폴더 접두어용)
    yy = f"{date.year % 100:02d}"
    yyyy = f"{date.year:04d}"
    mm = f"{date.month:02d}"
    dd = "00" if zero_day else f"{date.day:02d}"
    mapping: dict[str, str] = {
        "yyyy": yyyy,
        "yy": yy,
        "yyyymm": yyyy + mm,
        "yymm": yy + mm,
        "yyyy-mm": f"{yyyy}-{mm}",
        "yy-mm": f"{yy}-{mm}",
        "yymmdd": yy + mm + dd,
        "yyyymmdd": yyyy + mm + dd,
        "yy-mm-dd": f"{yy}-{mm}-{dd}",
        "yyyy-mm-dd": f"{yyyy}-{mm}-{dd}",
        "mm.dd.yy": f"{mm}.{dd}.{yy}",
        "mm": mm,
        "m": str(date.month),
        "mmdd": mm + dd,
        "mm-dd": f"{mm}-{dd}",
        "dd": dd,
        "d": "0" if zero_day else str(date.day),
    }
    return mapping.get(fmt, fmt)
