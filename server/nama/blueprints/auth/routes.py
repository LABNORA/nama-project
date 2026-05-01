from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required, login_user, logout_user

from ...extensions import db, limiter
from ...forms import LoginForm, RegisterForm
from ...models import User

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.get("/register")
@limiter.limit("10 per hour")
def register():
    form = RegisterForm()
    return render_template("auth/register.html", form=form)


@bp.post("/register")
@limiter.limit("10 per hour")
def register_post():
    form = RegisterForm()
    if not form.validate_on_submit():
        return render_template("auth/register.html", form=form), 400

    email = form.email.data.lower().strip()
    exists = db.session.execute(db.select(User).filter_by(email=email)).scalar_one_or_none()
    if exists:
        flash("هذا البريد مسجل مسبقاً.", "warning")
        return render_template("auth/register.html", form=form), 400

    user = User(email=email, full_name=form.full_name.data.strip())
    user.set_password(form.password.data)
    db.session.add(user)
    db.session.commit()

    login_user(user)
    flash("تم إنشاء الحساب وتسجيل الدخول بنجاح.", "success")
    return redirect(url_for("main.dashboard"))


@bp.get("/login")
@limiter.limit("20 per hour")
def login():
    form = LoginForm()
    return render_template("auth/login.html", form=form)


@bp.post("/login")
@limiter.limit("20 per hour")
def login_post():
    form = LoginForm()
    if not form.validate_on_submit():
        return render_template("auth/login.html", form=form), 400

    email = form.email.data.lower().strip()
    user = db.session.execute(db.select(User).filter_by(email=email)).scalar_one_or_none()
    if not user or not user.check_password(form.password.data):
        flash("بيانات الدخول غير صحيحة.", "danger")
        return render_template("auth/login.html", form=form), 401

    login_user(user, remember=False)
    flash("تم تسجيل الدخول بنجاح.", "success")
    next_url = request.args.get("next")
    return redirect(next_url or url_for("main.dashboard"))


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("تم تسجيل الخروج.", "info")
    return redirect(url_for("auth.login"))

