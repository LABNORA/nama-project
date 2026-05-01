from __future__ import annotations

from datetime import date
from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import BooleanField, DateField, DecimalField, IntegerField, PasswordField, SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional


class RegisterForm(FlaskForm):
    full_name = StringField("الاسم", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("البريد الإلكتروني", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField("كلمة المرور", validators=[DataRequired(), Length(min=8, max=128)])


class LoginForm(FlaskForm):
    email = StringField("البريد الإلكتروني", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField("كلمة المرور", validators=[DataRequired(), Length(min=8, max=128)])


class PricingForm(FlaskForm):
    service_type = SelectField(
        "نوع الخدمة",
        choices=[
            ("تطوير تطبيقات ويب", "تطوير تطبيقات ويب"),
            ("تطوير تطبيقات جوال", "تطوير تطبيقات جوال"),
            ("تصميم UI/UX", "تصميم UI/UX"),
            ("تحليل بيانات", "تحليل بيانات"),
            ("استشارات", "استشارات"),
            ("مشروع مخصص", "مشروع مخصص (حدد التفاصيل مع العميل)"),
        ],
        validators=[DataRequired()],
    )
    hours = IntegerField("عدد الساعات", validators=[DataRequired(), NumberRange(min=1, max=10000)])
    complexity_level = SelectField(
        "مستوى التعقيد",
        choices=[("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("5", "5")],
        validators=[DataRequired()],
    )
    experience_level = SelectField(
        "مستوى الخبرة",
        choices=[
            ("Junior", "مبتدئ (Junior)"),
            ("Mid", "متوسط (Mid)"),
            ("Senior", "خبير (Senior)"),
            ("Expert", "محترف (Expert)"),
        ],
        validators=[DataRequired()],
    )
    accept_price = BooleanField("اعتماد السعر")
    customer_full_name = StringField("اسم العميل (اختياري)", validators=[Optional(), Length(max=120)])
    customer_phone = StringField("جوال واتساب (اختياري)", validators=[Optional(), Length(max=40)])
    service_duration_note = StringField("مدة إنجاز متوقعة (اختياري)", validators=[Optional(), Length(max=160)])


class TransactionForm(FlaskForm):
    kind = SelectField("النوع", choices=[("income", "دخل"), ("expense", "مصروف")], validators=[DataRequired()])
    customer_id = SelectField("ربط بعميل محفوظ", coerce=int, validators=[Optional()])
    amount = DecimalField("المبلغ", validators=[DataRequired(), NumberRange(min=0)], places=2)
    occurred_on = DateField("التاريخ", validators=[Optional()], default=date.today)
    counterparty = StringField("العميل/المورد", validators=[Optional(), Length(max=140)])
    description = TextAreaField("الوصف", validators=[Optional(), Length(max=300)])
    is_overdue = BooleanField("متأخر؟")
    due_on = DateField("تاريخ الاستحقاق", validators=[Optional()])


class CustomerForm(FlaskForm):
    full_name = StringField("اسم العميل", validators=[DataRequired(), Length(min=2, max=120)])
    phone = StringField("جوال (واتساب)", validators=[Optional(), Length(max=40)])
    service_type = StringField("نوع الخدمة المطلوبة", validators=[Optional(), Length(max=120)])
    duration_note = StringField("مدة التنفيذ المتوقعة", validators=[Optional(), Length(max=160)])
    ai_quoted_sar = DecimalField("مبلغ التسعير (ريال)", validators=[Optional(), NumberRange(min=0)], places=2, default=Decimal("0"))
    amount_paid_sar = DecimalField("إجمالي المدفوع (ريال)", validators=[Optional(), NumberRange(min=0)], places=2, default=Decimal("0"))
    notes = TextAreaField("ملاحظات", validators=[Optional(), Length(max=2000)])

