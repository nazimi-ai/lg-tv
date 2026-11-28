"""Launch Ridgeline when the paired LG G1 wakes. Run as a macOS login agent."""
import asyncio
import json
import os
import socket
import time
from pathlib import Path

from tv_tls import pinned_context

from bscpylgtv import WebOsClient

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "status.json"
DOCK = "local.ridgeline.dock"
OFF = {"Power Off", "Suspend", "Active Standby", "Standby"}


# Discard legacy disconnect markers on upgrade. The new format records only
# transitions actually received from the pinned TV.
def load_state():
    previous = json.loads(STATE.read_text()) if STATE.exists() else {}
    if previous.get("version") == 2:
        return previous
    return {"version": 2, "pending": None}


state = {}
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


async def session(host, key, serial, pin):
    tv = await WebOsClient.create(host, client_key=key, states=[],
                                  connect_retry_attempts=1, timeout_connect=2)
    tv._ssl_context = pinned_context(pin)  # bscpylgtv 0.5.5 uses this for its registration socket.
    try:
        await asyncio.wait_for(tv.connect(), 5)
        info = await asyncio.wait_for(tv.get_system_info(), 4)
        if info.get("serialNumber") != serial:
            raise ValueError("Unexpected TV identity")

        standby_events = 0

        async def observe(payload):
            nonlocal standby_events
            if payload.get("state") in OFF or payload.get("processing") == "Request Power Off":
                standby_events += 1
                if state.get("pending") != "standby":
                    save(pending="standby")
                    report("Standby detected. Waiting for power-on.")

        await asyncio.wait_for(tv.subscribe_power(observe), 5)
        while tv.is_connected():
            generation = standby_events
            power = await asyncio.wait_for(tv.get_power_state(), 5)
            if generation != standby_events:
                continue  # A newer standby notification superseded this poll.
            await observe(power)
            if power.get("state") == "Active" and power.get("processing") != "Request Power Off":
                if state.get("pending") == "standby":
                    app = await asyncio.wait_for(tv.get_current_app(), 5)
                    if app != DOCK:
                        await asyncio.wait_for(tv.launch_app(DOCK), 8)
                        for _ in range(12):
                            await asyncio.sleep(1)
                            if await asyncio.wait_for(tv.get_current_app(), 5) == DOCK:
                                break
                        else:
                            raise RuntimeError("Launch not verified")
                    save(pending=None, launched_at=time.time())
                    report("Verified Ridgeline after standby and power-on.")
                if not state.get("pending"):
                    report("Monitoring the paired G1.")
            await asyncio.sleep(3)
    finally:
        if tv.connect_task and not tv.connect_task.done():
            tv.connect_task.cancel()
            await asyncio.gather(tv.connect_task, return_exceptions=True)


async def main():
    os.umask(0o077)
    config = json.loads((ROOT / "target.json").read_text())
    pin_file = ROOT / "tv-cert.sha256"
    while not pin_file.exists():
        report("Waiting for local TV certificate enrollment.")
        await asyncio.sleep(3)
    pin = pin_file.read_text().strip()
    state.update(load_state())
    paired = await WebOsClient.create(config["wifi"], key_file_path=str(ROOT / "pairing.sqlite"), states=[])
    if not paired.client_key:
        raise RuntimeError("Existing remote pairing is unavailable")
    while True:
        try:
            found = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(
                "LGwebOSTV.local", 3001, family=socket.AF_INET, type=socket.SOCK_STREAM), 2)
        except (TimeoutError, OSError):
            found = []
        hosts = list(dict.fromkeys([a[4][0] for a in found] + config["addresses"]))
        for host in hosts:
            try:
                await session(host, paired.client_key, config["serial"], pin)
            except Exception as exc:
                report("Waiting for the TV or its network (" + type(exc).__name__ + ").")
        await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
