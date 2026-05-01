from __future__ import annotations

import json
import os
import re
from decimal import Decimal
from typing import Any, Mapping

from .currency import convert_sar_to_display, normalize_currency, sar_per_usd_from_config

# ── OpenAI (اختياري عند تثبيت الحزمة ووجود المفتاح) ───────────────────────────
try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None  # type: ignore[misc, assignment]


def _sar_per_usd(cfg: Mapping[str, Any] | None) -> Decimal:
    if not cfg:
        return Decimal("3.75")
    return sar_per_usd_from_config(cfg)


def _format_amount_for_locale(amount_sar: Decimal, display_currency: str, cfg: Mapping[str, Any] | None) -> str:
    cur = normalize_currency(display_currency)
    rate = _sar_per_usd(cfg)
    shown = convert_sar_to_display(amount_sar, cur, rate)
    if cur == "USD":
        return f"{shown:,.2f} USD (تحويل تقريبي)"
    return f"{shown:,.2f} ر.س"


def build_mock_rationale_ar(
    *,
    service_type: str,
    hours: float | int,
    complexity_level: int,
    experience_level: str,
    baseline_sar: Decimal,
    suggested_sar: Decimal,
    display_currency: str,
    cfg: Mapping[str, Any] | None,
) -> str:
    """تبرير عربي حتمي من المدخلات والمرجع — ليس عشوائياً."""
    disp = normalize_currency(display_currency)
    b_disp = _format_amount_for_locale(baseline_sar, disp, cfg)
    s_disp = _format_amount_for_locale(suggested_sar, disp, cfg)
    exp_names = {"Junior": "مبتدئ", "Mid": "متوسط", "Senior": "خبير", "Expert": "محترف"}
    exp_ar = exp_names.get(experience_level, experience_level)
    adj = suggested_sar - baseline_sar
    adj_txt = ""
    adj_f = float(adj)
    if abs(adj_f) < 0.005:
        adj_txt = "السعر المقترح يطابق المرجع الحسابي الداخلي."
    elif adj_f > 0:
        adj_txt = (
            f"زيادة طفيفة عن المرجع ({b_disp}) بمقدار {adj_f:,.2f} ر.س لاستيعاب مخاطر التعقيد والخبرة."
        )
    else:
        adj_txt = (
            f"تخفيض طفيف عن المرجع ({b_disp}) بمقدار {abs(adj_f):,.2f} ر.س لتحسين تنافسية العرض."
        )
    return (
        f"لخدمة «{service_type}» وبمقدار {hours} ساعة عمل متوقعة، ومستوى تعقيد {complexity_level} من 5، "
        f"ومستوى خبرة {exp_ar}، نستند إلى معدل ساعة مرجعي مضروباً في عوامل التعقيد والخبرة. "
        f"{adj_txt} "
        f"السعر المعروض للمستخدم: {s_disp} (المخزن في النظام بالريال السعودي). "
        f"صافي الربح يفترض خصم 15% تكاليف تشغيل تقريبية."
    )


def _clamp_suggested_to_band(suggested: Decimal, baseline: Decimal) -> Decimal:
    low = (baseline * Decimal("0.85")).quantize(Decimal("0.01"))
    high = (baseline * Decimal("1.15")).quantize(Decimal("0.01"))
    if suggested < low:
        return low
    if suggested > high:
        return high
    return suggested.quantize(Decimal("0.01"))


def _parse_openai_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                return None
        return None


