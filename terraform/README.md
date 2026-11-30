# Terraform: AWS infrastructure

بيعمل على AWS (Free Tier قدر الإمكان):

| المورد | الوظيفة |
|---|---|
| EC2 `t3.micro` (Ubuntu 24.04) + Elastic IP | سيرفر التطبيق (docker compose) |
| RDS PostgreSQL 16 `db.t3.micro` | الداتابيز (خاصة، مفتوحة للـ EC2 بس) |
| S3 bucket | نسخ احتياطية (مشفّر، versioning، مقفول عن العامة) |
| Security Groups | HTTP مفتوح، SSH من IP بتاعك بس، 5432 من الـ EC2 بس |
| IAM role | الـ EC2 يوصل للـ bucket من غير access keys |

الـ outputs بتتكتب كمان في `ansible/inventory.ini` (جاهز للخطوة الجاية، ومفيهوش باسوردات).

## التشغيل

```bash
# 1) اعمل AWS credentials على جهازك (مرة واحدة)
aws configure

# 2) جهّز المتغيرات
cd terraform
cp terraform.tfvars.example terraform.tfvars
#    عدّل: ssh_allowed_cidr (IP بتاعك /32) و db_password (نفس DB_PASSWORD في .env)

# 3) نفّذ
terraform init
terraform plan
terraform apply
```

بعد `apply` شوف القيم بـ `terraform output`.

## حذف كل حاجة (عشان مفيش فلوس تتسحب)

```bash
terraform destroy
```

## ملاحظات

- **اتأكد إنك على Free Tier**: EC2 و RDS بيتحاسبوا بالساعة لو خرجت عن الـ Free Tier، فاعمل `destroy` بعد التجربة.
- الـ Elastic IP بيتحاسب لو فضل مش مربوط بسيرفر شغال، `destroy` بيشيله.
- `db_password`: حروف وأرقام و`_` فقط وأقل حاجة 12 حرف، عشان الـ backend بيحطه في connection URL.
- الـ state (`terraform.tfstate`) فيه بيانات حساسة ومتجاهَل في Git. لو هتشتغل مع فريق استخدم S3 backend.
- الـ region الافتراضي `eu-central-1`. غيّره من `terraform.tfvars` لو عايز.
