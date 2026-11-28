"""Exercise the installed dock with the remote and compare actual foreground app IDs."""
import asyncio
import io
import json
import os
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageChops, ImageStat

from tv_capture import connect_tv, new_run, read_pin, screenshot

DOCK = "local.ridgeline.dock"


def favorites(path):
    # Evaluate the same trusted, local JS declaration loaded by the dock.
    script = """const fs = require('node:fs'), vm = require('node:vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const ids = vm.runInNewContext(source + '\\n;favorites.map(app => app.id)', {}, {timeout: 1000});
process.stdout.write(JSON.stringify(ids));"""
    ids = json.loads(subprocess.check_output(["node", "-e", script, str(path)]))
    if not ids or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", app) for app in ids):
        raise ValueError("Invalid favorites list")
    return ids


async def wait_for_app(tv, expected, timeout):
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        actual = await asyncio.wait_for(tv.get_current_app(), 5)
        if actual == expected or asyncio.get_running_loop().time() >= deadline:
            return actual
        await asyncio.sleep(.5)


def verify_landscape(before, after):
    with Image.open(io.BytesIO(before)) as first, Image.open(io.BytesIO(after)) as second:
        if first.size != second.size:
            raise RuntimeError("Screenshot dimensions changed during the landscape check")
        width, height = first.size
        sky = (width // 4, height // 16, 3 * width // 4, height // 4)
        difference = ImageChops.difference(first.crop(sky).convert("RGB"), second.crop(sky).convert("RGB"))
        # A palette change affects the whole sky. Ignore JPEG noise and small overlays.
        if max(ImageStat.Stat(difference).median) < 8:
            raise RuntimeError("Next landscape did not change the sky")


async def verify(tv, ids, reset, snap, timeout=25, delay=asyncio.sleep):
    try:
        await reset()
        before = await snap("dock")
        await tv.button("LEFT")
        await delay(.6)
        await tv.button("ENTER")
        await delay(.7)
        after = await snap("next-landscape")
        if await asyncio.wait_for(tv.get_current_app(), 5) != DOCK:
            raise RuntimeError("Next landscape left Ridgeline")
        verify_landscape(before, after)
        for index, expected in enumerate(ids):
            await reset()
            for _ in range(index):
                await tv.button("RIGHT")
                await delay(.65)
            await snap("tile-" + expected)
            await tv.button("ENTER")
            actual = await wait_for_app(tv, expected, timeout)
            await snap("launch-" + expected)
            if actual != expected:
                raise RuntimeError(f"Tile {index + 1}: expected {expected}, foreground was {actual!r}")
            print(expected, "OK")
    finally:
        await tv.launch_app(DOCK)


async def main():
    os.umask(0o077)
    ids = favorites(Path("outputs/Ridgeline/favorites.js"))
    host = os.environ.get("TV_WIRED", "LGwebOSTV.local")
    pin = read_pin()
    dest = new_run(Path("outputs/dock-verification"))
    print("Dock verification:", dest, flush=True)
    tv = await connect_tv(host, pin, timeout=15)
    try:
        async def snap(name):
            data = await asyncio.wait_for(screenshot(tv, host, pin), 15)
            (dest / (name + ".jpg")).write_bytes(data)
            return data

        cli_env = os.environ.copy()
        local_state = Path("work/cli-state")
        if (local_state / ".webos/tv/novacom-devices.json").is_file():
            cli_env.setdefault("APPDATA", str(local_state.resolve()))

        async def reset():
            await tv.launch_app(DOCK)
            if await wait_for_app(tv, DOCK, 15) != DOCK:
                raise RuntimeError("Dock did not open")
            subprocess.run(["work/sdk/node_modules/.bin/ares-launch", "-d", "ridgeline-g1", "-c", DOCK],
                           env=cli_env, check=True, timeout=20)
            await asyncio.sleep(.7)
            await tv.launch_app(DOCK)
            if await wait_for_app(tv, DOCK, 15) != DOCK:
                raise RuntimeError("Dock did not reopen")
            await asyncio.sleep(3)

        await verify(tv, ids, reset, snap)
    finally:
        await tv.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
