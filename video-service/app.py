"""
Video signaling service (FastAPI + WebSocket)

بيعمل دور واحد بس: يوصّل رسائل الاتصال (offer / answer / candidate)
بين الدكتور والمريض. الفيديو نفسه بيعدي مباشرة بينهم (WebRTC peer-to-peer).
الدخول بيتم بتذكرة (JWT) بيطلعها الـ backend للدكتور أو المريض صاحب الموعد بس.
"""
import os
import json

import jwt
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from prometheus_client import Gauge, Counter, generate_latest, CONTENT_TYPE_LATEST

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
MAX_PER_ROOM = 2                       # دكتور + مريض بس
ALLOWED = {"offer", "answer", "candidate"}

app = FastAPI()
rooms: dict[str, list[WebSocket]] = {}  # اسم الغرفة -> الأطراف المتصلة

# ---------- metrics لـ Prometheus ----------
ACTIVE_CONN = Gauge("video_active_connections", "عدد الاتصالات النشطة")
ACTIVE_ROOMS = Gauge("video_active_rooms", "عدد الغرف النشطة")
JOINS = Counter("video_joins_total", "عدد مرات الدخول للغرف")
REJECTED = Counter("video_rejected_total", "عدد الاتصالات المرفوضة", ["reason"])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str = ""):
    await ws.accept()

    # 1) التحقق من التذكرة
    try:
        claims = jwt.decode(token, SECRET_KEY, algorithms=["HS256"], audience="video")
        room = claims["room"]
    except (jwt.PyJWTError, KeyError):
        REJECTED.labels("bad_token").inc()
        await ws.close(code=4001)
        return

    # 2) الغرفة فيها مكان؟
    peers = rooms.setdefault(room, [])
    if len(peers) >= MAX_PER_ROOM:
        REJECTED.labels("room_full").inc()
        await ws.close(code=4003)
        return

    others = list(peers)
    peers.append(ws)
    JOINS.inc()
    ACTIVE_CONN.inc()
    ACTIVE_ROOMS.set(len(rooms))

    # 3) عرّف الطرفين
    await ws.send_text(json.dumps({"type": "joined", "peers": len(others)}))
    for p in others:
        await p.send_text(json.dumps({"type": "peer-joined", "name": claims.get("name", "")}))

    # 4) وصّل الرسائل للطرف التاني
    try:
        while True:
            raw = await ws.receive_text()
            if len(raw) > 65536:
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            if msg.get("type") not in ALLOWED:
                continue
            for p in rooms.get(room, []):
                if p is not ws:
                    await p.send_text(raw)
    except WebSocketDisconnect:
        pass
    finally:
        if ws in rooms.get(room, []):
            rooms[room].remove(ws)
        for p in rooms.get(room, []):
            try:
                await p.send_text(json.dumps({"type": "peer-left"}))
            except Exception:
                pass
        if not rooms.get(room):
            rooms.pop(room, None)
        ACTIVE_CONN.dec()
        ACTIVE_ROOMS.set(len(rooms))
