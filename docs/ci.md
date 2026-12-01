# CI Workflows (GitHub Actions)

عندنا workflow-ين في `.github/workflows/`، وبيشتغلوا بالتوازي على كل push لـ `main` وكل PR مستهدف لـ `main` (وكمان يدوي من تبويب Actions).

## 1) `ci.yml` — فحص واختبارات

```
  push / PR ─┬─ lint
             ├─ test-backend
             ├─ test-video
             ├─ validate
             └─ terraform
```

| Job | بيعمل إيه |
|---|---|
| `lint` | فحص Python باستخدام Ruff (backend، video-service، scripts) |
| `test-backend` | اختبارات الـ backend على PostgreSQL حقيقي |
| `test-video` | اختبارات خدمة الفيديو وWebSocket |
| `validate` | فحص الواجهة (JS syntax + ملفات مفقودة) + Docker Compose + Kubernetes manifests |
| `terraform` | `terraform fmt -check` + `init -backend=false` + `validate` على فولدر `terraform/` (من غير AWS ومن غير apply) |

## 2) `smoke.yml` — تشغيل المشروع كله واختباره

بيبني الـ 4 images (backend, frontend, nginx, video) ويشغّلهم بـ `docker compose` (من غير monitoring)، وبعدين `scripts/smoke_test.py` بيختبر من خلال nginx:

- صفحات الـ frontend بتتفتح
- تسجيل دكتور ومريض + تسجيل دخول
- الدكتور يضيف موعد، والمريض يحجزه (والحجز المزدوج يترفض)
- الصلاحيات (الدكتور مينفعش يحجز، وغريب مياخدش تذكرة فيديو ولا يقرا السجل)
- تذكرة الفيديو + WebSocket handshake فعلي على `/video/ws`
- كتابة السجل الطبي وقراءته

لو فشل، بيطبع `docker compose ps` وlogs كل الخدمات. تقدر تشغّل نفس الاختبار محلياً:

```
docker compose up -d --build db backend frontend video nginx
python3 scripts/smoke_test.py http://localhost
```

> الـ workflows مش بتنشر images لأي registry ولا بتنشر على Kubernetes.
