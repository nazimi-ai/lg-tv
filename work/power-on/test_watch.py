"""Integration checks against a temporary loopback webOS endpoint."""
import asyncio
import hashlib
import json
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from websockets.asyncio.server import serve

import watch


class WatchTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        cert, key = root / "cert.pem", root / "key.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                        "-nodes", "-days", "1", "-subj", "/CN=test",
                        "-keyout", str(key), "-out", str(cert)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.pin = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        self.messages = []
        self.launches = 0
        self.initial = "Active"
        self.foreground = "com.webos.app.hdmi1"
        self.poll = asyncio.Event()
        self.server = await serve(self.handle, "127.0.0.1", 0, ssl=tls)
        self.addAsyncCleanup(self.stop_server)
        create = watch.WebOsClient.create

        async def client(*args, **kwargs):
            tv = await create(*args, **kwargs)
            tv.port = self.server.sockets[0].getsockname()[1]
            return tv

        self.enterContext(patch.object(watch.WebOsClient, "create", client))
        self.enterContext(patch.object(watch, "STATE", root / "state.json"))
        self.enterContext(patch.object(watch, "state", {"version": 2, "last_active": 0}))

    async def stop_server(self):
        self.server.close()
        await self.server.wait_closed()

    async def handle(self, ws):
        async for raw in ws:
            msg = json.loads(raw)
            self.messages.append(msg["type"])
            kind = "response"
            payload = {"returnValue": True}
            uri = msg.get("uri", "")
            if msg["type"] == "register":
                kind = "registered"
            elif uri.endswith("getSystemInfo"):
                payload["serialNumber"] = "test"
            elif msg["type"] == "subscribe":
                payload.update(subscribed=True, state=self.initial)
            elif uri.endswith("getPowerState"):
                payload["state"] = "Active"
                self.poll.set()
            elif uri.endswith("getForegroundAppInfo"):
                payload["appId"] = self.foreground
            elif uri.endswith("/launch"):
                self.foreground = msg["payload"]["id"]
                self.launches += 1
            await ws.send(json.dumps({"id": msg["id"], "type": kind, "payload": payload}))

    def session(self, pin):
        return watch.session("127.0.0.1", "test-only", "test", pin)

    async def test_wrong_pin_sends_no_registration(self):
        with self.assertRaises(ssl.SSLError):
            await self.session("0" * 64)
        self.assertEqual(self.messages, [])

    async def run_until_polled(self):
        task = asyncio.create_task(self.session(self.pin))
        try:
            await asyncio.wait_for(self.poll.wait(), 5)
            await asyncio.sleep(1.5)
            if task.done():
                task.result()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_reconnect_to_active_hdmi_leaves_it_alone(self):
        await self.run_until_polled()
        self.assertIn("register", self.messages)
        self.assertEqual(self.launches, 0)

    async def test_standby_then_active_launches_once(self):
        self.initial = "Suspend"
        await self.run_until_polled()
        self.assertEqual(self.launches, 1)
        self.assertIsNone(watch.state["pending"])

    async def test_legacy_pending_marker_is_discarded(self):
        watch.STATE.write_text('{"pending":"reconnected","last_active":0}')
        self.assertIsNone(watch.load_state()["pending"])
