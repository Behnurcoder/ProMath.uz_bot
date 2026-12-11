# ProMath.uz Telegram matematika platformasi

Django REST Framework, PostgreSQL, aiogram 3 va Telegram Mini App asosidagi monorepo. `legacy/Matematika tayorlov.html` asl faylining nusxasi saqlanadi. `scripts/export_legacy.js` HTML ichidagi generator va nazariya kodini UI kodini ishga tushirmasdan o‘qiydi; `import_legacy` uni bazaga idempotent import qiladi.

## Tarkibi

- `backend/` — Django API, autentifikatsiya, testlar, admin va migratsiyalar.
- `bot/` — Telegram bot, anketa, ro‘yxatdan o‘tish va menyu.
- `miniapp/` — Telegram ichida ishlaydigan responsive Mini App.
- `legacy/` — o‘zgartirilmagan HTML va undan olingan `export.json` ma’lumot snapshoti.
- `scripts/export_legacy.js` — manba HTML’dan mavzular, nazariya, generator namunalari va 20 ta variantni eksport qiladi.

HTML manbasidan aniqlangan ma’lumot: 41 mavzu, 428 ta generator va 20 ta qat’iy Milliy sertifikat hamda 20 ta Attestatsiya varianti. Milliy sertifikat variantida 45 topshiriq bor. Attestatsiya eksportida asosiy 40 savol va qo‘shimcha 10 ta pedagogik blok alohida belgilanadi. Generator savollari manbadagi JavaScript funksiyalaridan takrorlanuvchi seed yordamida olinadi; savol va javob matni qo‘lda to‘qilmagan.

## Windows 11 / PowerShell’da ishga tushirish

### 1. Muhitni tayyorlash

Python 3.12 yoki undan yangi, Node.js (HTML generatorlarini eksport qilish uchun), Git va PostgreSQL 16 o‘rnating. Redis/Celery kerak bo‘lsa Docker Desktop orqali ishga tushirish eng sodda yo‘l.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env` ichida `DJANGO_SECRET_KEY` uchun uzun tasodifiy kalit yarating:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Chiqqan qiymatni `DJANGO_SECRET_KEY` ga qo‘ying. `POSTGRES_PASSWORD` va `DATABASE_URL` parollarini bir xil qilib o‘zgartiring. Mahalliy HTTP sinovi uchun `DJANGO_DEBUG=True` qiling; production’da `False` bo‘lishi shart.

### 2. PostgreSQL va Redis

PostgreSQL’da `promath` nomli database va `promath` foydalanuvchisini yarating, `.env` dagi `DATABASE_URL` ni shu ma’lumotlarga moslang. Yoki Docker Desktop bilan faqat infratuzilmani ishga tushiring:

```powershell
docker compose up -d db redis
```

### 3. Migratsiya va HTML importi

Loyiha ildiz katalogida:

```powershell
python backend/manage.py migrate
python backend/manage.py import_legacy
```

Importer `legacy/export.json` faylini HTML’dan kerak bo‘lsa qayta quradi. Takroran ishga tushirish mumkin: mavzu, savol va variantlar source key orqali yangilanadi; nusxalar ko‘paymaydi. `--source` va `--json` argumentlari bilan manba va eksport joyini berish mumkin.

### 4. Superadmin va Telegram bot

Bot tokenini BotFather’dan olib `.env` dagi `TELEGRAM_BOT_TOKEN` ga yozing. `BOT_API_SECRET` uchun ham alohida tasodifiy kalit kiriting. Telegram ID’ingizni `SUPERADMIN_TELEGRAM_IDS` ga qo‘ying. Shu akkaunt bot orqali birinchi marta ro‘yxatdan o‘tganda tasdiqlangan superadmin bo‘ladi. Keyingi adminlarni Django admin panelidagi Users, Roles, Permissions va Admin permissions bo‘limlaridan yarating va huquq bering.

Ildiz superadmin Mini App API huquqlariga ega bo‘ladi. Django admin paneliga ham kirish kerak bo‘lsa, akkaunt yaratilgandan keyin unga parol belgilang:

```powershell
python backend/manage.py changepassword tg_<TELEGRAM_ID>
```

Mahalliy backend va botni ikkita PowerShell oynasida ishga tushiring:

```powershell
python backend/manage.py runserver 0.0.0.0:8000
```

```powershell
python bot/main.py
```

Telegram Mini App URL ommaviy HTTPS manzil bo‘lishi kerak. `.env` dagi `TELEGRAM_WEBAPP_URL` ni deploy qilingan sayt manziliga qo‘ying. Mahalliy sinov uchun HTTPS tunnel ishlatib, backend portini tunnel URL’ga холбоң. Telegram Web App’ga HTTPS талаб қилинади.

### 5. Docker orqali to‘liq stack

Mahalliy Docker sinovida `.env` ichida `DJANGO_DEBUG=True` qilib, repo ildizida:

```powershell
docker compose up --build -d
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py import_legacy
```

Lokal geliştirme uchun backend konteyneri Django `runserver` bilan ishga tushadi. Production’da HTTPS reverse proxy ortida Gunicorn’dan foydalaning:

```powershell
docker compose run --rm --service-ports backend gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
```

Reverse proxy TLS sertifikatini boshqarsin va `X-Forwarded-Proto: https` header’ini uzatsin. PostgreSQL volume backupini yoqing; foydalanuvchi test natijalari `PROTECT` bog‘lanishlari bilan saqlanadi.

## Admin va API

- Django superadmin: `/django-admin/`.
- Superadmin Mini App paneli: Mini App bosh sahifasidagi “Admin boshqaruvi”. Ariza tasdiqlash/rad etish/bloklash, dashboard, savollar JSON import/eksport va natijalar CSV eksporti mavjud.
- Swagger: `/api/docs/`; OpenAPI JSON: `/api/schema/`.
- Mini App API so‘rovlarida Telegram `initData` `X-Telegram-Init-Data` header’i orqali tekshiriladi. `telegram_id` klientdan olinmaydi.
- Bot ro‘yxatdan o‘tkazish va status endpointlari faqat `.env` dagi `BOT_API_SECRET` bilan ishlaydi.
- Oddiy admin imkoniyatlari `users_view`, `users_approve`, `topics_manage`, `questions_manage`, `tests_manage`, `results_view`, `reports_export` ruxsatlari orqali beriladi. O‘zgarishlar audit jurnaliga tushadi.

## Sinovlar va tekshiruv

```powershell
python backend/manage.py check
python backend/manage.py makemigrations --check --dry-run
python backend/manage.py test
node --check miniapp/js/app.js
```

Testlar HTML snapshotidagi 40 qat’iy variantning barcha savol matni va javob kalitlarini bazaga solishtiradi; takroriy import, random imtihon tuzilishi, Telegram initData imzosi, API’da javob kaliti yashirilishi, natija egasi tekshiruvi va admin API ruxsatlarini ham tekshiradi.

## Deploy oldidan

- `DJANGO_DEBUG=False`, kuchli `DJANGO_SECRET_KEY`, haqiqiy `DATABASE_URL`, `TELEGRAM_BOT_TOKEN`, `BOT_API_SECRET`, `SUPERADMIN_TELEGRAM_IDS` va HTTPS `TELEGRAM_WEBAPP_URL` kiriting.
- `DJANGO_ALLOWED_HOSTS` ni aniq domenlarga cheklang.
- `python manage.py collectstatic` ni bajaring va `staticfiles/` hamda `media/` ni HTTPS web server orqali tarqating.
- PostgreSQL backup, Redis va Celery worker monitoringini sozlang. Broker manzili `REDIS_URL` orqali beriladi.
- Bot polling’ini bitta nusxada ishlating; bir token bilan bir nechta polling jarayonini ko‘tarmang.

## itc-host.uz ga joylashtirish

Bu repo monorepo: platforma ildizdagi bir nechta loyihani ko‘rib, «loyiha turini aniqlash» bosqichida xato beradi. Har bir servis uchun **Ildiz papka** va **Runtime** ni aniq ko‘rsating. Mini App alohida statik servis emas — `index.html` Django templati (`{% static %}`), shuning uchun uni backend xizmat qiladi (`/` manzili).

### 1. PostgreSQL

Panelda `postgres` bazasi yarating. «Ulanish» bo‘limidagi host, port, foydalanuvchi va parol bilan quyidagi formatda `DATABASE_URL` tuzing:

```
postgresql://<foydalanuvchi>:<parol>@<host>:<port>/<baza>
```

### 2. Backend / API va Mini App (web servis)

- Manba kod: `https://github.com/Behnurcoder/ProMath.uz_bot`
- Branch: `main`
- **Ildiz papka:** `backend`
- **Runtime:** `Django` (avtomatik aniqlashni tanlamang)
- Nom: masalan `promath-api` → manzil `promath-api.<domen>`
- Muhit o‘zgaruvchilari:

