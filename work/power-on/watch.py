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
HEALTH_CHECK_SECONDS = 60
INITIAL_RETRY_SECONDS = 3
MAX_RETRY_SECONDS = 15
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


async def session(host, key, serial, pin, connected=None):
    tv = await WebOsClient.create(host, client_key=key, states=[],
                                  connect_retry_attempts=1, timeout_connect=2, ping_interval=30)
    tv._ssl_context = pinned_context(pin)  # bscpylgtv 0.5.5 uses this for its registration socket.
    try:
        await asyncio.wait_for(tv.connect(), 5)
        info = await asyncio.wait_for(tv.get_system_info(), 4)
        if info.get("serialNumber") != serial:
            raise ValueError("Unexpected TV identity")

        if connected is not None:
            connected.set()
        changed = asyncio.Event()
        standby_generation = 0
        generation = 0
        active = False

        async def observe(payload):
            nonlocal generation, standby_generation, active
            generation += 1
            shutting_down = payload.get("processing") == "Request Power Off"
            active = payload.get("state") == "Active" and not shutting_down
            if shutting_down or payload.get("state") in OFF:
                standby_generation += 1
                if state.get("pending") != "standby":
                    save(pending="standby")
                    report("Standby detected. Waiting for power-on.")
            changed.set()

        await asyncio.wait_for(tv.subscribe_power(observe), 5)
        connection = tv.connect_task
        while tv.is_connected():
            waiter = asyncio.create_task(changed.wait())
            try:
                done, _ = await asyncio.wait(
                    (waiter, connection), timeout=HEALTH_CHECK_SECONDS,
                    return_when=asyncio.FIRST_COMPLETED)
            finally:
                waiter.cancel()
                await asyncio.gather(waiter, return_exceptions=True)
            if connection.done():
                break
            if not done and not changed.is_set():
                before = generation
                power = await asyncio.wait_for(tv.get_power_state(), 5)
                if before == generation:
                    await observe(power)
            changed.clear()
            if not active:
                continue
            if state.get("pending") == "standby":
                wake = standby_generation
                app = await asyncio.wait_for(tv.get_current_app(), 5)
                if not active or wake != standby_generation:
                    continue
                if app == DOCK:
                    save(pending=None, launched_at=time.time())
                    report("Ridgeline is already open after power-on.")
                    continue

                # A dropped acknowledgement cannot tell us whether the TV launched
                # the app. Consume this wake durably before issuing the request.
                save(pending=None, launch_attempted_at=time.time())
                await asyncio.wait_for(tv.launch_app(DOCK), 8)
                save(launch_accepted_at=time.time())
                for _ in range(12):
                    await asyncio.sleep(1)
                    if not active or wake != standby_generation:
                        break
                    foreground = await asyncio.wait_for(tv.get_current_app(), 5)
                    if not active or wake != standby_generation:
                        break
                    if foreground == DOCK:
                        save(launched_at=time.time())
                        report("Verified Ridgeline after standby and power-on.")
                        break
                    if foreground and foreground != app:
                        report("Another app took focus after launch.")
                        break
                else:
                    report("Launch accepted. Ridgeline did not reach the foreground.")
            report("Monitoring the paired G1.")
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
    await monitor(config, paired.client_key, pin)


async def monitor(config, key, pin):
    delay = INITIAL_RETRY_SECONDS
    while True:
        try:
            found = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(
                "LGwebOSTV.local", 3001, family=socket.AF_INET, type=socket.SOCK_STREAM), 2)
        except (TimeoutError, OSError):
            found = []
        addresses = [a[4][0] for a in found]
        addresses.extend(host for host in config["addresses"]
                         if not found or host.lower().rstrip(".") != "lgwebostv.local")
        hosts = dict.fromkeys(addresses)
        connected = asyncio.Event()
        for host in hosts:
            try:
                await session(host, key, config["serial"], pin, connected)
            except asyncio.CancelledError:
                # The client cancels pending requests when its socket disconnects.
                if asyncio.current_task().cancelling():
                    raise
                report("TV connection closed during a request.")
            except Exception as exc:
                report("Waiting for the TV or its network (" + type(exc).__name__ + ").")
        if connected.is_set():
            delay = INITIAL_RETRY_SECONDS
        await asyncio.sleep(delay)
        delay = min(2 * delay, MAX_RETRY_SECONDS)


if __name__ == "__main__":
    asyncio.run(main())
