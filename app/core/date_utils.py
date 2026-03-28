import re
import datetime


def normalize_date(value: str) -> str | None:
    # 구분자 제거 후 숫자 추출
    digits = re.sub(r"[-/]", "", value.strip())
    if not digits.isdigit():
        return None
    if len(digits) == 8:
        y, m, d = digits[:4], digits[4:6], digits[6:]
    elif len(digits) == 6:
        y, m, d = "20" + digits[:2], digits[2:4], digits[4:]
    else:
        return None
    try:
        datetime.date(int(y), int(m), int(d))
        return f"{y}-{m}-{d}"
    except ValueError:
        return None


def format_date_component(date: datetime.date, fmt: str) -> str:
    # 날짜 포맷 문자열에 따라 날짜 컴포넌트 반환
    yy = f"{date.year % 100:02d}"
    yyyy = f"{date.year:04d}"
    mm = f"{date.month:02d}"
    dd = f"{date.day:02d}"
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
        "d": str(date.day),
    }
    return mapping.get(fmt, fmt)
