from __future__ import annotations

from datetime import date
from decimal import Decimal

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ...currency import convert_sar_to_display, resolve_display_currency, sar_per_usd_from_config
from ...extensions import db
from ...forms import PricingForm
from ...logic import calculate_nama_price
from ...models import Customer, Project, Transaction
from ...utils import sanitize_text

bp = Blueprint("pricing", __name__, url_prefix="/pricing")


@bp.get("/")
@login_required
def page():
    form = PricingForm()
    return render_template("pages/pricing.html", form=form, result=None)


@bp.post("/calculate")
@login_required
def calculate():
    form = PricingForm()
    if not form.validate_on_submit():
        return render_template("pages/pricing.html", form=form, result=None), 400

    result = calculate_nama_price(
        service_type=form.service_type.data,
        hours=form.hours.data,
        complexity_level=int(form.complexity_level.data),
        experience_level=form.experience_level.data,
        app_config=dict(current_app.config),
        display_currency=resolve_display_currency(),
    )

    if form.accept_price.data:
        try:
            amt = Decimal(str(result["suggested_price"]))
            rationale = sanitize_text(result.get("rationale_ar"), max_len=280)
            svc = form.service_type.data or "خدمة"
            proj_name = f"{svc[:72]} — {date.today().isoformat()}"
            proj = Project(
                user_id=current_user.id,
                name=proj_name[:160],
                service_type=svc[:120] if svc else None,
                notes=rationale,
            )
            db.session.add(proj)
            db.session.flush()
            bits = [
                "اعتماد تسعير ذكاء اصطناعي",
                f"ساعات: {form.hours.data}",
                f"تعقيد: {form.complexity_level.data}",
                f"خبرة: {form.experience_level.data}",
            ]
            if rationale:
                bits.append(rationale[:180])
            desc = sanitize_text(" — ".join(bits), max_len=300) or "اعتماد تسعير ذكي"

            cust_name = sanitize_text(form.customer_full_name.data, max_len=120)
            cust_phone = sanitize_text(form.customer_phone.data, max_len=40)
            dur_note = sanitize_text(form.service_duration_note.data, max_len=160)
            customer_row = None
            if cust_name and cust_name.strip():
                customer_row = Customer(
                    user_id=current_user.id,
                    full_name=cust_name.strip()[:120],
                    phone=(cust_phone.strip()[:40] if cust_phone else None) or None,
                    service_type=svc[:120] if svc else None,
                    duration_note=(dur_note[:160] if dur_note else None),
                    ai_quoted_sar=amt,
                    amount_paid_sar=Decimal("0.00"),
                    notes=rationale,
                )
                db.session.add(customer_row)
                db.session.flush()
                if dur_note:
                    desc = sanitize_text(f"{desc} — مدة متوقعة: {dur_note[:120]}", max_len=300)

            tx = Transaction(
                user_id=current_user.id,
                project_id=proj.id,
                customer_id=(customer_row.id if customer_row else None),
                kind="income",
                amount=amt,
                occurred_on=date.today(),
                description=desc,
                counterparty=(customer_row.full_name if customer_row else None),
                is_overdue=False,
                due_on=None,
            )
            db.session.add(tx)
            db.session.commit()
            if customer_row:
                flash(
                    "تم حفظ المشروع والدخل، وإنشاء ملف العميل في «العملاء» مع ربط العملية — يمكنك متابعة المدفوعات من هناك.",
                    "success",
                )
            else:
                flash("تم حفظ المشروع وإضافة السعر كدخل في حسابك — راجع لوحة القيادة والتحصيل.", "success")
        except Exception:
            db.session.rollback()
            flash("تعذر حفظ الاعتماد في قاعدة البيانات.", "danger")

    return render_template("pages/pricing.html", form=form, result=result)


@bp.post("/api/calculate")
@login_required
def api_calculate():
    payload = request.get_json(silent=True) or {}
    result = calculate_nama_price(
        service_type=str(payload.get("service_type", "مشروع مخصص")),
        hours=float(payload.get("hours", 1)),
        complexity_level=int(payload.get("complexity_level", 2)),
        experience_level=str(payload.get("experience_level", "Mid")),
        app_config=dict(current_app.config),
        display_currency=resolve_display_currency(),
    )
    rate = sar_per_usd_from_config(current_app.config)
    cur = resolve_display_currency()
    sp = Decimal(str(result["suggested_price"]))
    enp = Decimal(str(result["expected_net_profit"]))
    display = {
        "currency": cur,
        "suggested_price": float(convert_sar_to_display(sp, cur, rate)),
        "expected_net_profit": float(convert_sar_to_display(enp, cur, rate)),
        "profit_margin_percent": result["profit_margin_percent"],
    }
    return jsonify({"user_id": current_user.id, **result, "display": display})