def run_openai_pricing(
    *,
    baseline_sar: Decimal,
    service_type: str,
    hours: float | int,
    complexity_level: int,
    experience_level: str,
    display_currency: str,
    cfg: Mapping[str, Any],
) -> dict[str, Any] | None:
    if OpenAI is None:
        return None
    key = (os.getenv("OPENAI_API_KEY") or "").strip()
    if not key:
        return None
    model = str(
        os.getenv("OPENAI_MODEL") or (cfg.get("OPENAI_MODEL") if cfg else None) or "gpt-4o-mini"
    ).strip()
    client = OpenAI(api_key=key)
    cur = normalize_currency(display_currency)
    baseline_f = float(baseline_sar)
    sys_prompt = (
        "أنت مستشار تسعير لمشاريع تقنية في السوق السعودي. "
        "أعد فقط كائناً JSON صالحاً بالمفاتيح: suggested_price_sar (رقم)، "
        "expected_net_profit_sar (رقم، بعد خصم ~15% تكاليف تشغيل من suggested_price_sar)، "
        "profit_margin_percent (رقم)، rationale_ar (نص عربي 2-5 جمل منطقي ومهني). "
        "يجب أن يكون suggested_price_sar ضمن نطاق معقول حول المرجع المعطى (تقريباً ±15%) ما لم تذكر سبباً واضحاً في rationale_ar. "
        "لا تستخدم أرقاماً عشوائية بعيدة عن المرجع."
    )
    user_prompt = (
        f"المرجع الحسابي الداخلي بالريال: {baseline_f:.2f} SAR.\n"
        f"نوع الخدمة: {service_type}\n"
        f"الساعات: {hours}\n"
        f"التعقيد 1-5: {complexity_level}\n"
        f"الخبرة: {experience_level}\n"
        f"المستخدم يعرض المبالغ حالياً بعملة: {cur}\n"
        f"اشرح التسعير بالعربية الفصحى المبسطة للأعمال."
    )
    try:
        resp = client.chat.completions.create(
            model=model,
            temperature=0.35,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        raw = (resp.choices[0].message.content or "").strip()
        data = _parse_openai_json(raw)
        if not data:
            return None
        sp = Decimal(str(data.get("suggested_price_sar", baseline_f)))
        if sp <= 0:
            sp = baseline_sar
        sp = _clamp_suggested_to_band(sp, baseline_sar)
        enp = Decimal(str(data.get("expected_net_profit_sar", float(sp) * 0.85)))
        if enp < 0:
            enp = Decimal("0")
        if enp > sp:
            enp = (sp * Decimal("0.85")).quantize(Decimal("0.01"))
        enp = enp.quantize(Decimal("0.01"))
        pm = (enp / sp * Decimal("100")).quantize(Decimal("0.01")) if sp > 0 else Decimal("0")
        if not rationale:
            rationale = build_mock_rationale_ar(
                service_type=service_type,
                hours=hours,
                complexity_level=complexity_level,
                experience_level=experience_level,
                baseline_sar=baseline_sar,
                suggested_sar=sp,
                display_currency=display_currency,
                cfg=cfg,
            )
        return {
            "suggested_price": float(sp),
            "expected_net_profit": float(enp),
            "profit_margin_percent": float(pm),
            "rationale_ar": rationale,
            "pricing_engine": "openai",
            "baseline_reference_sar": float(baseline_sar),
        }
    except Exception:
        return None


def run_mock_pricing(
    *,
    baseline_sar: Decimal,
    service_type: str,
    hours: float | int,
    complexity_level: int,
    experience_level: str,
    display_currency: str,
    cfg: Mapping[str, Any] | None,
) -> dict[str, Any]:
    sp = baseline_sar.quantize(Decimal("0.01"))
    enp = (sp * Decimal("0.85")).quantize(Decimal("0.01"))
    pm = ((enp / sp) * Decimal("100")).quantize(Decimal("0.01")) if sp > 0 else Decimal("0")
    rationale = build_mock_rationale_ar(
        service_type=service_type,
        hours=hours,
        complexity_level=complexity_level,
        experience_level=experience_level,
        baseline_sar=baseline_sar,
        suggested_sar=sp,
        display_currency=display_currency,
        cfg=cfg,
    )
    return {
        "suggested_price": float(sp),
        "expected_net_profit": float(enp),
        "profit_margin_percent": float(pm),
        "rationale_ar": rationale,
        "pricing_engine": "mock",
        "baseline_reference_sar": float(baseline_sar),
    }


def ai_pricing_or_fallback(
    *,
    baseline_sar: Decimal,
    service_type: str,
    hours: float | int,
    complexity_level: int,
    experience_level: str,
    display_currency: str,
    cfg: Mapping[str, Any] | None,
) -> dict[str, Any]:
    force_mock = (os.getenv("NAMA_AI_PRICING_FORCE_MOCK") or "").strip().lower() in ("1", "true", "yes")
    had_key = bool((os.getenv("OPENAI_API_KEY") or "").strip())
    if not force_mock and cfg is not None:
        oa = run_openai_pricing(
            baseline_sar=baseline_sar,
            service_type=service_type,
            hours=hours,
            complexity_level=complexity_level,
            experience_level=experience_level,
            display_currency=display_currency,
            cfg=cfg,
        )
        if oa:
            return oa
    out = run_mock_pricing(
        baseline_sar=baseline_sar,
        service_type=service_type,
        hours=hours,
        complexity_level=complexity_level,
        experience_level=experience_level,
        display_currency=display_currency,
        cfg=cfg,
    )
    if had_key and not force_mock:
        out["pricing_engine"] = "fallback"
        out["rationale_ar"] = (
            "تعذر الاتصال بنموذج الذكاء الاصطناعي أو parsing الاستجابة؛ عُرض التقدير المرجعي المنطقي. "
            + out["rationale_ar"]
        )
    return out
