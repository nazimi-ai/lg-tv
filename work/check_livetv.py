import asyncio
import os
import subprocess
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
  before = await snap('dock')
  await tv.button('LEFT')
  await asyncio.sleep(.5)
  await tv.button('ENTER')
  await asyncio.sleep(.7)
  after = await snap('next-landscape')
  if await tv.get_current_app() != dock:
   raise RuntimeError('Next landscape left Ridgeline')
  verify_landscape(before, after)
  for i,app in enumerate(['netflix','com.wbd.stream','com.apple.appletv','amazon','com.webos.app.livetv','com.webos.app.lgchannels']):
   if app!='com.webos.app.livetv': continue
   # Reopen as a fresh instance for predictable initial focus.
   subprocess.run(['work/sdk/node_modules/.bin/ares-launch','-d','ridgeline-g1','-c',dock],env=dict(os.environ,APPDATA=str(Path('work/cli-state').resolve())),capture_output=True,check=True)
   await asyncio.sleep(.7)
   await tv.launch_app(dock)
   await asyncio.sleep(5)
   for _ in range(i): await tv.button('RIGHT'); await asyncio.sleep(.65)
   await snap('tile-'+app)
   await tv.button('ENTER')
   for _ in range(8):
    await asyncio.sleep(.7)
    if await tv.get_current_app()==app: break
   actual=await tv.get_current_app()
   await snap('launch-'+app)
   print(app,'OK' if app==actual else 'did not open: '+str(actual),flush=True)
   if actual!=dock: await tv.launch_app(dock); await asyncio.sleep(1)
  await tv.launch_app(dock)
 finally: await tv.disconnect()
asyncio.run(main())
