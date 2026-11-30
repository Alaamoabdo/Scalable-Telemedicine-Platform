"""
اختبار خدمة الفيديو على سيرفر uvicorn حقيقي (مش TestClient)،
عشان الاتصالات المتعددة بتشتغل زي الواقع.
"""
import asyncio
import datetime
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

import jwt
import pytest
import websockets
from websockets.exceptions import ConnectionClosed

SECRET = "test-secret"
SERVICE_DIR = os.path.join(os.path.dirname(__file__), "..")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def port():
    p = free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(p)],
        cwd=SERVICE_DIR, env=dict(os.environ, SECRET_KEY=SECRET),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{p}/health", timeout=1)
            break
        except Exception:
            time.sleep(0.3)
    else:
        proc.kill()
        pytest.fail("video service did not start")
    yield p
    proc.terminate()
    proc.wait(timeout=10)


def ticket(room="appt-1", name="x", aud="video", secret=SECRET, minutes=5):
    exp = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
    return jwt.encode({"aud": aud, "room": room, "name": name, "exp": exp}, secret, algorithm="HS256")


def run(coro):
    return asyncio.run(asyncio.wait_for(coro, 30))


async def close_code(port, token):
    async with websockets.connect(f"ws://127.0.0.1:{port}/ws?token={token}") as ws:
        try:
            await asyncio.wait_for(ws.recv(), 5)
            return "accepted"
        except ConnectionClosed as e:
            return e.rcvd.code


async def recv_json(ws):
    return json.loads(await asyncio.wait_for(ws.recv(), 5))


def test_health_and_metrics(port):
    assert json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/health")) == {"status": "ok"}
    body = urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics").read().decode()
    assert "video_active_rooms" in body


@pytest.mark.parametrize("token_factory", [
    lambda: "garbage",
    lambda: ticket(aud="other"),
    lambda: ticket(secret="wrong-secret"),
    lambda: ticket(minutes=-5),
], ids=["garbage", "wrong-audience", "wrong-secret", "expired"])
def test_invalid_tickets_are_rejected(port, token_factory):
    assert run(close_code(port, token_factory())) == 4001


def test_two_peers_can_exchange_signaling(port):
    async def scenario():
        url = f"ws://127.0.0.1:{port}/ws?token="
        async with websockets.connect(url + ticket(room="r-relay", name="دكتور")) as doc:
            assert await recv_json(doc) == {"type": "joined", "peers": 0}
            async with websockets.connect(url + ticket(room="r-relay", name="مريض")) as pat:
                assert await recv_json(pat) == {"type": "joined", "peers": 1}
                assert await recv_json(doc) == {"type": "peer-joined", "name": "مريض"}

                await doc.send(json.dumps({"type": "offer", "sdp": {"type": "offer", "sdp": "x"}}))
                assert (await recv_json(pat))["type"] == "offer"
                await pat.send(json.dumps({"type": "answer", "sdp": {"type": "answer", "sdp": "y"}}))
                assert (await recv_json(doc))["type"] == "answer"

                # نوع رسالة غير مسموح: بيتجاهل، والرسالة اللي بعده توصل
                await doc.send(json.dumps({"type": "hack"}))
                await doc.send(json.dumps({"type": "candidate", "candidate": {"c": 1}}))
                assert (await recv_json(pat))["type"] == "candidate"
            assert await recv_json(doc) == {"type": "peer-left"}
    run(scenario())


def test_third_peer_is_rejected_and_rooms_are_isolated(port):
    async def scenario():
        url = f"ws://127.0.0.1:{port}/ws?token="
        async with websockets.connect(url + ticket(room="r-full")) as a:
            await recv_json(a)
            async with websockets.connect(url + ticket(room="r-full")) as b:
                await recv_json(b)
                assert await close_code(port, ticket(room="r-full")) == 4003
                # غرفة تانية مستقلة مش بتتأثر
                async with websockets.connect(url + ticket(room="r-other")) as c:
                    assert await recv_json(c) == {"type": "joined", "peers": 0}
    run(scenario())
