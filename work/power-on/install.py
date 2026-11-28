"""Install or re-enable the Ridgeline login service for the current Mac user."""
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time

from tv_tls import pinned_context

LABEL = "local.ridgeline.power-on"


def launchctl(*args, check=True):
    return subprocess.run(["launchctl", *args], capture_output=True, text=True, check=check)


def verify_running(target):
    for _ in range(20):
        status = launchctl("print", target, check=False)
        if status.returncode == 0 and any(
            line.strip() == "state = running" for line in status.stdout.splitlines()
        ):
            return
        time.sleep(.25)
    raise RuntimeError("The Ridgeline service did not start. Check errors.log in its Application Support folder.")


def install(workspace, library):
    work = workspace / "work"
    pin = work / "tv-cert.sha256"
    pinned_context(pin.read_text().strip())
    baseline = workspace / "outputs/tv-baseline"
    default = baseline / "latest" if (baseline / "latest").is_dir() else baseline
    baseline = Path(os.environ.get("TV_BASELINE_DIR", default))
    serial = json.loads((baseline / "system.json").read_text())["serialNumber"]
    wifi = os.environ.get("TV_WIFI", "LGwebOSTV.local")
    wired = os.environ.get("TV_WIRED", "LGwebOSTV.local")
    dest = library / "Application Support/Ridgeline Power On"
    plist = library / "LaunchAgents" / (LABEL + ".plist")
    dest.mkdir(parents=True, exist_ok=True)
    plist.parent.mkdir(parents=True, exist_ok=True)
    job = dict(Label=LABEL, ProgramArguments=[str(dest / "runtime/bin/python"), str(dest / "watch.py")],
               RunAtLoad=True, KeepAlive=True, ThrottleInterval=15,
               StandardOutPath=str(dest / "service.log"), StandardErrorPath=str(dest / "errors.log"))
    domain = "gui/" + str(os.getuid())
    target = domain + "/" + LABEL

    with (dest / ".install.lock").open("a") as lock, tempfile.TemporaryDirectory(dir=dest) as tmp:
        fcntl.flock(lock, fcntl.LOCK_EX)
        stage = Path(tmp)
        (stage / "target.json").write_text(json.dumps(dict(serial=serial, wifi=wifi, addresses=[wired, wifi])))
        for name in ("watch.py", "tv_tls.py"):
            shutil.copy2(work / "power-on" / name, stage / name)
        shutil.copy2(pin, stage / pin.name)
        shutil.copy2(work / "tv-pairing.sqlite", stage / "pairing.sqlite")
        shutil.copytree(work / "tv-client", stage / "runtime", symlinks=True)
        (stage / plist.name).write_bytes(plistlib.dumps(job))
        # Only managed files move. Keep the last observed wake and logs across reinstalls.
        replacements = [(item, plist if item.name == plist.name else dest / item.name)
                        for item in stage.iterdir()]

        with ExitStack() as rollback:
            launchctl("enable", target)
            if launchctl("print", target, check=False).returncode == 0:
                launchctl("bootout", target)
                rollback.callback(launchctl, "bootstrap", domain, str(plist))
            for source, live in replacements:
                if live.exists():
                    previous = stage / ("previous-" + live.name)
                    live.replace(previous)
                    rollback.callback(previous.replace, live)
                source.replace(live)
                rollback.callback(live.replace, source)
            launchctl("bootstrap", domain, str(plist))
            rollback.callback(launchctl, "bootout", target)
            verify_running(target)
            rollback.pop_all()


if __name__ == "__main__":
    os.umask(0o077)
    install(Path.cwd(), Path.home() / "Library")
    print("Ridgeline power-on service is running.")
