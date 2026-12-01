#!/usr/bin/env bash
# pg_dump لـ RDS -> S3 (بيستخدم IAM role بتاع الـ EC2، من غير access keys)
set -euo pipefail
set -a; source /etc/telemed/backup.env; set +a

ts=$(date +%F_%H%M)
key="backups/db-${ts}.dump"
tmp=$(mktemp /var/tmp/telemed-XXXXXX.dump)
trap 'rm -f "$tmp"' EXIT

echo "[$(date -Is)] dumping ${PGDATABASE}@${PGHOST}"
pg_dump -Fc -f "$tmp"
pg_restore --list "$tmp" > /dev/null   # تأكد إن الملف سليم

echo "[$(date -Is)] uploading to s3://${S3_BUCKET}/${key}"
aws s3 cp "$tmp" "s3://${S3_BUCKET}/${key}" --only-show-errors

# مسح النسخ الأقدم من RETENTION_DAYS
cutoff=$(date -d "-${RETENTION_DAYS} days" +%F)
aws s3 ls "s3://${S3_BUCKET}/backups/" | awk '{print $4}' | while read -r f; do
  [[ "$f" == db-*.dump ]] || continue
  d=$(echo "$f" | cut -c4-13)
  if [[ "$d" < "$cutoff" ]]; then
    echo "pruning $f"
    aws s3 rm "s3://${S3_BUCKET}/backups/$f" --only-show-errors
  fi
done
echo "[$(date -Is)] backup done: ${key}"
