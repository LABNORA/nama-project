from __future__ import annotations

import os

from flask import Flask
from flask_talisman import Talisman

from .config import DevConfig, ProdConfig
from .currency import currency_suffix_ar, normalize_currency, resolve_display_currency, sar_per_usd_from_config
from .extensions import csrf, db, limiter, login_manager

try:
    from dotenv import load_dotenv  # type: ignore
except Exception:  # pragma: no cover
    def load_dotenv(*_args, **_kwargs):  # type: ignore
        return False


def create_app() -> Flask:
    load_dotenv()

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src")),
        static_url_path="/static",
    )

    env = os.getenv("FLASK_ENV", "development").lower()
    app.config.from_object(ProdConfig if env == "production" else DevConfig)

    db.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    # Security headers + CSP (helps mitigate XSS)
    csp = {
        "default-src": ["'self'"],
        "img-src": ["'self'", "data:"],
        "style-src": ["'self'", "'unsafe-inline'", "https://fonts.googleapis.com"],
        "font-src": ["'self'", "https://fonts.gstatic.com", "data:"],
        "script-src": ["'self'", "'unsafe-inline'", "https://cdn.jsdelivr.net"],
    }
    Talisman(app, content_security_policy=csp, force_https=False)

    @app.context_processor
    def inject_asset_version():
        try:
            css_path = os.path.join(app.static_folder, "output.css")
            v = int(os.path.getmtime(css_path))
        except Exception:
            v = 1
        cur = resolve_display_currency()
        rate = sar_per_usd_from_config(app.config)
        return {
            "asset_version": v,
            "display_currency": cur,
            "currency_suffix": currency_suffix_ar(cur),
            "sar_per_usd": rate,
        }

    @app.template_filter("nama_money")
    def nama_money_filter(amount, currency_override=None):
        """يحوّل مبلغاً مخزناً بالريال للعرض حسب العملة المختارة.

        يمكن تمرير `display_currency` من القالب: `{{ x | nama_money(display_currency) }}`
        لضمان مطابقة العرض لحالة المبدّل في نفس الاستجابة.
        """
        from decimal import Decimal

        from .currency import convert_sar_to_display

        if amount is None:
            return "—"
        cur = (
            normalize_currency(currency_override)
            if currency_override is not None
            else resolve_display_currency()
        )
        rate = sar_per_usd_from_config(app.config)
        d = amount if isinstance(amount, Decimal) else Decimal(str(amount))
        shown = convert_sar_to_display(d, cur, rate)
        num = f"{shown:,.2f}"
        return f"{num} {currency_suffix_ar(cur)}"

    @app.template_filter("whatsapp_reminder_url")
    def whatsapp_reminder_url_filter(tx):
        """رابط واتساب لتذكير بالفاتورة المتأخرة (Transaction)."""
        from decimal import Decimal

        from flask import current_app

        from .utils import build_whatsapp_overdue_reminder_url

        amt = getattr(tx, "amount", None)
        d = amt if isinstance(amt, Decimal) else Decimal(str(amt))
        phone_hint = None
        cust = getattr(tx, "customer", None)
        if cust is not None and getattr(cust, "phone", None):
            phone_hint = cust.phone
        return build_whatsapp_overdue_reminder_url(
            counterparty=getattr(tx, "counterparty", None),
            amount_sar=d,
            due_on=getattr(tx, "due_on", None),
            description=getattr(tx, "description", None),
            display_currency=resolve_display_currency(),
            sar_per_usd=sar_per_usd_from_config(current_app.config),
            phone_hint=phone_hint,
        )

    @app.template_filter("customer_whatsapp_url")
    def customer_whatsapp_url_filter(customer):
        """رابط واتساب لملف عميل (Customer)."""
        from decimal import Decimal

        from flask import current_app

        from .utils import build_whatsapp_customer_contact_url

        bal = getattr(customer, "balance_sar", None)
        if bal is None:
            q = Decimal(str(getattr(customer, "ai_quoted_sar", 0) or 0))
            p = Decimal(str(getattr(customer, "amount_paid_sar", 0) or 0))
            bal = q - p
        return build_whatsapp_customer_contact_url(
            full_name=getattr(customer, "full_name", "") or "",
            phone=getattr(customer, "phone", None),
            service_type=getattr(customer, "service_type", None),
            duration_note=getattr(customer, "duration_note", None),
            ai_quoted_sar=Decimal(str(getattr(customer, "ai_quoted_sar", 0) or 0)),
            amount_paid_sar=Decimal(str(getattr(customer, "amount_paid_sar", 0) or 0)),
            balance_sar=bal if isinstance(bal, Decimal) else Decimal(str(bal)),
            display_currency=resolve_display_currency(),
            sar_per_usd=sar_per_usd_from_config(current_app.config),
        )

    from .blueprints.auth.routes import bp as auth_bp
    from .blueprints.customers.routes import bp as customers_bp
    from .blueprints.collections.routes import bp as collections_bp
    from .blueprints.main.routes import bp as main_bp
    from .blueprints.pricing.routes import bp as pricing_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(pricing_bp)
    app.register_blueprint(collections_bp)
    app.register_blueprint(customers_bp)

    with app.app_context():
        from . import models  # noqa: F401
        from .db_migrate import run_lightweight_migrations

        db.create_all()
        run_lightweight_migrations()

    return app

