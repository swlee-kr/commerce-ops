from decimal import ROUND_HALF_UP, Decimal


def won(x: float | int) -> int:
    """원 단위 반올림 (사사오입). 파이썬 round()는 은행가 반올림이라 쓰지 않습니다."""
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def fmt(x: int | None) -> str:
    return "-" if x is None else f"{x:,}원"
