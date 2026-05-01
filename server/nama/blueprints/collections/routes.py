from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from ...extensions import db
from ...forms import TransactionForm
from ...models import Customer, Transaction
from ...utils import get_or_create_default_project, sanitize_text

bp = Blueprint("collections", __name__, url_prefix="/collections")


def _transaction_form_with_customers() -> TransactionForm:
    custs = db.session.scalars(
        select(Customer).where(Customer.user_id == current_user.id).order_by(Customer.full_name.asc())
    ).all()
    form = TransactionForm()
    form.customer_id.choices = [(0, "— بدون ربط —")] + [(c.id, (c.full_name or "")[:60]) for c in custs]
    return form


@bp.get("/")
@login_required
def page():
    # Show invoices/receivables-like items: we treat 'income' with due dates and overdue flag
    overdue_rows = db.session.execute(
        db.select(Transaction)
        .where(
            Transaction.user_id == current_user.id,
            Transaction.kind == "income",
            Transaction.is_overdue.is_(True),
        )
        .order_by(Transaction.due_on.asc().nulls_last(), Transaction.occurred_on.desc())
        .limit(25)
    ).scalars().all()

    upcoming_rows = db.session.execute(
        db.select(Transaction)
        .where(
            Transaction.user_id == current_user.id,
            Transaction.kind == "income",
            Transaction.is_overdue.is_(False),
            Transaction.due_on.is_not(None),
            Transaction.due_on <= (date.today() + timedelta(days=30)),
        )
        .order_by(Transaction.due_on.asc())
        .limit(25)
    ).scalars().all()

    form = _transaction_form_with_customers()
    return render_template("pages/collections.html", overdue_rows=overdue_rows, upcoming_rows=upcoming_rows, form=form)


@bp.post("/add")
@login_required
def add():
    form = _transaction_form_with_customers()
    if not form.validate_on_submit():
        flash("تحقق من الحقول المدخلة.", "danger")
        return redirect(url_for("collections.page"))

    cid = form.customer_id.data
    customer_id = int(cid) if cid and int(cid) > 0 else None
    counterparty = sanitize_text(form.counterparty.data, max_len=140)
    if customer_id:
        cust = db.session.get(Customer, customer_id)
        if cust is None or cust.user_id != current_user.id:
            customer_id = None
        elif not (counterparty and counterparty.strip()):
            counterparty = cust.full_name

    proj = get_or_create_default_project(current_user.id)
    tx = Transaction(
        user_id=current_user.id,
        project_id=proj.id,
        customer_id=customer_id,
        kind=form.kind.data,
        amount=form.amount.data,
        occurred_on=form.occurred_on.data or date.today(),
        counterparty=counterparty,
        description=sanitize_text(form.description.data, max_len=300),
        is_overdue=bool(form.is_overdue.data),
        due_on=form.due_on.data,
    )
    db.session.add(tx)
    db.session.commit()

    flash("تم حفظ العملية في التحصيل بنجاح.", "success")
    return redirect(url_for("collections.page"))

