from __future__ import annotations

from decimal import Decimal

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from ...extensions import db
from ...forms import CustomerForm
from ...models import Customer, Transaction
from ...utils import sanitize_text

bp = Blueprint("customers", __name__, url_prefix="/customers")


def _get_customer_or_404(cid: int) -> Customer:
    c = db.session.get(Customer, cid)
    if c is None or c.user_id != current_user.id:
        abort(404)
    return c


@bp.get("/")
@login_required
def list_customers():
    rows = db.session.scalars(
        select(Customer).where(Customer.user_id == current_user.id).order_by(Customer.updated_at.desc())
    ).all()
    return render_template("pages/customers.html", customers=rows)


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add_customer():
    form = CustomerForm()
    if form.validate_on_submit():
        c = Customer(
            user_id=current_user.id,
            full_name=(form.full_name.data or "").strip()[:120],
            phone=sanitize_text(form.phone.data, max_len=40),
            service_type=sanitize_text(form.service_type.data, max_len=120),
            duration_note=sanitize_text(form.duration_note.data, max_len=160),
            ai_quoted_sar=form.ai_quoted_sar.data if form.ai_quoted_sar.data is not None else Decimal("0"),
            amount_paid_sar=form.amount_paid_sar.data if form.amount_paid_sar.data is not None else Decimal("0"),
            notes=sanitize_text(form.notes.data, max_len=2000),
        )
        db.session.add(c)
        db.session.commit()
        flash("تم إضافة العميل.", "success")
        return redirect(url_for("customers.customer_detail", cid=c.id))
    return render_template("pages/customer_form.html", form=form, title="إضافة عميل")


@bp.route("/<int:cid>", methods=["GET", "POST"])
@login_required
def customer_detail(cid: int):
    c = _get_customer_or_404(cid)
    form = CustomerForm(obj=c)
    if form.validate_on_submit():
        c.full_name = (form.full_name.data or "").strip()[:120]
        c.phone = sanitize_text(form.phone.data, max_len=40)
        c.service_type = sanitize_text(form.service_type.data, max_len=120)
        c.duration_note = sanitize_text(form.duration_note.data, max_len=160)
        c.ai_quoted_sar = form.ai_quoted_sar.data if form.ai_quoted_sar.data is not None else Decimal("0")
        c.amount_paid_sar = form.amount_paid_sar.data if form.amount_paid_sar.data is not None else Decimal("0")
        c.notes = sanitize_text(form.notes.data, max_len=2000)
        db.session.commit()
        flash("تم تحديث بيانات العميل.", "success")
        return redirect(url_for("customers.customer_detail", cid=c.id))

    tx_rows = db.session.scalars(
        select(Transaction)
        .where(Transaction.user_id == current_user.id, Transaction.customer_id == c.id)
        .order_by(Transaction.occurred_on.desc())
        .limit(30)
    ).all()
    return render_template("pages/customer_detail.html", customer=c, form=form, tx_rows=tx_rows)
