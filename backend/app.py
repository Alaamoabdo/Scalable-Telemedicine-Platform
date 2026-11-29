import os
import time
import datetime
from functools import wraps

import jwt
from flask import Flask, request, jsonify, g
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from werkzeug.security import generate_password_hash, check_password_hash
from prometheus_flask_exporter import PrometheusMetrics

# =====================================================
# 1) الإعدادات: كلها بتتقرأ من environment variables
#    (عشان مفيش باسوردات مكتوبة في الكود)
# =====================================================
app = Flask(__name__)
app.json.ensure_ascii = False  # عشان الرد العربي يظهر عربي مش أكواد

DB_USER = os.getenv("DB_USER", "telemed")
DB_PASSWORD = os.getenv("DB_PASSWORD", "telemed")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "telemedicine")

app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")

db = SQLAlchemy(app)

# سطر واحد بيعمل endpoint اسمه /metrics بتقرأه Prometheus
metrics = PrometheusMetrics(app)


# =====================================================
# 2) الجداول (Models) - 4 جداول
# =====================================================
class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # doctor أو patient


class DoctorProfile(db.Model):
    __tablename__ = "doctor_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    specialty = db.Column(db.String(100), default="")
    bio = db.Column(db.Text, default="")


class Appointment(db.Model):
    __tablename__ = "appointments"
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)  # فاضي لحد ما حد يحجز
    start_time = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(10), default="available")  # available أو booked

    def to_dict(self, names=None):
        names = names or {}
        return {
            "id": self.id,
            "doctor_id": self.doctor_id,
            "doctor_name": names.get(self.doctor_id, ""),
            "patient_id": self.patient_id,
            "patient_name": names.get(self.patient_id, ""),
            "start_time": self.start_time.isoformat(),
            "status": self.status,
        }


class PatientRecord(db.Model):
    __tablename__ = "patient_records"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    notes = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def to_dict(self, names=None):
        names = names or {}
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "patient_name": names.get(self.patient_id, ""),
            "doctor_id": self.doctor_id,
            "doctor_name": names.get(self.doctor_id, ""),
            "notes": self.notes,
            "created_at": self.created_at.isoformat(),
        }


def names_for(ids):
    """بيرجع قاموس {id: الاسم} للمستخدمين اللي محتاجينهم"""
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {u.id: u.name for u in User.query.filter(User.id.in_(ids)).all()}


# =====================================================
# 3) تسجيل الدخول والصلاحيات (JWT Token + Role)
# =====================================================
def make_token(user):
    """بيعمل توكن صالح 8 ساعات، جواه id و role المستخدم"""
    payload = {
        "user_id": user.id,
        "role": user.role,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=8),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def login_required(role=None):
    """Decorator: بيتأكد إن المستخدم مسجل دخول، وإن الـ role مناسب (لو اتحدد)"""
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                return jsonify(error="لازم تسجل دخول"), 401
            try:
                data = jwt.decode(header[7:], SECRET_KEY, algorithms=["HS256"])
            except jwt.PyJWTError:
                return jsonify(error="التوكن غير صالح أو منتهي"), 401
            if role and data["role"] != role:
                return jsonify(error="غير مسموح"), 403
            g.user_id = data["user_id"]
            g.role = data["role"]
            return f(*args, **kwargs)
        return wrapper
    return decorator


def parse_time(value):
    """بيحول نص زي 2026-11-20T17:00 لوقت"""
    return datetime.datetime.fromisoformat(value)


def get_or_create_profile(user_id):
    profile = DoctorProfile.query.filter_by(user_id=user_id).first()
    if not profile:
        profile = DoctorProfile(user_id=user_id)
        db.session.add(profile)
        db.session.flush()
    return profile


# =====================================================
# 4) الـ Endpoints
# =====================================================
@app.get("/health")
def health():
    """Kubernetes بيستخدمه يتأكد إن الـ pod شغال"""
    return jsonify(status="ok")


