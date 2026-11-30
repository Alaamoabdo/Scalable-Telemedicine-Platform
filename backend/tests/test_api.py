import threading

import jwt

from conftest import backend_app

SLOT = "2026-12-01T10:00"


def new_slot(client, doctor, when=SLOT):
    r = client.post("/api/doctor/slots", json={"times": [when]}, headers=doctor["headers"])
    assert r.status_code == 201
    return r.get_json()[0]["id"]


# ---------- أساسيات ----------
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_metrics_endpoint_exposed(client):
    client.get("/health")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert b"flask_http_request_total" in r.data


# ---------- التسجيل والدخول ----------
def test_register_validation(client, make_user):
    assert client.post("/api/register", json={}).status_code == 400
    bad_role = {"name": "x", "email": "x@t.com", "password": "1", "role": "admin"}
    assert client.post("/api/register", json=bad_role).status_code == 400
    no_spec = {"name": "x", "email": "y@t.com", "password": "1", "role": "doctor"}
    assert client.post("/api/register", json=no_spec).status_code == 400

    user = make_user("patient")
    dup = {"name": "x", "email": user["email"], "password": "1", "role": "patient"}
    assert client.post("/api/register", json=dup).status_code == 409


def test_login(client, make_user):
    user = make_user("patient")
    wrong = client.post("/api/login", json={"email": user["email"], "password": "wrong"})
    assert wrong.status_code == 401
    ok = client.post("/api/login", json={"email": user["email"], "password": "pass1234"})
    assert ok.status_code == 200 and ok.get_json()["role"] == "patient"


def test_protected_routes_need_valid_token(client):
    assert client.get("/api/appointments").status_code == 401
    bad = {"Authorization": "Bearer garbage"}
    assert client.get("/api/appointments", headers=bad).status_code == 401


# ---------- بروفايل الدكتور ----------
def test_doctor_profile_is_persisted(client, make_user):
    doc = make_user("doctor", specialty="جلدية")
    assert client.get("/api/doctor/profile", headers=doc["headers"]).get_json()["specialty"] == "جلدية"
    client.put("/api/doctor/profile", json={"bio": "خبرة 10 سنين"}, headers=doc["headers"])
    after = client.get("/api/doctor/profile", headers=doc["headers"]).get_json()
    assert after == {"specialty": "جلدية", "bio": "خبرة 10 سنين"}


def test_doctor_listed_with_specialty_filter(client, make_user):
    doc = make_user("doctor", name="د. فلتر", specialty="تخصص-نادر-123")
    pat = make_user("patient")
    r = client.get("/api/doctors?specialty=تخصص-نادر-123", headers=pat["headers"])
    assert [d["id"] for d in r.get_json()] == [doc["id"]]


# ---------- الصلاحيات ----------
def test_roles_are_enforced(client, make_user):
    doc, pat = make_user("doctor"), make_user("patient")
    add_slot = client.post("/api/doctor/slots", json={"times": [SLOT]}, headers=pat["headers"])
    assert add_slot.status_code == 403
    slot_id = new_slot(client, doc)
    assert client.post(f"/api/appointments/{slot_id}/book", headers=doc["headers"]).status_code == 403


# ---------- الحجز ----------
def test_booking_flow(client, make_user):
    doc = make_user("doctor", name="د. حجز")
    p1, p2 = make_user("patient", name="مريض 1"), make_user("patient", name="مريض 2")
    slot_id = new_slot(client, doc)

    open_slots = client.get(f"/api/doctors/{doc['id']}/slots", headers=p1["headers"]).get_json()
    assert [s["id"] for s in open_slots] == [slot_id]

    booked = client.post(f"/api/appointments/{slot_id}/book", headers=p1["headers"])
    assert booked.status_code == 200 and booked.get_json()["status"] == "booked"
    assert client.post(f"/api/appointments/{slot_id}/book", headers=p2["headers"]).status_code == 409
    assert client.get(f"/api/doctors/{doc['id']}/slots", headers=p1["headers"]).get_json() == []

    mine = client.get("/api/appointments", headers=doc["headers"]).get_json()
    assert mine[0]["patient_name"] == "مريض 1" and mine[0]["doctor_name"] == "د. حجز"


def test_concurrent_booking_only_one_wins(flask_app, make_user):
    """6 مرضى بيحجزوا نفس الموعد في نفس اللحظة: واحد بس لازم ينجح."""
    doc = make_user("doctor")
    patients = [make_user("patient") for _ in range(6)]
    slot_id = new_slot(flask_app.test_client(), doc)
    results, barrier = [], threading.Barrier(len(patients))

    def attempt(p):
        c = flask_app.test_client()
        barrier.wait()
        results.append(c.post(f"/api/appointments/{slot_id}/book", headers=p["headers"]).status_code)

    threads = [threading.Thread(target=attempt, args=(p,)) for p in patients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [200, 409, 409, 409, 409, 409]


# ---------- السجلات الطبية ----------
def test_medical_records_access_control(client, make_user):
    doc, other_doc = make_user("doctor"), make_user("doctor")
    pat, stranger = make_user("patient"), make_user("patient")
    slot_id = new_slot(client, doc)
    client.post(f"/api/appointments/{slot_id}/book", headers=pat["headers"])

    # دكتور مالوش موعد مع المريض مينفعش يكتب ولا يقرا
    body = {"patient_id": pat["id"], "notes": "x"}
    assert client.post("/api/records", json=body, headers=other_doc["headers"]).status_code == 403
    assert client.get(f"/api/records/{pat['id']}", headers=other_doc["headers"]).status_code == 403

    # الدكتور صاحب الموعد يكتب
    note = {"patient_id": pat["id"], "notes": "ضغط مرتفع"}
    assert client.post("/api/records", json=note, headers=doc["headers"]).status_code == 201

    # المريض يشوف سجله، وغيره لأ
    own = client.get(f"/api/records/{pat['id']}", headers=pat["headers"])
    assert own.status_code == 200 and own.get_json()[0]["notes"] == "ضغط مرتفع"
    assert client.get(f"/api/records/{pat['id']}", headers=stranger["headers"]).status_code == 403
    assert client.get(f"/api/records/{pat['id']}", headers=doc["headers"]).status_code == 200


# ---------- تذكرة الفيديو ----------
def test_video_ticket_rules(client, make_user):
    doc, pat, stranger = make_user("doctor"), make_user("patient"), make_user("patient")
    slot_id = new_slot(client, doc)
    url = f"/api/appointments/{slot_id}/video"

    # الموعد لسه مش محجوز
    assert client.get(url, headers=pat["headers"]).status_code == 403

    client.post(f"/api/appointments/{slot_id}/book", headers=pat["headers"])
    assert client.get(url, headers=stranger["headers"]).status_code == 403

    for who in (doc, pat):
        r = client.get(url, headers=who["headers"])
        assert r.status_code == 200
    ticket = client.get(url, headers=doc["headers"]).get_json()["token"]
    claims = jwt.decode(ticket, backend_app.SECRET_KEY, algorithms=["HS256"], audience="video")
    assert claims["room"] == f"appt-{slot_id}" and claims["user_id"] == doc["id"]

    # تذكرة الفيديو متنفعش كتوكن دخول للـ API
    as_api_token = {"Authorization": f"Bearer {ticket}"}
    assert client.get("/api/appointments", headers=as_api_token).status_code == 401
