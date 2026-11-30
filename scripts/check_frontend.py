"""
فحص بسيط للـ frontend من غير build:
  1) كل <script> جوه ملفات HTML + app.js سليمين من ناحية الـ syntax (node --check)
  2) كل ملف محلي بتشاور عليه الصفحات (script src / link href) موجود فعلاً
"""
import pathlib
import re
import subprocess
import sys
import tempfile

root = pathlib.Path(__file__).resolve().parent.parent / "frontend"
errors = []


def node_check(code, label):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(code)
    r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
    if r.returncode != 0:
        errors.append(f"{label}: JavaScript syntax error\n{r.stderr.strip()}")
    else:
        print(f"OK  {label}")


for js in sorted(root.glob("*.js")):
    node_check(js.read_text(encoding="utf-8"), js.name)

for page in sorted(root.glob("*.html")):
    html = page.read_text(encoding="utf-8")
    inline = "\n".join(re.findall(r"<script>(.*?)</script>", html, re.S))
    if inline.strip():
        node_check(inline, f"{page.name} (inline script)")
    for ref in re.findall(r'(?:src|href)="([^"#?:]+)"', html):
        if not (root / ref).exists():
            errors.append(f"{page.name}: missing local file '{ref}'")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("frontend checks passed")
