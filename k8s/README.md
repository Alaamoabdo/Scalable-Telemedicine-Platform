# Kubernetes deployment

نشر المشروع على Kubernetes محلي (Docker Desktop). الأسرار **مش** في Git: بتتعمل من ملف `.env`.

## الملفات
| الملف | الوظيفة |
|---|---|
| `namespace.yaml` | namespace اسمه `telemedicine` |
| `configmap.yaml` | إعدادات غير سرية (DB_HOST, DB_PORT) |
| `postgres.yaml` | StatefulSet + PVC للداتابيز |
| `backend.yaml` | Deployment (2 نسخ) + Service + probes + resources |
| `frontend.yaml` | Deployment + Service |
| `video.yaml` | Deployment (نسخة واحدة) + Service |
| `nginx.yaml` | Deployment + Service (LoadBalancer) = نقطة الدخول |
| `hpa.yaml` | Autoscaler للـ backend (2 إلى 5 نسخ عند CPU 50%) |
| `kustomization.yaml` | نشر كل الملفات بأمر واحد + إدارة نسخ الـ images |
| `addons/metrics-server.yaml` | مطلوب للـ HPA |
| `loadtest/loadtest.yaml` | مولّد حمل لاختبار الـ HPA |

## النشر
```
docker compose down
docker compose build
kubectl apply -f k8s/addons/metrics-server.yaml
kubectl apply -f k8s/namespace.yaml
kubectl create secret generic app-secrets --from-env-file=.env -n telemedicine
kubectl apply -k k8s/
kubectl get pods -n telemedicine
```
بعدها افتح http://localhost

## اختبار الـ HPA
```
kubectl get hpa -n telemedicine -w
kubectl apply -f k8s/loadtest/loadtest.yaml
kubectl delete -f k8s/loadtest/loadtest.yaml
```

## حذف كل حاجة
```
kubectl delete -k k8s/
kubectl delete pvc --all -n telemedicine
```
