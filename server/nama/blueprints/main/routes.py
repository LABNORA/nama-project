from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required
from sqlalchemy import case, false, func, literal, or_, select

from ...currency import COOKIE_NAME, normalize_currency
from ...extensions import db
from ...logic import REGISTERED_DEBT_DESCRIPTION_MARKERS, calculate_estimated_zakat
from ...models import Project, Transaction

bp = Blueprint("main", __name__)

_AR_MONTHS = (
    "يناير",
    "فبراير",
    "مارس",
    "أبريل",
    "مايو",
    "يونيو",
    "يوليو",
    "أغسطس",
    "سبتمبر",
    "أكتوبر",
    "نوفمبر",
    "ديسمبر",
)


def _month_bounds(d: date | None = None) -> tuple[date, date]:
    d = d or date.today()
    start = date(d.year, d.month, 1)
    end = date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])
    return start, end


def _iter_last_months(n: int) -> list[tuple[int, int]]:
    today = date.today()
    y, m = today.year, today.month
    out: list[tuple[int, int]] = []
    for _ in range(n):
        out.append((y, m))
        m -= 1
        if m < 1:
            m = 12
            y -= 1
    return list(reversed(out))


@bp.get("/")
def index():
    return render_template("pages/index.html")


@bp.post("/currency")
@login_required
def set_currency():
    cur = normalize_currency(request.form.get("currency"))
    session["nama_currency"] = cur
    session.modified = True
    nxt = request.form.get("next") or url_for("main.dashboard")
    if not isinstance(nxt, str) or not nxt.startswith("/") or nxt.startswith("//"):
        nxt = url_for("main.dashboard")
    resp = redirect(nxt, code=303)
    resp.set_cookie(
        COOKIE_NAME,
        cur,
        max_age=60 * 60 * 24 * 365,
        path="/",
        httponly=True,
        samesite="Lax",
        secure=bool(current_app.config.get("SESSION_COOKIE_SECURE", False)),
    )
    return resp


@bp.get("/dashboard")
@login_required
def dashboard():
    uid = current_user.id
    ms, me = _month_bounds()

    rows = db.session.execute(
        select(Transaction.kind, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == uid,
            Transaction.occurred_on >= ms,
            Transaction.occurred_on <= me,
        )
        .group_by(Transaction.kind)
    ).all()

    totals = {"income": Decimal("0.00"), "expense": Decimal("0.00")}
    for kind, total in rows:
        totals[kind] = Decimal(str(total))

    gross_profit = totals["income"] - totals["expense"]

    today_income_raw = db.session.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == uid,
            Transaction.kind == "income",
            Transaction.occurred_on == date.today(),
        )
    ).scalar_one()
    today_payments_sar = Decimal(str(today_income_raw))

    debt_conds = [
        Transaction.description.isnot(None) & Transaction.description.contains(m)
        for m in REGISTERED_DEBT_DESCRIPTION_MARKERS
    ]
    debt_filter = or_(*debt_conds) if debt_conds else false()

    debt_sum_raw = db.session.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == uid,
            Transaction.kind == "expense",
            Transaction.occurred_on >= ms,
            Transaction.occurred_on <= me,
            debt_filter,
        )
    ).scalar_one()
    registered_debt_expenses = Decimal(str(debt_sum_raw))
    if registered_debt_expenses > totals["expense"]:
        registered_debt_expenses = totals["expense"]
    operating_expenses = totals["expense"] - registered_debt_expenses
    if operating_expenses < Decimal("0"):
        operating_expenses = Decimal("0.00")

    zakat_estimate = calculate_estimated_zakat(
        totals["income"],
        operating_expenses,
        registered_debt_expenses,
    )

    purification = Decimal("0.00")
    zakat = zakat_estimate.zakat_amount_sar
    net_after = gross_profit - purification - zakat

    chart_labels: list[str] = []
    chart_income: list[float] = []
    chart_expense: list[float] = []
    for y, m in _iter_last_months(6):
        chart_labels.append(f"{_AR_MONTHS[m - 1]} {y}")
        d1 = date(y, m, 1)
        d2 = date(y, m, calendar.monthrange(y, m)[1])
        inc = db.session.execute(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.user_id == uid,
                Transaction.kind == "income",
                Transaction.occurred_on >= d1,
                Transaction.occurred_on <= d2,
            )
        ).scalar_one()
        exp = db.session.execute(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.user_id == uid,
                Transaction.kind == "expense",
                Transaction.occurred_on >= d1,
                Transaction.occurred_on <= d2,
            )
        ).scalar_one()
        chart_income.append(float(inc))
        chart_expense.append(float(exp))

    party_label = case(
        (
            or_(Transaction.counterparty.is_(None), Transaction.counterparty == ""),
            literal("عميل غير محدد"),
        ),
        else_=Transaction.counterparty,
    )
    top_counterparty_rows = db.session.execute(
        select(party_label, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == uid,
            Transaction.kind == "income",
            Transaction.occurred_on >= ms,
            Transaction.occurred_on <= me,
        )
        .group_by(party_label)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(5)
    ).all()

    top_project_rows = db.session.execute(
        select(
            Project.name,
            Project.service_type,
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .join(Transaction, Transaction.project_id == Project.id)
        .where(
            Project.user_id == uid,
            Transaction.kind == "income",
            Transaction.occurred_on >= ms,
            Transaction.occurred_on <= me,
        )
        .group_by(Project.id, Project.name, Project.service_type)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(5)
    ).all()

    max_proj = max((float(r[2]) for r in top_project_rows), default=1.0) or 1.0
    top_projects_chart = [
        {
            "name": (r[0] or "مشروع")[:42],
            "subtitle": (r[1] or "")[:32],
            "amount": float(r[2]),
            "pct": min(100.0, float(r[2]) / max_proj * 100),
        }
        for r in top_project_rows
    ]

    overdue_count = db.session.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(
            Transaction.user_id == uid,
            Transaction.kind == "income",
            Transaction.is_overdue.is_(True),
        )
    )
    overdue_count = int(overdue_count or 0)

    return render_template(
        "pages/dashboard.html",
        totals=totals,
        gross_profit=gross_profit,
        today_payments_sar=today_payments_sar,
        purification=purification,
        zakat=zakat,
        zakat_estimate=zakat_estimate,
        net_after=net_after,
        chart_labels=chart_labels,
        chart_income=chart_income,
        chart_expense=chart_expense,
        top_counterparty_rows=top_counterparty_rows,
        top_projects_chart=top_projects_chart,
        overdue_count=overdue_count,
        dashboard_month_label=f"{_AR_MONTHS[ms.month - 1]} {ms.year}",
    )
