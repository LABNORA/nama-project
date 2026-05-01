from __future__ import annotations

from datetime import datetime, date
from decimal import Decimal
from typing import Optional

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


class FinancialMixin:
    purification_enabled = db.Column(db.Boolean, nullable=False, default=False)
    zakat_enabled = db.Column(db.Boolean, nullable=False, default=False)

    purified_amount = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    zakat_rate = db.Column(db.Numeric(6, 4), nullable=False, default=Decimal("0.0250"))
    zakat_amount = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))


class User(db.Model, UserMixin, FinancialMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, index=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    projects = db.relationship("Project", back_populates="user", cascade="all, delete-orphan")
    customers = db.relationship("Customer", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id: str) -> Optional[User]:
    if not user_id.isdigit():
        return None
    return db.session.get(User, int(user_id))


class Project(db.Model, FinancialMixin):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)

    name = db.Column(db.String(160), nullable=False)
    service_type = db.Column(db.String(120), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User", back_populates="projects")
    transactions = db.relationship("Transaction", back_populates="project", cascade="all, delete-orphan")

    __table_args__ = (
        db.Index("ix_projects_user_id_created_at", "user_id", "created_at"),
    )


class Customer(db.Model):
    """ملف عميل مرتبط بالمستخدم — تسعير AI، المدفوعات، والرصيد."""

    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)

    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40), nullable=True)
    service_type = db.Column(db.String(120), nullable=True)
    duration_note = db.Column(db.String(160), nullable=True)

    ai_quoted_sar = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    amount_paid_sar = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = db.relationship("User", back_populates="customers")
    transactions = db.relationship("Transaction", back_populates="customer")

    __table_args__ = (db.Index("ix_customers_user_created", "user_id", "created_at"),)

    @property
    def balance_sar(self) -> Decimal:
        q = self.ai_quoted_sar or Decimal("0")
        p = self.amount_paid_sar or Decimal("0")
        return Decimal(str(q)) - Decimal(str(p))


class Transaction(db.Model, FinancialMixin):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="SET NULL"), index=True, nullable=True)

    # 'income' or 'expense'
    kind = db.Column(db.String(10), nullable=False)

    amount = db.Column(db.Numeric(12, 2), nullable=False)
    occurred_on = db.Column(db.Date, nullable=False, default=date.today)

    counterparty = db.Column(db.String(140), nullable=True)  # العميل/المورد
    description = db.Column(db.String(300), nullable=True)

    is_overdue = db.Column(db.Boolean, nullable=False, default=False)
    due_on = db.Column(db.Date, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    project = db.relationship("Project", back_populates="transactions")
    customer = db.relationship("Customer", back_populates="transactions")

    __table_args__ = (
        db.CheckConstraint("kind IN ('income','expense')", name="ck_transactions_kind"),
        db.Index("ix_transactions_user_project_date", "user_id", "project_id", "occurred_on"),
    )

