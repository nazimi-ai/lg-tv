"""Launch Ridgeline when the paired LG G1 wakes. Run as a macOS login agent."""
import asyncio
import json
import os
import socket
import time
from pathlib import Path

from bscpylgtv import WebOsClient

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "target.json").read_text())
STATE = ROOT / "status.json"
DOCK = "local.ridgeline.dock"
OFF = {"Power Off", "Suspend", "Active Standby", "Standby"}
STARTUP = {"", "com.webos.app.home", "com.webos.app.livetv",
           "com.webos.app.launcher", "com.webos.app.nosignal"}
state = json.loads(STATE.read_text()) if STATE.exists() else {}
last_report = None


def save(**changes):
    state.update(changes)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE)


def report(message):
    global last_report
    if message != last_report:
        print(time.strftime("%Y-%m-%d %H:%M:%S"), message, flush=True)
        last_report = message


async def session(host, key):
    tv = await WebOsClient.create(host, client_key=key, states=[],
                                  connect_retry_attempts=1, timeout_connect=2)
    try:
        await asyncio.wait_for(tv.connect(), 5)
        info = await asyncio.wait_for(tv.get_system_info(), 4)
        if info.get("serialNumber") != CONFIG["serial"]:
            raise ValueError("Unexpected TV identity")

        async def observe(payload):
            if payload.get("state") in OFF or payload.get("processing") == "Request Power Off":
                if state.get("pending") != "standby":
                    save(pending="standby")
                    report("Standby detected. Waiting for power-on.")

        await asyncio.wait_for(tv.subscribe_power(observe), 5)
        while tv.is_connected():
            power = await asyncio.wait_for(tv.get_power_state(), 5)
            await observe(power)
            now = time.time()
            if power.get("state") == "Active" and power.get("processing") != "Request Power Off":
                pending = state.get("pending")
                if now - state.get("last_active", now) >= 25 and not pending:
                    pending = "reconnected"
                    save(pending=pending)
                if pending:
                    app = await asyncio.wait_for(tv.get_current_app(), 5)
                    if app == DOCK:
                        save(pending=None)
                        report("Ridgeline is already open.")
                    elif pending == "reconnected" and app not in STARTUP and not (app or "").startswith("com.webos.app.hdmi"):
                        save(pending=None)
                        report("Connection resumed during an active app. Left it open.")
                    else:
                        await asyncio.wait_for(tv.launch_app(DOCK), 8)
                        for _ in range(12):
                            await asyncio.sleep(1)
                            if await asyncio.wait_for(tv.get_current_app(), 5) == DOCK:
                                save(pending=None, launched_at=time.time())
                                report("Power-on launch verified on the TV.")
                                break
                        else:
                            raise RuntimeError("Launch not verified")
                if now - state.get("last_active", 0) >= 10:
                    save(last_active=now)
                if not state.get("pending"):
                    report("Monitoring the paired G1.")
            await asyncio.sleep(3)
    finally:
        if tv.connect_task and not tv.connect_task.done():
            tv.connect_task.cancel()
            await asyncio.gather(tv.connect_task, return_exceptions=True)


async def main():
    os.umask(0o077)
    paired = await WebOsClient.create(CONFIG["wifi"], key_file_path=str(ROOT / "pairing.sqlite"), states=[])
    if not paired.client_key:
        raise RuntimeError("Existing remote pairing is unavailable")
    while True:
        try:
            found = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(
                "LGwebOSTV.local", 3001, family=socket.AF_INET, type=socket.SOCK_STREAM), 2)
        except (TimeoutError, OSError):
            found = []
        hosts = list(dict.fromkeys([a[4][0] for a in found] + CONFIG["addresses"]))
        for host in hosts:
            try:
                await session(host, paired.client_key)
            except Exception as exc:
                report("Waiting for the TV or its network (" + type(exc).__name__ + ").")
        if not state.get("last_active") and not state.get("pending"):
            save(pending="reconnected")
        await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
