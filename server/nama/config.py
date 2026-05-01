from __future__ import annotations

import os
import secrets


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_urlsafe(32)

    # عرض USD: المبالغ المخزنة بالريال تُقسم على هذا السعر (كم ريال لكل 1 دولار)
    SAR_PER_USD = os.getenv("SAR_PER_USD", "3.75")

    # تسعير AI (اختياري): OPENAI_API_KEY، OPENAI_MODEL، NAMA_AI_PRICING_FORCE_MOCK=1 للوضع المحلي
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or "sqlite:///nama.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"

    WTF_CSRF_TIME_LIMIT = None

    # Rate limiting (Flask-Limiter)
    RATELIMIT_DEFAULT = "200 per day;50 per hour"


class DevConfig(Config):
    DEBUG = True
    TEMPLATES_AUTO_RELOAD = True
    SEND_FILE_MAX_AGE_DEFAULT = 0


class ProdConfig(Config):
    DEBUG = False

