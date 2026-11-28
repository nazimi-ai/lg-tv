"""Capture a private baseline; return nonzero if any requested capture fails."""
import asyncio
import json
import os
from pathlib import Path

from tv_capture import connect_tv, new_run, read_pin, screenshot

FILES = ("system.json", "software.json", "apps.json", "inputs.json", "home-settings.json", "screen.jpg")


HOME_KEYS = ("homePromotion", "livePlus", "homeAutoLaunch")


def validate_record(name, value):
    if name in ("apps.json", "inputs.json"):
        if not isinstance(value, list) or not all(
            isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"].strip()
            for item in value
        ):
            raise ValueError("Expected an inventory of entries with IDs")
        return
    if not isinstance(value, dict) or value.get("returnValue") is False:
        raise ValueError("Invalid TV response")
    if name == "system.json":
        serial = value.get("serialNumber")
        if not isinstance(serial, str) or not serial.strip():
            raise ValueError("Missing TV identity")
    elif name == "software.json":
        if not any(key != "returnValue" and field is not None and field != "" for key, field in value.items()):
            raise ValueError("Missing software information")
    elif name == "home-settings.json":
        settings = value.get("settings", value)
        if not isinstance(settings, dict) or any(settings.get(key) is None for key in HOME_KEYS):
            raise ValueError("Incomplete home settings")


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
                 lambda: tv.get_system_settings("option", list(HOME_KEYS)),
                 lambda: get_image(tv))
        for name, read in zip(FILES, reads):
            try:
                value = await asyncio.wait_for(read(), 15)
                if name == "screen.jpg":
                    data = value  # The downloader already decoded and checked the JPEG.
                else:
                    validate_record(name, value)
                    data = json.dumps(value, indent=2).encode()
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
        return await connect_tv(host, pin)

    return await capture(Path("outputs/tv-baseline"), connect, lambda tv: screenshot(tv, host, pin))


if __name__ == "__main__":
    raise SystemExit(0 if asyncio.run(main()) else 1)
