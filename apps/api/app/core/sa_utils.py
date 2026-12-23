from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import re
from typing import TypedDict

SAST = timezone(timedelta(hours=2))


class SAIDInfo(TypedDict):
    valid: bool
    id_number: str
    date_of_birth: str | None
    gender: str | None
    citizenship: str | None
    error: str | None


def zar(amount: Decimal | float | int | str) -> Decimal:
    return Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def zar_float(amount: Decimal | float | int | str | None) -> float:
    if amount is None:
        return 0.0
    return float(zar(amount))


def luhn_check(digits: str) -> bool:
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def generate_valid_sa_id(dob: date, gender: str = "F", citizen: bool = True, seq: int = 123) -> str:
    yy = dob.strftime("%y")
    mm = dob.strftime("%m")
    dd = dob.strftime("%d")
    gender_digit = 5000 + (seq % 4999) if gender.upper().startswith("M") else (seq % 4999)
    c_digit = "0" if citizen else "1"
    a_digit = "8"
    first12 = f"{yy}{mm}{dd}{gender_digit:04d}{c_digit}{a_digit}"
    for check in range(10):
        candidate = f"{first12}{check}"
        if luhn_check(candidate):
            return candidate
    return f"{first12}0"


def validate_sa_id(id_number: str) -> SAIDInfo:
    cleaned = re.sub(r"\s+", "", id_number or "")
    if len(cleaned) != 13 or not cleaned.isdigit():
        return {
            "valid": False,
            "id_number": cleaned,
            "date_of_birth": None,
            "gender": None,
            "citizenship": None,
            "error": "South African ID must be exactly 13 numeric digits.",
        }
    if not luhn_check(cleaned):
        return {
            "valid": False,
            "id_number": cleaned,
            "date_of_birth": None,
            "gender": None,
            "citizenship": None,
            "error": "South African ID failed Luhn checksum validation.",
        }
    yy = int(cleaned[0:2])
    mm = int(cleaned[2:4])
    dd = int(cleaned[4:6])
    current_yy = date.today().year % 100
    year = (2000 + yy) if yy <= current_yy else (1900 + yy)
    try:
        dob = date(year, mm, dd)
    except ValueError:
        return {
            "valid": False,
            "id_number": cleaned,
            "date_of_birth": None,
            "gender": None,
            "citizenship": None,
            "error": "Invalid date of birth encoded in SA ID.",
        }
    ssss = int(cleaned[6:10])
    gender = "M" if ssss >= 5000 else "F"
    citizenship = "SA Citizen" if cleaned[10] == "0" else "Permanent Resident"
    return {
        "valid": True,
        "id_number": cleaned,
        "date_of_birth": dob.isoformat(),
        "gender": gender,
        "citizenship": citizenship,
        "error": None,
    }


def validate_bhf_pcns(pcns: str | None) -> bool:
    if not pcns:
        return False
    return bool(re.fullmatch(r"\d{7}", pcns.strip()))


def claim_submission_deadline(service_date: date, days: int = 120) -> date:
    return service_date + timedelta(days=days)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
