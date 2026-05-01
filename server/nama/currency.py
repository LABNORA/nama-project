from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

COOKIE_NAME = "nama_currency"
DEFAULT_CURRENCY = "SAR"
ALLOWED = frozenset({"SAR", "USD"})


def normalize_currency(value: str | None) -> str:
    if value and str(value).upper() in ALLOWED:
        return str(value).upper()
    return DEFAULT_CURRENCY


def sar_per_usd_from_config(config: dict) -> Decimal:
    raw = config.get("SAR_PER_USD", "3.75")
    return Decimal(str(raw))


def convert_sar_to_display(amount_sar: Decimal | float | int | str, currency: str, rate_sar_per_usd: Decimal) -> Decimal:
    a = amount_sar if isinstance(amount_sar, Decimal) else Decimal(str(amount_sar))
    a = a.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if normalize_currency(currency) == "USD":
        if rate_sar_per_usd <= 0:
            return a
        return (a / rate_sar_per_usd).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return a


def currency_suffix_ar(currency: str) -> str:
    return "ر.س" if normalize_currency(currency) == "SAR" else "USD"


def resolve_display_currency() -> str:
    """يقرأ العملة من الجلسة ثم الكوكي (لتفادي تعارض التوقيت بعد إعادة التوجيه)."""
    from flask import request, session

    raw = session.get("nama_currency")
    if raw is None:
        raw = request.cookies.get(COOKIE_NAME)
    return normalize_currency(raw)
