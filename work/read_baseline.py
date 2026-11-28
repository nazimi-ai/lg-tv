"""Capture a private baseline; return nonzero if any requested capture fails."""
import asyncio
import json
import os
from pathlib import Path

from bscpylgtv import WebOsClient
from tv_capture import new_run, pinned_context, read_pin, screenshot

FILES = ("system.json", "software.json", "apps.json", "inputs.json", "home-settings.json", "screen.jpg")


def manifest(run, status, files):
    temp = run / "manifest.tmp"
    temp.write_text(json.dumps({"status": status, "files": files}, indent=2))
    temp.replace(run / "manifest.json")


async def capture(parent, connect, get_image):
    run = new_run(parent)
    files = {name: "pending" for name in FILES}
    manifest(run, "incomplete", files)
    print("Baseline:", run, flush=True)
    try:
        tv = await connect()
    except Exception as err:
        manifest(run, "connection-failed", {name: "skipped" for name in FILES})
        print("Connection failed:", type(err).__name__, flush=True)
        return False
    try:
        reads = (tv.get_system_info, tv.get_software_info, tv.get_apps_all, tv.get_inputs,
                 lambda: tv.get_system_settings("option", ["homePromotion", "livePlus", "homeAutoLaunch"]),
                 lambda: get_image(tv))
        for name, read in zip(FILES, reads):
            try:
                value = await asyncio.wait_for(read(), 15)
                if name == "system.json" and not value.get("serialNumber"):
                    raise ValueError("Missing TV identity")
                data = value if name == "screen.jpg" else json.dumps(value, indent=2).encode()
                temp = run / (name + ".tmp")
                temp.write_bytes(data)
                temp.replace(run / name)
                files[name] = "saved"
            except Exception as err:
                files[name] = "failed: " + type(err).__name__
                print(name, files[name], flush=True)
            manifest(run, "incomplete", files)
    finally:
        await tv.disconnect()
    complete = all(result == "saved" for result in files.values())
    manifest(run, "complete" if complete else "partial", files)
    if complete:
        pointer = parent / (".latest-" + run.name)
        pointer.symlink_to(run.name)
        pointer.replace(parent / "latest")
    return complete


async def main():
    os.umask(0o077)
    host = os.environ.get("TV_WIFI", "LGwebOSTV.local")
    pin = read_pin()

    async def connect():
        tv = await WebOsClient.create(host, key_file_path="work/tv-pairing.sqlite", states=[],
                                      timeout_connect=6, connect_retry_attempts=1)
        tv._ssl_context = pinned_context(pin)
        await asyncio.wait_for(tv.connect(), 85)
        return tv

    return await capture(Path("outputs/tv-baseline"), connect, lambda tv: screenshot(tv, host, pin))


if __name__ == "__main__":
    raise SystemExit(0 if asyncio.run(main()) else 1)