@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    for field in ("name", "email", "password", "role"):
        if not data.get(field):
            return jsonify(error=f"الحقل {field} مطلوب"), 400
    if data["role"] not in ("doctor", "patient"):
        return jsonify(error="role لازم يكون doctor أو patient"), 400
    if data["role"] == "doctor" and not (data.get("specialty") or "").strip():
        return jsonify(error="التخصص مطلوب للدكتور"), 400
    if User.query.filter_by(email=data["email"]).first():
        return jsonify(error="الإيميل مسجل قبل كده"), 409

    user = User(
        name=data["name"],
        email=data["email"],
        password_hash=generate_password_hash(data["password"]),
        role=data["role"],
    )
    db.session.add(user)
    db.session.flush()  # عشان نجيب user.id قبل الـ commit

    if user.role == "doctor":
        db.session.add(DoctorProfile(
            user_id=user.id,
            specialty=data.get("specialty", "").strip(),
            bio=data.get("bio", ""),
        ))
    db.session.commit()
    return jsonify(id=user.id, role=user.role), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    user = User.query.filter_by(email=data.get("email", "")).first()
    if not user or not check_password_hash(user.password_hash, data.get("password", "")):
        return jsonify(error="الإيميل أو الباسورد غلط"), 401
    return jsonify(token=make_token(user), role=user.role, name=user.name)


# ---------- خاص بالدكتور ----------
@app.get("/api/doctor/profile")
@login_required(role="doctor")
def get_profile():
    """بيرجع بيانات الدكتور المحفوظة (عشان الصفحة تعرضها)"""
    profile = get_or_create_profile(g.user_id)
    db.session.commit()
    return jsonify(specialty=profile.specialty or "", bio=profile.bio or "")


@app.put("/api/doctor/profile")
@login_required(role="doctor")
def update_profile():
    data = request.get_json(silent=True) or {}
    profile = get_or_create_profile(g.user_id)
    profile.specialty = data.get("specialty", profile.specialty)
    profile.bio = data.get("bio", profile.bio)
    db.session.commit()
    return jsonify(specialty=profile.specialty, bio=profile.bio)


@app.post("/api/doctor/slots")
@login_required(role="doctor")
def add_slots():
    """الدكتور بيضيف مواعيد متاحة. body: {"times": ["2026-11-20T17:00", ...]}"""
    data = request.get_json(silent=True) or {}
    times = data.get("times", [])
    if not times:
        return jsonify(error="times مطلوبة"), 400
    try:
        slots = [Appointment(doctor_id=g.user_id, start_time=parse_time(t)) for t in times]
    except ValueError:
        return jsonify(error="صيغة الوقت غلط، استخدم 2026-11-20T17:00"), 400
    db.session.add_all(slots)
    db.session.commit()
    return jsonify([s.to_dict() for s in slots]), 201


@app.post("/api/records")
@login_required(role="doctor")
def add_record():
    """الدكتور بيكتب سجل طبي، بشرط يكون عنده موعد محجوز مع المريض ده"""
    data = request.get_json(silent=True) or {}
    patient_id, notes = data.get("patient_id"), (data.get("notes") or "").strip()
    if not patient_id or not notes:
        return jsonify(error="patient_id و notes مطلوبين"), 400
    has_appt = Appointment.query.filter_by(
        doctor_id=g.user_id, patient_id=patient_id, status="booked").first()
    if not has_appt:
        return jsonify(error="المريض ده ملوش موعد عندك"), 403
    record = PatientRecord(patient_id=patient_id, doctor_id=g.user_id, notes=notes)
    db.session.add(record)
    db.session.commit()
    return jsonify(record.to_dict(names_for([patient_id, g.user_id]))), 201


# ---------- خاص بالمريض ----------
@app.get("/api/doctors")
@login_required()
def list_doctors():
    """قايمة الدكاترة، مع فلترة اختيارية: /api/doctors?specialty=باطنة"""
    q = db.session.query(User, DoctorProfile).join(
        DoctorProfile, DoctorProfile.user_id == User.id)
    specialty = request.args.get("specialty")
    if specialty:
        q = q.filter(DoctorProfile.specialty == specialty)
    return jsonify([
        {"id": u.id, "name": u.name, "specialty": p.specialty, "bio": p.bio}
        for u, p in q.all()
    ])


@app.get("/api/doctors/<int:doctor_id>/slots")
@login_required()
def doctor_slots(doctor_id):
    """المواعيد الفاضية لدكتور معين"""
    slots = Appointment.query.filter_by(
        doctor_id=doctor_id, status="available"
    ).order_by(Appointment.start_time).all()
    return jsonify([s.to_dict() for s in slots])


