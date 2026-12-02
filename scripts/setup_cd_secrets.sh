#!/usr/bin/env bash
# بيرفع كل أسرار الـ CD لـ GitHub مرة واحدة.
# المتطلبات: gh (مسجّل دخول: gh auth login)، aws CLI (aws configure)، وterraform apply اتعمل.
# الاستخدام (من جذر المشروع):  bash scripts/setup_cd_secrets.sh
set -euo pipefail
cd "$(dirname "$0")/.."

tf() { (cd terraform && terraform output -raw "$1"); }

echo "-> قيم من Terraform"
gh secret set EC2_HOST  --body "$(tf app_public_ip)"
gh secret set DB_HOST   --body "$(tf rds_endpoint)"
gh secret set S3_BUCKET --body "$(tf s3_bucket)"
gh secret set SG_ID     --body "$(tf app_security_group_id)"

echo "-> مفتاح SSH الخاص"
KEY="${SSH_KEY_FILE:-$HOME/.ssh/id_ed25519}"
gh secret set SSH_PRIVATE_KEY < "$KEY"

echo "-> باسورد الـ ansible vault (مش هيظهر وانت بتكتبه)"
read -r -s -p "vault password: " VP; echo
gh secret set ANSIBLE_VAULT_PASSWORD --body "$VP"

echo "-> access key للمستخدم $(tf cd_iam_user)"
read -r -p "أعمل access key جديد؟ (y/n): " ans
if [[ "$ans" == "y" ]]; then
  read -r AK SK < <(aws iam create-access-key --user-name "$(tf cd_iam_user)" \
      --query 'AccessKey.[AccessKeyId,SecretAccessKey]' --output text)
  gh secret set AWS_ACCESS_KEY_ID     --body "$AK"
  gh secret set AWS_SECRET_ACCESS_KEY --body "$SK"
fi

echo; gh secret list
