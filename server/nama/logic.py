from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Literal, Mapping, Tuple

# كلمات في «الوصف» للمصروفات تُستخدم كتلميح ديون مسجّلة (بعد إزالة حقل التصنيف)
REGISTERED_DEBT_DESCRIPTION_MARKERS: Tuple[str, ...] = ("دين", "ديون", "قرض", "قروض")
ZAKAT_RATE_TRADE_DEFAULT = Decimal("0.025")


ServiceType = Literal[
    "تطوير تطبيقات ويب",
    "تطوير تطبيقات جوال",
    "تصميم UI/UX",
    "تحليل بيانات",
    "استشارات",
    "مشروع مخصص",
]


def _q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class ZakatEstimate:
    """تقدير زكاة على وعاء مبسّط من بيانات الدخل/المصروف (للعرض فقط)."""

    total_income_sar: Decimal
    operating_expenses_sar: Decimal
    registered_debt_expenses_sar: Decimal
    net_profit_sar: Decimal
    zakat_base_sar: Decimal
    zakat_amount_sar: Decimal
    rate: Decimal


def calculate_estimated_zakat(
    total_income_sar: Decimal,
    operating_expenses_sar: Decimal,
    registered_debt_expenses_sar: Decimal,
    *,
    rate: Decimal = ZAKAT_RATE_TRADE_DEFAULT,
) -> ZakatEstimate:
    """
    محرك زكاة تقديري: نسبة افتراضية 2.5%.

    المنطق المبسّط: الوعاء = صافي ما يبقى بعد خصم المصاريف التشغيلية والديون
    المسجّلة (مصروفات صنفت كدين في التصنيف). أي:
    صافي = الدخل - المصاريف التشغيلية - مصروفات الديون المسجّلة
    (ما يعادل: الدخل - إجمالي المصروفات إذا كانت الديون جزءاً منها).
    """
    op = _q2(max(Decimal("0"), operating_expenses_sar))
    debt = _q2(max(Decimal("0"), registered_debt_expenses_sar))
    inc = _q2(max(Decimal("0"), total_income_sar))
    net = _q2(inc - op - debt)
    base = _q2(max(Decimal("0"), net))
    r = rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    zakat_amt = _q2(base * r)
    return ZakatEstimate(
        total_income_sar=inc,
        operating_expenses_sar=op,
        registered_debt_expenses_sar=debt,
        net_profit_sar=net,
        zakat_base_sar=base,
        zakat_amount_sar=zakat_amt,
        rate=r,
    )


def _nama_pricing_baseline_sar(
    service_type: str,
    hours: float | int,
    complexity_level: int,
    experience_level: str,
) -> Decimal:
    """مرجع حتمي (معدّل ساعة × ساعات × تعقيد × خبرة) — يثبّت السعر ويمنع العشوائية."""
    if hours <= 0:
        raise ValueError("hours must be > 0")
    if complexity_level < 1 or complexity_level > 5:
        raise ValueError("complexity_level must be between 1 and 5")

    base_rate_map = {
        "تطوير تطبيقات ويب": Decimal("350"),
        "تطوير تطبيقات جوال": Decimal("420"),
        "تصميم UI/UX": Decimal("280"),
        "تحليل بيانات": Decimal("400"),
        "استشارات": Decimal("500"),
        "مشروع مخصص": Decimal("320"),
    }

    experience_factor_map = {
        "Junior": Decimal("0.85"),
        "Mid": Decimal("1.00"),
        "Senior": Decimal("1.25"),
        "Expert": Decimal("1.45"),
    }

    complexity_factor = {
        1: Decimal("0.85"),
        2: Decimal("1.00"),
        3: Decimal("1.15"),
        4: Decimal("1.35"),
        5: Decimal("1.60"),
    }[complexity_level]

    base_rate = base_rate_map.get(service_type, base_rate_map["مشروع مخصص"])
    exp_factor = experience_factor_map.get(experience_level, Decimal("1.00"))

    suggested = base_rate * Decimal(str(hours)) * complexity_factor * exp_factor
    return _q2(suggested)


def calculate_nama_price(
    service_type: str,
    hours: float | int,
    complexity_level: int,
    experience_level: str,
    *,
    app_config: Mapping[str, Any] | None = None,
    display_currency: str = "SAR",
) -> Dict[str, Any]:
    """
    تسعير ذكي: مرجع حتمي + طبقة OpenAI (عند توفر المفتاح) أو Mock منطقي عربي.
    المبالغ المُرجعة بالريال السعودي للتخزين؛ العرض بالعملة المختارة في الواجهة.
    """
    from .pricing_ai import ai_pricing_or_fallback

    baseline = _nama_pricing_baseline_sar(
        service_type, hours, complexity_level, experience_level
    )
    return ai_pricing_or_fallback(
        baseline_sar=baseline,
        service_type=service_type,
        hours=hours,
        complexity_level=complexity_level,
        experience_level=experience_level,
        display_currency=display_currency,
        cfg=app_config,
    )

