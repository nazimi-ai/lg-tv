import asyncio
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from PIL import Image
import check_dock
import read_baseline
import tv_capture


def jpeg(sky="black", dock="black"):
    out = io.BytesIO()
    frame = Image.new("RGB", (96, 64), sky)
    frame.paste(dock, (0, 48, 96, 64))
    frame.save(out, "JPEG")
    return out.getvalue()


class ConnectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_wired_client_uses_enrolled_peer_before_registration(self):
        tv = AsyncMock()
        tv.storage.get_key.return_value = "test-only"
        context = object()

        async def register():
            self.assertIs(tv._ssl_context, context)
            self.assertEqual(tv.client_key, "test-only")

        tv.connect.side_effect = register
        with patch.dict(tv_capture.os.environ, {"TV_WIFI": "wifi"}), \
             patch.object(tv_capture, "pinned_context", return_value=context) as pin, \
             patch.object(tv_capture.WebOsClient, "create", return_value=tv):
            self.assertIs(await tv_capture.connect_tv("wired", "enrolled"), tv)
        pin.assert_called_once_with("enrolled")
        tv.storage.get_key.assert_awaited_once_with("wifi")
        tv.connect.assert_awaited_once()

    async def test_invalid_pin_never_opens_a_connection(self):
        with patch.object(tv_capture.WebOsClient, "create") as create:
            with self.assertRaises(ValueError):
                await tv_capture.connect_tv("tv", "invalid")
        create.assert_not_called()


class BackupTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.tv = AsyncMock()
        self.tv.get_system_info.return_value = {"serialNumber": "simulated"}
        self.tv.get_software_info.return_value = {"version": "test"}
        self.tv.get_apps_all.return_value = []
        self.tv.get_inputs.return_value = []
        self.tv.get_system_settings.return_value = {"returnValue": True, "settings": dict.fromkeys(read_baseline.HOME_KEYS, False)}
        self.connect = AsyncMock(return_value=self.tv)
        self.image = AsyncMock(return_value=jpeg())

    async def capture(self):
        return await read_baseline.capture(self.root, self.connect, self.image)

    async def test_two_complete_runs_keep_independent_images_and_manifests(self):
        self.assertTrue(await self.capture())
        first = (self.root / "latest").resolve()
        self.assertTrue(await self.capture())
        self.assertNotEqual(first, (self.root / "latest").resolve())
        self.assertEqual((first / "screen.jpg").read_bytes(), jpeg())
        manifest = json.loads((first / "manifest.json").read_text())
        self.assertEqual(manifest["files"], dict.fromkeys(read_baseline.FILES, "saved"))
        self.assertEqual(manifest["status"], "complete")

    async def test_partial_retry_keeps_good_backup_and_reports_all_failures(self):
        self.assertTrue(await self.capture())
        first = (self.root / "latest").resolve()
        self.tv.get_system_settings.side_effect = PermissionError()
        self.image.side_effect = ValueError("invalid JPEG")
        self.assertFalse(await self.capture())
        partial, = [p for p in self.root.iterdir() if p.resolve() != first and not p.is_symlink()]
        manifest = json.loads((partial / "manifest.json").read_text())
        self.assertEqual(manifest["status"], "partial")
        self.assertEqual(manifest["files"]["home-settings.json"], "failed: PermissionError")
        self.assertEqual(manifest["files"]["screen.jpg"], "failed: ValueError")
        self.assertTrue((partial / "inputs.json").is_file())
        self.assertFalse((partial / "screen.jpg").exists())
        self.assertEqual((self.root / "latest").resolve(), first)

    async def test_missing_inventory_cannot_replace_good_backup(self):
        self.assertTrue(await self.capture())  # Empty lists are valid inventory.
        good = (self.root / "latest").resolve()
        self.tv.get_apps_all.return_value = None
        self.tv.get_inputs.return_value = None
        self.assertFalse(await self.capture())
        partial, = [p for p in self.root.iterdir() if p.resolve() != good]
        manifest = json.loads((partial / "manifest.json").read_text())
        self.assertEqual(manifest["status"], "partial")
        for name in ("apps.json", "inputs.json"):
            self.assertEqual(manifest["files"][name], "failed: ValueError")
            self.assertFalse((partial / name).exists())
        self.assertEqual((self.root / "latest").resolve(), good)

    def test_rejects_incomplete_records(self):
        for name, value in (
            ("apps.json", {"apps": []}), ("inputs.json", [{}]), ("system.json", {"serialNumber": " "}),
            ("software.json", {"returnValue": True}),
            ("home-settings.json", {"settings": {"homePromotion": False}}),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                read_baseline.validate_record(name, value)

    async def test_connection_failure_creates_no_latest(self):
        self.connect.side_effect = TimeoutError()
        self.assertFalse(await self.capture())
        run, = self.root.iterdir()
        self.assertEqual(json.loads((run / "manifest.json").read_text())["status"], "connection-failed")

    def test_screenshot_download_checks_peer_and_rejects_truncated_data(self):
        import hashlib
        http = MagicMock()
        http.sock.getpeercert.return_value = b"peer"
        pin = hashlib.sha256(b"peer").hexdigest()
        reply = http.getresponse.return_value
        reply.status = 200
        uri = "https://other-address:3001/resources/current.jpg"
        with patch.object(tv_capture.http.client, "HTTPSConnection", return_value=http):
            with self.assertRaises(tv_capture.ssl.SSLCertVerificationError):
                tv_capture.download_jpeg("paired-tv", uri, "0" * 64)
            http.request.assert_not_called()
            reply.read.return_value = jpeg()
            self.assertEqual(tv_capture.download_jpeg("paired-tv", uri, pin), jpeg())
            http.request.assert_called_with("GET", "/resources/current.jpg")
            reply.read.return_value = jpeg()[:50]
            with self.assertRaises(OSError):
                tv_capture.download_jpeg("paired-tv", uri, pin)


class DockTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, expected, installed, change_sky=True, landscape_app=None):
        tv = AsyncMock()
        tv.foreground = check_dock.DOCK
        sky = "#416580"

        async def snap(name):
            return jpeg(sky, dock="white" if tv.focus == len(installed) else "black")

        async def reset():
            tv.focus = 0
            tv.foreground = check_dock.DOCK

        async def press(key):
            nonlocal sky
            if key == "RIGHT":
                tv.focus += 1
            elif key == "LEFT":
                tv.focus = len(installed)
            elif tv.focus < len(installed):
                tv.foreground = installed[tv.focus]
            else:
                if change_sky:
                    sky = "#31475e"
                if landscape_app:
                    tv.foreground = landscape_app

        tv.button.side_effect = press
        tv.get_current_app.side_effect = lambda: tv.foreground
        try:
            await check_dock.verify(tv, expected, reset, snap, timeout=0, delay=AsyncMock())
        finally:
            tv.launch_app.assert_awaited_with(check_dock.DOCK)

    async def test_current_favorites_and_custom_order(self):
        path = Path(__file__).resolve().parents[1] / "outputs/Ridgeline/favorites.js"
        ids = check_dock.favorites(path)
        self.assertIn("hulu", ids)
        self.assertIn("youtube.leanback.v4", ids)
        await self.exercise(ids, ids)
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "favorites.js"
            source.write_text('const favorites = [{id:"second"},{id:"new.app"},{id:"first"}];')
            await self.exercise(check_dock.favorites(source), ["second", "new.app", "first"])

    async def test_focus_change_alone_cannot_pass_landscape_check(self):
        with self.assertRaisesRegex(RuntimeError, "did not change the sky"):
            await self.exercise(["netflix"], ["netflix"], change_sky=False)

    async def test_landscape_cannot_pass_by_opening_another_app(self):
        with self.assertRaisesRegex(RuntimeError, "left Ridgeline"):
            await self.exercise(["netflix"], ["netflix"], landscape_app="netflix")

    async def test_wrong_app_is_a_failure(self):
        with self.assertRaisesRegex(RuntimeError, "expected livetv, foreground was 'hulu'"):
            await self.exercise(["netflix", "livetv"], ["netflix", "hulu"])

    async def test_unchanged_foreground_is_a_failure(self):
        with self.assertRaisesRegex(RuntimeError, "local.ridgeline.dock"):
            await self.exercise(["netflix"], [check_dock.DOCK])
