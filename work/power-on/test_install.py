import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import install


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = self.root / "Library"
        self.dest = self.library / "Application Support/Ridgeline Power On"
        self.plist = self.library / "LaunchAgents" / (install.LABEL + ".plist")
        self.work = self.root / "work"
        (self.work / "power-on").mkdir(parents=True)
        (self.work / "tv-client/bin").mkdir(parents=True)
        (self.work / "tv-cert.sha256").write_text("1" * 64)
        (self.work / "tv-pairing.sqlite").write_text("test fixture")
        for name in ("watch.py", "tv_tls.py"):
            (self.work / "power-on" / name).write_text("v1")
        baseline = self.root / "outputs/tv-baseline"
        baseline.mkdir(parents=True)
        (baseline / "system.json").write_text(json.dumps({"serialNumber": "fixture"}))
        self.enterContext(patch.dict(install.os.environ, {"TV_BASELINE_DIR": str(baseline)}))
        self.enabled = self.loaded = False
        self.running = True
        self.enterContext(patch.object(install, "launchctl", self.launchctl))
        self.enterContext(patch.object(install.time, "sleep"))

    def launchctl(self, command, *args, check=True):
        code = 0
        output = ""
        if command == "enable":
            self.enabled = True
        elif command == "print":
            code = 0 if self.loaded else 1
            output = "state = running" if self.running else "state = waiting"
        elif command == "bootstrap":
            self.assertTrue(self.plist.is_file())
            self.assertFalse(self.loaded)
            self.assertTrue(self.enabled)
            self.loaded = True
        elif command == "bootout":
            self.assertTrue(self.loaded)
            self.loaded = False
        else:
            self.fail(command)
        return subprocess.CompletedProcess([command, *args], code, output)

    def test_install_disabled_reinstall_and_loaded_upgrade(self):
        install.install(self.root, self.library)
        self.assertTrue(self.loaded)
        state = self.dest / "status.json"
        state.write_text("retained")
        # The disable command sets both of these states.
        self.enabled = self.loaded = False
        install.install(self.root, self.library)
        self.assertTrue(self.loaded)
        (self.work / "power-on/watch.py").write_text("v2")
        install.install(self.root, self.library)
        self.assertTrue(self.loaded)
        self.assertEqual((self.dest / "watch.py").read_text(), "v2")
        self.assertEqual(state.read_text(), "retained")

    def test_failed_upgrade_restores_previous_files_and_service(self):
        install.install(self.root, self.library)
        (self.work / "power-on/watch.py").write_text("v2")
        self.running = False
        with self.assertRaisesRegex(RuntimeError, "did not start"):
            install.install(self.root, self.library)
        self.assertTrue(self.loaded)
        self.assertEqual((self.dest / "watch.py").read_text(), "v1")
