# CI Workflow (GitHub Actions)

ملف الـ pipeline: `.github/workflows/ci.yml`

```
            ┌─ lint ───────────┐
  push / PR ├─ test-backend ───┤
            ├─ test-video ─────┼─► build-images
            └─ validate ───────┘   (4 images)
```

| Job | بيعمل إيه | بيشتغل إمتى |
|---|---|---|
| `lint` | فحص Python باستخدام Ruff | push لـ `main`، وPR مستهدف لـ `main` |
| `test-backend` | اختبارات الـ backend على PostgreSQL | push لـ `main`، وPR مستهدف لـ `main` |
| `test-video` | اختبارات خدمة الفيديو وWebSocket | push لـ `main`، وPR مستهدف لـ `main` |
| `validate` | فحص الواجهة (JS syntax + ملفات مفقودة) + Docker Compose + Kubernetes manifests | push لـ `main`، وPR مستهدف لـ `main` |
| `build-images` | بناء صور Docker الأربع للتحقق من Dockerfiles، من غير رفعها لأي registry | بعد نجاح كل الـ jobs السابقة |

تقدر كمان تشغّل الـ workflow يدويًا من GitHub Actions. الـ CI لا ينشر صورًا إلى GHCR ولا ينشر التطبيق على Kubernetes.
