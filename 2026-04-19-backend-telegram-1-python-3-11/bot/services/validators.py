from __future__ import annotations

from datetime import date, datetime

from bot.constants import EARLIEST_OPEN_DATE


def parse_non_negative_int(raw_value: str | None) -> int:
    value = (raw_value or "").strip()
    if not value:
        raise ValueError("Введите число.")

    try:
        parsed = int(value)
    except ValueError as error:
        raise ValueError("Введите целое число без пробелов и букв.") from error

    if parsed < 0:
        raise ValueError("Число не может быть отрицательным.")

    return parsed


def parse_positive_float(raw_value: str | None) -> float:
    value = (raw_value or "").strip().replace(",", ".")
    if not value:
        raise ValueError("Введите число.")

    try:
        parsed = float(value)
    except ValueError as error:
        raise ValueError("Введите число в формате 1 или 1.5.") from error

    if parsed <= 0:
        raise ValueError("Число должно быть больше нуля.")

    return parsed


def parse_non_negative_float(raw_value: str | None) -> float:
    value = (raw_value or "").strip().replace(",", ".")
    if not value:
        raise ValueError("Введите число.")

    try:
        parsed = float(value)
    except ValueError as error:
        raise ValueError("Введите число в формате 1 или 1.5.") from error

    if parsed < 0:
        raise ValueError("Число не может быть отрицательным.")

    return parsed


def parse_report_date(raw_value: str | None) -> date:
    value = (raw_value or "").strip().lower()
    if not value:
        raise ValueError("Введите дату.")

    if value in {"сегодня", "today"}:
        return date.today()

    for pattern in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(value, pattern).date()
            break
        except ValueError:
            parsed = None
    else:
        parsed = None

    if parsed is None:
        raise ValueError("Введите дату в формате ДД.ММ.ГГГГ или YYYY-MM-DD.")

    if parsed < EARLIEST_OPEN_DATE:
        raise ValueError(
            f"Дата не может быть раньше {EARLIEST_OPEN_DATE.strftime('%d.%m.%Y')}."
        )

    return parsed
