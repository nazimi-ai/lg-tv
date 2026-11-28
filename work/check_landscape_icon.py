import asyncio
import os
from pathlib import Path

from check_dock import verify_landscape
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
  return data
 try:
  dock='local.ridgeline.dock'
  await tv.launch_app(dock)
  for _ in range(10):
   if await tv.get_current_app()==dock: break
   await asyncio.sleep(.5)
  print('Initial foreground:',await tv.get_current_app(),flush=True)
  assert await tv.get_current_app()==dock
  await asyncio.sleep(3)
  await tv.button('LEFT')
  await asyncio.sleep(.7)
  before = await snap('landscape-icon-focused')
  await tv.button('ENTER')
  await asyncio.sleep(.7)
  after = await snap('landscape-icon-activated')
  if await tv.get_current_app() != dock:
   raise RuntimeError('Next landscape left Ridgeline')
  verify_landscape(before, after)
 finally: await tv.disconnect()
asyncio.run(main())