@app.post("/api/appointments/<int:appt_id>/book")
@login_required(role="patient")
def book(appt_id):
    # with_for_update: بيقفل الصف عشان اتنين مرضى ميحجزوش نفس الموعد في نفس اللحظة
    appt = Appointment.query.filter_by(id=appt_id).with_for_update().first()
    if not appt:
        return jsonify(error="الموعد مش موجود"), 404
    if appt.status != "available":
        return jsonify(error="الموعد ده اتحجز"), 409
    appt.patient_id = g.user_id
    appt.status = "booked"
    db.session.commit()
    return jsonify(appt.to_dict())


@app.get("/api/appointments/<int:appt_id>/video")
@login_required()
def video_ticket(appt_id):
    """بيدّي المستخدم تذكرة دخول لغرفة فيديو الموعد (صالحة 30 دقيقة).
    الدكتور أو المريض صاحب الموعد المحجوز بس هو اللي ياخدها."""
    appt = db.session.get(Appointment, appt_id)
    if not appt or appt.status != "booked" or g.user_id not in (appt.doctor_id, appt.patient_id):
        return jsonify(error="غير مسموح بدخول المكالمة"), 403
    user = db.session.get(User, g.user_id)
    room = f"appt-{appt.id}"
    token = jwt.encode({
        "aud": "video",          # التذكرة دي تنفع لخدمة الفيديو بس
        "room": room,
        "user_id": user.id,
        "name": user.name,
        "role": g.role,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=30),
    }, SECRET_KEY, algorithm="HS256")
    return jsonify(token=token, room=room)


# ---------- مشترك ----------
@app.get("/api/appointments")
@login_required()
def my_appointments():
    """مواعيدي أنا: لو دكتور بيشوف مواعيده، ولو مريض بيشوف حجوزاته (مع الأسماء)"""
    column = Appointment.doctor_id if g.role == "doctor" else Appointment.patient_id
    appts = Appointment.query.filter(column == g.user_id).order_by(Appointment.start_time).all()
    names = names_for([a.doctor_id for a in appts] + [a.patient_id for a in appts])
    return jsonify([a.to_dict(names) for a in appts])


@app.get("/api/records/<int:patient_id>")
@login_required()
def get_records(patient_id):
    if g.role == "patient":
        # المريض يشوف سجله هو بس
        if g.user_id != patient_id:
            return jsonify(error="غير مسموح"), 403
    else:
        # الدكتور يشوف سجل مريض عنده موعد معاه بس
        has_appt = Appointment.query.filter_by(
            doctor_id=g.user_id, patient_id=patient_id, status="booked").first()
        if not has_appt:
            return jsonify(error="غير مسموح"), 403
    records = PatientRecord.query.filter_by(patient_id=patient_id).order_by(
        PatientRecord.created_at.desc()).all()
    names = names_for([patient_id] + [r.doctor_id for r in records])
    return jsonify([r.to_dict(names) for r in records])


# =====================================================
# 5) إنشاء الجداول عند التشغيل (مع إعادة المحاولة لحد ما الداتابيز تجهز)
# =====================================================
def init_db(retries=10):
    """بيعمل الجداول. في Kubernetes ممكن كذا نسخة من الـ backend تشتغل مع بعض،
    فبنستخدم advisory lock في Postgres عشان نسخة واحدة بس تعمل الجداول كل مرة."""
    for i in range(retries):
        try:
            with app.app_context():
                with db.engine.connect() as conn:
                    is_pg = conn.dialect.name == "postgresql"
                    if is_pg:
                        conn.execute(text("SELECT pg_advisory_lock(727274)"))
                    try:
                        db.metadata.create_all(bind=conn)
                        conn.commit()
                    finally:
                        conn.rollback()
                        if is_pg:
                            conn.execute(text("SELECT pg_advisory_unlock(727274)"))
                            conn.commit()
            return
        except OperationalError:
            print(f"الداتابيز لسه مش جاهزة، محاولة {i + 1}/{retries}...")
            time.sleep(3)
    raise RuntimeError("مقدرتش أتصل بالداتابيز")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
