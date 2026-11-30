"""
Smoke test end-to-end على الـ stack الشغال (بيتشغل بعد docker compose up).
كله من خلال nginx زي ما المستخدم بيعمل، من غير مكتبات خارجية:
  1) صفحات الـ frontend بتتفتح
  2) تسجيل دكتور ومريض + لوجين
  3) الدكتور يضيف موعد، المريض يحجزه (والحجز التاني يترفض)
  4) صلاحيات: الدكتور مينفعش يحجز، وغريب مينفعش ياخد تذكرة فيديو
  5) تذكرة الفيديو + WebSocket handshake فعلي عن طريق nginx
  6) السجل الطبي: الدكتور يكتب والمريض يقرا

الاستخدام:  python3 scripts/smoke_test.py [BASE_URL]   (الافتراضي http://localhost)
"""
import base64
import datetime
import json
import os
import socket
import sys
import urllib.error
import urllib.request
import uuid
from urllib.parse import urlparse

BASE = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("BASE_URL", "http://localhost")).rstrip("/")
PASSWORD = "pass1234"
passed = 0


def call(method, path, body=None, token=None):
    """بيرجّع (status, json). بيرجّع الـ status حتى لو 4xx عشان نختبر الرفض."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, None


def check(name, ok, detail=""):
    global passed
    if not ok:
        print(f"FAIL  {name} {detail}")
        sys.exit(1)
    passed += 1
    print(f"OK    {name}")


def make_user(role):
    email = f"{role}-{uuid.uuid4().hex[:10]}@smoke.test"
    body = {"name": f"smoke-{role}", "email": email, "password": PASSWORD, "role": role}
    if role == "doctor":
        body["specialty"] = "smoke"
    status, reg = call("POST", "/api/register", body)
    check(f"register {role}", status == 201, f"(status {status}: {reg})")
    status, login = call("POST", "/api/login", {"email": email, "password": PASSWORD})
    check(f"login {role}", status == 200 and "token" in login, f"(status {status})")
    return {"id": reg["id"], "token": login["token"]}


def websocket_first_message(token):
    """WebSocket handshake حقيقي على nginx، وبيرجّع أول رسالة من خدمة الفيديو."""
    u = urlparse(BASE)
    port = u.port or (443 if u.scheme == "https" else 80)
    key = base64.b64encode(os.urandom(16)).decode()
    with socket.create_connection((u.hostname, port), timeout=10) as s:
        s.sendall((
            f"GET /video/ws?token={token} HTTP/1.1\r\nHost: {u.hostname}\r\n"
            f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
        head, _, rest = buf.partition(b"\r\n\r\n")
        if b" 101 " not in head.split(b"\r\n")[0]:
            return None
        while len(rest) < 2:
            rest += s.recv(4096)
        length = rest[1] & 0x7F  # رسائل السيرفر صغيرة ومش متشفرة بقناع
        while len(rest) < 2 + length:
            rest += s.recv(4096)
        return rest[2:2 + length].decode()


# ---------- 1) الصفحات ----------
for page in ("/", "/doctor.html", "/patient.html", "/video.html", "/app.js", "/style.css"):
    with urllib.request.urlopen(BASE + page, timeout=15) as r:
        check(f"GET {page}", r.status == 200)

# ---------- 2) مستخدمين ----------
doctor, patient, stranger = make_user("doctor"), make_user("patient"), make_user("patient")

# ---------- 3) الحجز ----------
when = (datetime.datetime.now() + datetime.timedelta(days=1)).strftime("%Y-%m-%dT10:00")
status, slots = call("POST", "/api/doctor/slots", {"times": [when]}, doctor["token"])
check("doctor adds slot", status == 201, f"(status {status})")
slot_id = slots[0]["id"]

status, docs = call("GET", "/api/doctors", token=patient["token"])
check("doctor is listed", status == 200 and any(d["id"] == doctor["id"] for d in docs))

status, open_slots = call("GET", f"/api/doctors/{doctor['id']}/slots", token=patient["token"])
check("slot is available", status == 200 and [s["id"] for s in open_slots] == [slot_id])

status, _ = call("POST", f"/api/appointments/{slot_id}/book", token=doctor["token"])
check("doctor cannot book (403)", status == 403, f"(status {status})")
status, booked = call("POST", f"/api/appointments/{slot_id}/book", token=patient["token"])
check("patient books", status == 200 and booked["status"] == "booked", f"(status {status})")
status, _ = call("POST", f"/api/appointments/{slot_id}/book", token=stranger["token"])
check("double booking rejected (409)", status == 409, f"(status {status})")

# ---------- 4) الفيديو ----------
url = f"/api/appointments/{slot_id}/video"
status, _ = call("GET", url, token=stranger["token"])
check("stranger gets no video ticket (403)", status == 403, f"(status {status})")
status, ticket = call("GET", url, token=patient["token"])
check("patient gets video ticket", status == 200 and ticket.get("room") == f"appt-{slot_id}")

first = websocket_first_message(ticket["token"])
check("websocket through nginx", first is not None and '"joined"' in first, f"(got {first})")

# ---------- 5) السجل الطبي ----------
status, _ = call("POST", "/api/records", {"patient_id": patient["id"], "notes": "smoke note"}, doctor["token"])
check("doctor writes record", status == 201, f"(status {status})")
status, recs = call("GET", f"/api/records/{patient['id']}", token=patient["token"])
check("patient reads record", status == 200 and recs and recs[0]["notes"] == "smoke note")
status, _ = call("GET", f"/api/records/{patient['id']}", token=stranger["token"])
check("stranger cannot read record (403)", status == 403, f"(status {status})")

print(f"\nsmoke test passed ({passed} checks)")
