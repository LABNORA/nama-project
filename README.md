# NAMA (نماء) — Flask + SQLite + Tailwind

## التشغيل

### 1) الواجهة (Tailwind)

```bash
npm install
npm run dev
```

### 2) السيرفر (Flask)

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python .\server\run.py
```

ثم افتح:
- `http://127.0.0.1:5000/`

## المميزات
- **Security-first**: CSRF، رؤوس أمان (CSP) عبر Talisman، تشفير كلمات المرور (Werkzeug)، وعزل الاستعلامات حسب `user_id`.
- **Database**: `users`, `projects`, `transactions` + حقول الزكاة والتطهير المالي.
- **Pages**: Dashboard، التسعير الذكي، التحصيل (تنبيهات ملونة).

## ملاحظة عن ملف PDF
لم يتم العثور على `وثيقة_فنية_وخطة_عمل_لمشروع_PriceWise_AI.pdf` داخل مجلد المشروع الحالي. إذا أضفته داخل `c:\Users\fatim\Documents\NAMA\` سأقرأه وأطابق كل التفاصيل بدقة.

