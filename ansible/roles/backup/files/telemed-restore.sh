#!/usr/bin/env bash
# الاستخدام:  sudo telemed-restore.sh backups/db-2026-11-30_0200.dump
# (قائمة النسخ:  sudo bash -c 'source /etc/telemed/backup.env; aws s3 ls s3://$S3_BUCKET/backups/')
set -euo pipefail
[[ $# -eq 1 ]] || { echo "usage: $0 <s3-key>"; exit 1; }
set -a; source /etc/telemed/backup.env; set +a

read -r -p "ده هيستبدل بيانات ${PGDATABASE} بالنسخة $1. اكتب yes للتأكيد: " ans
[[ "$ans" == "yes" ]] || { echo "cancelled"; exit 1; }

tmp=$(mktemp /var/tmp/telemed-XXXXXX.dump)
trap 'rm -f "$tmp"' EXIT
aws s3 cp "s3://${S3_BUCKET}/$1" "$tmp" --only-show-errors
pg_restore --clean --if-exists --no-owner -d "$PGDATABASE" "$tmp"
echo "restore done"
