#!/usr/bin/env bash
# فحص سريع إن النشر شغال من برا.   الاستخدام:  bash scripts/verify_deploy.sh http://<ip>
set -uo pipefail
BASE="${1:?usage: $0 http://<ip>}"; BASE="${BASE%/}"
fail=0
check() {  # check <اسم> <المتوقع> <url>
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$3")
  if [[ "$code" == "$2" ]]; then echo "OK    $1 ($code)"; else echo "FAIL  $1 (got $code, expected $2)"; fail=1; fi
}
check "frontend /"            200 "$BASE/"
check "backend /health"       200 "$BASE/health"
check "video /video/health"   200 "$BASE/video/health"
check "login page"            200 "$BASE/index.html"
check "API محمي (من غير توكن)" 401 "$BASE/api/appointments"
[[ $fail -eq 0 ]] && echo "كله تمام" || { echo "في مشكلة"; exit 1; }
