import asyncio
import os
from pathlib import Path

from tv_capture import connect_tv, read_pin, screenshot


async def main():
 os.umask(0o077)
 host = os.environ.get("TV_WIRED", "LGwebOSTV.local")
 pin = read_pin()
 tv = await connect_tv(host, pin)
 dest=Path('outputs/dock-verification')
 dest.mkdir(exist_ok=True)
 async def snap(name):
  data = await screenshot(tv, host, pin)
  (dest/(name+'.jpg')).write_bytes(data)
 try:
  dock='local.ridgeline.dock'
  assert await tv.get_current_app()==dock
  await snap('automatic-power-on')
 finally: await tv.disconnect()
asyncio.run(main())
