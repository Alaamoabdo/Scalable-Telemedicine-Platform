# Ansible: إعداد السيرفر ونشر المشروع

بياخد الـ EC2 الفاضي اللي Terraform عمله ويخليه شغّال بالكامل:

| Role | بيعمل إيه |
|---|---|
| `common` | تحديث الحزم + Swap 2GB (مهم لـ t3.micro وقت الـ docker build) |
| `docker` | تثبيت Docker Engine + Compose plugin + حد لحجم الـ logs |
| `database` | تثبيت `postgresql-client-16`، والتأكد إن السيرفر يوصل RDS بالباسورد الصح |
| `app` | رفع الكود، كتابة `.env` و`docker-compose.yml` (من غير db container لأن عندنا RDS)، `docker compose up`، وفحص الـ health عن طريق nginx |
| `backup` | AWS CLI + سكربت `pg_dump` لـ S3 + cron يومي 2 الفجر + سكربت restore + نسخة تجريبية فورية |

```
Terraform ──> inventory.ini ──> Ansible ──> EC2 (docker compose) ──> RDS
                                                 └─ cron: pg_dump ──> S3
```

## المتطلبات (على جهازك: Linux / macOS / WSL)

```bash
pip install ansible          # أو: sudo apt install ansible
sudo apt install rsync       # الـ synchronize بيستخدمه
cd ansible
ansible-galaxy collection install -r requirements.yml
```

## التشغيل

```bash
# 1) Terraform (بيولّد ansible/inventory.ini تلقائياً)
cd terraform && terraform apply && cd ..

# 2) الأسرار
cd ansible
cp group_vars/app/vault.yml.example group_vars/app/vault.yml
#    عدّل القيم: vault_db_password لازم = db_password في terraform.tfvars
#    vault_secret_key:  openssl rand -hex 32
ansible-vault encrypt group_vars/app/vault.yml

# 3) تأكد إن الاتصال شغال
ansible app -m ping --ask-vault-pass

# 4) نفّذ كل حاجة
ansible-playbook site.yml --ask-vault-pass
```

بعد ما يخلص افتح `http://<app_public_ip>` (من `terraform output app_url`).

## أوامر مفيدة

```bash
# نشر نسخة جديدة من الكود بس (ده اللي ممكن الـ CD يستخدمه)
ansible-playbook site.yml --tags deploy --ask-vault-pass

# نسخة احتياطية الآن
ssh ubuntu@<ip> 'sudo /usr/local/bin/telemed-backup.sh'

# استرجاع نسخة
ssh -t ubuntu@<ip> 'sudo /usr/local/bin/telemed-restore.sh backups/db-2026-11-30_0200.dump'

# Grafana و Prometheus (مقفولين عن النت، ادخلهم بـ SSH tunnel)
ssh -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 ubuntu@<ip>
#   بعدها: http://localhost:3000  (admin / vault_grafana_password)

# عدّل الاعدادات من group_vars/app/vars.yml  (مثلاً deploy_monitoring: false لو الرام ضيق)
```

## ملاحظات

- الـ playbook idempotent: تقدر تشغّله أكتر من مرة.
- `inventory.ini` بيتولّد من Terraform ومتجاهَل في Git. الأسرار في `vault.yml` مشفّر بـ ansible-vault.
- الـ cAdvisor + Prometheus + Grafana تقيلين على `t3.micro` (1GB رام). لو بطّأ، غيّر `instance_type` لـ `t3.small` أو اقفل المونيتورينج.
- الـ RDS بيقبل اتصالات من الـ EC2 بس (Security Group)، والـ backend بيتصل بيه بـ SSL تلقائياً (`sslmode=prefer`).
- الـ backups بتتمسح بعد `backup_retention_days` يوم (الافتراضي 14).
