# CD: النشر التلقائي على AWS

```
push/merge على main ─> CI + Smoke test ─> (الاتنين نجحوا) ─> Deploy
                                           ├─ يفتح SSH لـ IP الـ runner
                                           ├─ ansible-playbook site.yml --tags deploy
                                           ├─ يفحص /health و /video/health من برا
                                           └─ يقفل SSH (دايماً، حتى لو فشل)
```

## الأسرار في GitHub (بيرفعهم scripts/setup_cd_secrets.sh)
| Secret | المصدر |
|---|---|
| EC2_HOST, DB_HOST, S3_BUCKET, SG_ID | terraform output |
| SSH_PRIVATE_KEY | ~/.ssh/id_ed25519 |
| ANSIBLE_VAULT_PASSWORD | باسورد vault.yml |
| AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY | مستخدم IAM `telemedicine-cd` (صلاحيته فتح/قفل قاعدة SSH بس) |

## التأكد إن النشر تمام
1. تبويب Actions: Deploy أخضر، وخطوة "Verify from outside" طبعت `deployed <sha>`.
2. `bash scripts/verify_deploy.sh http://<EC2_IP>` كله OK.
3. على السيرفر: `ssh ubuntu@<ip> 'cd /opt/telemedicine && docker compose ps'` كل الخدمات Up.
4. افتح الموقع، سجّل دخول، احجز موعد، جرّب مكالمة.
5. Grafana (SSH tunnel): لوحة Telemedicine فيها backend = UP.

## لو فشل
- فشل في "Open SSH": مفاتيح AWS غلط أو SG_ID غلط.
- Ansible مش قادر يتصل: شوف إن SSH_PRIVATE_KEY هو المفتاح اللي عليه الـ key pair.
- فشل vault: ANSIBLE_VAULT_PASSWORD غلط.
- بعد أي فشل، راجع الـ Security Group في AWS إن مفيش قاعدة 22 زيادة باقية (الـ workflow بيقفلها دايماً).
- Rollback: `git revert` للـ commit وادفعه، أو شغّل Deploy يدوي على commit سليم.
