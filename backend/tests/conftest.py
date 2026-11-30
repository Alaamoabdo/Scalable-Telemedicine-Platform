"""
إعداد الاختبارات: بتشتغل على Postgres حقيقي (في الـ CI بيجي من service container).
متغيرات الاتصال (DB_HOST, DB_USER, ...) بتتقرأ من الـ environment زي ما الـ app بيعمل.
"""
import os
import sys
import uuid

import pytest

os.environ.setdefault("SECRET_KEY", "ci-test-secret")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app as backend_app  # noqa: E402  (بيعمل الجداول وقت الاستيراد)


@pytest.fixture(scope="session")
def flask_app():
    return backend_app.app


@pytest.fixture()
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture()
def make_user(flask_app):
    """بيعمل مستخدم جديد (إيميل عشوائي) ويسجّل دخوله ويرجّع id والتوكن."""
    def _make(role="patient", name=None, specialty="باطنة"):
        c = flask_app.test_client()
        email = f"{role}-{uuid.uuid4().hex[:10]}@test.com"
        body = {"name": name or f"{role}-test", "email": email, "password": "pass1234", "role": role}
        if role == "doctor":
            body["specialty"] = specialty
        reg = c.post("/api/register", json=body)
        assert reg.status_code == 201, reg.get_json()
        login = c.post("/api/login", json={"email": email, "password": "pass1234"})
        assert login.status_code == 200
        token = login.get_json()["token"]
        return {
            "id": reg.get_json()["id"],
            "email": email,
            "token": token,
            "headers": {"Authorization": f"Bearer {token}"},
        }
    return _make