| Kalit | Qiymat |
| --- | --- |
| `DJANGO_SECRET_KEY` | uzun tasodifiy kalit (`python -c "import secrets; print(secrets.token_urlsafe(64))"`) |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | servis domeni (masalan `promath-api.<domen>`) |
| `DATABASE_URL` | 1-qadamda olingan ulanish satri |
| `REDIS_URL` | platforma Redis ulanishi (yoki bo‘sh qoldiring) |
| `TELEGRAM_BOT_TOKEN` | BotFather tokeni |
| `TELEGRAM_WEBAPP_URL` | `https://promath-api.<domen>/` |
| `BOT_API_SECRET` | alohida tasodifiy kalit |
| `SUPERADMIN_TELEGRAM_IDS` | Telegram ID’ingiz |

`backend/` papkasi mustaqil build qilinadi: `backend/requirements.txt`, `backend/miniapp/`, `backend/legacy/` va `backend/scripts/` nusxalari mavjud. `settings.py` va `import_legacy` fayllarni repo ildizidan ham, shu papkadan ham topadi (`PROMATH_ROOT` bilan bosib o‘tkazish mumkin). Yangi bazada jadval va ma’lumotlarni yaratish uchun terminal orqali:

```bash
python manage.py migrate
python manage.py import_legacy
python manage.py collectstatic --noinput
```

### 3. Telegram bot (worker servis)

- Manba kod: shu repo, Branch: `main`
- **Ildiz papka:** `bot`
- **Runtime:** `Python bot / ishchi`
- Muhit o‘zgaruvchilari: `TELEGRAM_BOT_TOKEN`, `BOT_API_SECRET`, `BACKEND_URL=https://promath-api.<domen>`
- Ishga tushurish komandasi: `python main.py`

> Bir token bilan faqat bitta bot jarayoni ishlashi shart — aks holda polling ziddiyatga uchraydi.

### 4. Mini App

Alahida servis ochish kerak emas: `TELEGRAM_WEBAPP_URL` ni backend domeniga qaratib qo‘ying, Mini App shu domenning `/` manzilida ochiladi.
