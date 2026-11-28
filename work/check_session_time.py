import asyncio
import io
import os
from pathlib import Path

from PIL import Image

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
  Image.open(io.BytesIO(data)).crop((0,453,545,530)).save(dest/'developer-session-time.png')
 prior=await tv.get_current_app()
 dev=next(a['id'] for a in await tv.get_apps_all() if a.get('title')=='Developer Mode')
 try:
  await tv.launch_app(dev)
  await asyncio.sleep(4)
  await snap('timer')
 finally:
  if prior and prior!=dev: await tv.launch_app(prior)
  await tv.disconnect()
asyncio.run(main())
