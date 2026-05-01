from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Optional
from urllib.parse import quote

import bleach


_AR_SAFE_TEXT = re.compile(r"[^\w\s\u0600-\u06FF\-\.\,\(\)\[\]\+\/\:\@\#\!\؟\،\؛]+", re.UNICODE)


def get_or_create_default_project(user_id: int):
    """مشروع افتراضي لربط المعاملات السريعة (تحصيل) بمستخدم."""
    from sqlalchemy import select

    from .extensions import db
    from .models import Project

    name = "عام — التحصيل"
    existing = db.session.scalar(select(Project).where(Project.user_id == user_id, Project.name == name))
    if existing:
        return existing
    p = Project(user_id=user_id, name=name, service_type=None, notes=None)
    db.session.add(p)
    db.session.commit()
    return p


def _normalize_whatsapp_e164_sa(digits: str) -> str | None:
    """يطبع رقم واتساب بصيغة E.164 بدون + للـ wa.me (يدعم 966 و 967)."""
    if not digits or len(digits) < 9:
        return None
    d = digits
    if d.startswith("967"):
        core = d[3:]
        if core.startswith("0"):
            core = core[1:]
        if len(core) == 9 and core.startswith("7"):
            return "967" + core
        return None
    if d.startswith("966"):
        core = d[3:]
        if core.startswith("0"):
            core = core[1:]
        if len(core) == 9 and core.startswith("5"):
            return "966" + core
        return None
    if d.startswith("0") and len(d) >= 10 and d[1] == "7":
        # Yemen local (07xxxxxxxx)
        core = d[1:]
        if len(core) == 9 and core.startswith("7"):
            return "967" + core
        return None
    if d.startswith("0") and len(d) >= 10 and d[1] == "5":
        return "966" + d[1:]
    if len(d) == 9 and d.startswith("7"):
        return "967" + d
    if len(d) == 9 and d.startswith("5"):
        return "966" + d
    if len(d) == 10 and d.startswith("5"):
        return "966" + d
    return None


def extract_whatsapp_phone_e164(counterparty: str | None, description: str | None) -> str | None:
    """يستخرج أول رقم جوال مناسب لواتساب (966/967) من الاسم أو الوصف."""
    for text in (counterparty, description):
        if not text:
            continue
        for m in re.finditer(r"[\d+\s().-]{10,}", text):
            d = re.sub(r"\D", "", m.group(0))
            if len(d) < 9:
                continue
            n = _normalize_whatsapp_e164_sa(d)
            if n:
                return n
        d = re.sub(r"\D", "", text)
        if len(d) >= 9:
            n = _normalize_whatsapp_e164_sa(d)
            if n:
                return n
    return None


def build_whatsapp_overdue_reminder_url(
    *,
    counterparty: str | None,
    amount_sar: Decimal,
    due_on: date | None,
    description: str | None,
    display_currency: str,
    sar_per_usd: Decimal,
    phone_hint: str | None = None,
) -> str:
    """رسالة تذكير احترافية + رابط wa.me عند توفر رقم، وإلا api.whatsapp.com/send."""
    from .currency import convert_sar_to_display, currency_suffix_ar, normalize_currency

    cur = normalize_currency(display_currency)
    a = amount_sar if isinstance(amount_sar, Decimal) else Decimal(str(amount_sar))
    shown = convert_sar_to_display(a, cur, sar_per_usd)
    suffix = currency_suffix_ar(cur)
    amount_line = f"{shown:,.2f} {suffix}"

    cp_digits = sum(1 for c in (counterparty or "") if c.isdigit())
    if counterparty and cp_digits < 8:
        greet_name = counterparty.strip()[:80]
    else:
        greet_name = "فضيلتكم"

    due_txt = due_on.isoformat() if due_on else "غير محدد في السجل"
    desc_line = ""
    if description and description.strip():
        desc_line = f"\nالمرجع: {description.strip()[:200]}"

    body = (
        f"السلام عليكم ورحمة الله وبركاته، {greet_name}،\n\n"
        f"نود تذكيركم لطفاً بمستحقات مستحقة لصالحنا قدرها {amount_line} "
        f"(المبلغ المخزَّن بالريال ويُعرض بعملتكم المختارة في النظام).\n"
        f"تاريخ الاستحقاق المسجّل: {due_txt}.{desc_line}\n\n"
        f"نرجو ترتيب السداد في أقرب وقت ممكن. وفي حال تم السداد نعتذر عن الإزعاج.\n\n"
        f"مع فائق الشكر والتقدير،\nفريق نماء / برايس وايز"
    )
    q = quote(body, safe="")

    phone = None
    if phone_hint:
        d = re.sub(r"\D", "", phone_hint)
        phone = _normalize_whatsapp_e164_sa(d)
    if not phone:
        phone = extract_whatsapp_phone_e164(counterparty, description)
    if phone:
        return f"https://wa.me/{phone}?text={q}"
    return f"https://api.whatsapp.com/send?text={q}"


def build_whatsapp_customer_contact_url(
    *,
    full_name: str,
    phone: str | None,
    service_type: str | None,
    duration_note: str | None,
    ai_quoted_sar: Decimal,
    amount_paid_sar: Decimal,
    balance_sar: Decimal,
    display_currency: str,
    sar_per_usd: Decimal,
) -> str:
    """رابط واتساب لمراسلة عميل مع ملخص المشروع والمبالغ."""
    from .currency import convert_sar_to_display, currency_suffix_ar, normalize_currency

    cur = normalize_currency(display_currency)
    suffix = currency_suffix_ar(cur)
    rate = sar_per_usd

    def _show(x: Decimal) -> str:
        d = x if isinstance(x, Decimal) else Decimal(str(x))
        shown = convert_sar_to_display(d, cur, rate)
        return f"{shown:,.2f} {suffix}"

    svc = (service_type or "—").strip()[:120]
    dur = (duration_note or "—").strip()[:120]
    greet = (full_name or "فضيلتكم").strip()[:80]

    body = (
        f"السلام عليكم ورحمة الله، {greet}،\n\n"
        f"نود التواصل بخصوص الخدمة: {svc}\n"
        f"المدة المتوقعة (حسب السجل): {dur}\n\n"
        f"مبلغ التسعير (مرجع): {_show(ai_quoted_sar)}\n"
        f"المدفوع حتى الآن: {_show(amount_paid_sar)}\n"
        f"المتبقي: {_show(balance_sar)}\n\n"
        f"مع الشكر،\nفريق نماء / برايس وايز"
    )
    q = quote(body, safe="")
    if phone:
        d = re.sub(r"\D", "", phone)
        n = _normalize_whatsapp_e164_sa(d)
        if n:
            return f"https://wa.me/{n}?text={q}"
    return f"https://api.whatsapp.com/send?text={q}"


def sanitize_text(value: Optional[str], *, max_len: int = 300) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    value = value[:max_len]
    value = bleach.clean(value, tags=[], attributes={}, strip=True)
    value = _AR_SAFE_TEXT.sub("", value)
    return value

