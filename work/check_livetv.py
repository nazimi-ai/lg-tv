import os
import subprocess
import asyncio, json, os, ssl, urllib.request, sys
from pathlib import Path
from bscpylgtv import WebOsClient
async def main():
 os.umask(0o077)
 old=await WebOsClient.create(os.environ.get("TV_WIFI", "LGwebOSTV.local"),key_file_path='work/tv-pairing.sqlite',states=[])
 tv=await WebOsClient.create(os.environ.get("TV_WIRED", "LGwebOSTV.local"),client_key=old.client_key,storage=old.storage,states=[])
 await tv.connect()
 dest=Path('outputs/dock-verification')
 dest.mkdir(exist_ok=True)
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
 async def snap(name):
  uri=(await tv.take_screenshot())['imageUri']
  from urllib.parse import urlsplit
  u=urlsplit(uri)
  uri=u._replace(netloc=(os.environ.get("TV_WIRED", "LGwebOSTV.local") + ":3001")).geturl()
  for attempt in range(3):
   try:
    with op.open(uri,timeout=5) as r: data=r.read()
    break
   except OSError:
    if attempt==2: raise
  assert data.startswith(b'\xff\xd8')
  (dest/(name+'.jpg')).write_bytes(data)
 try:
  dock='local.ridgeline.dock'
  await tv.launch_app(dock)
  for _ in range(10):
   if await tv.get_current_app()==dock: break
   await asyncio.sleep(.5)
  print('Initial foreground:',await tv.get_current_app(),flush=True)
  assert await tv.get_current_app()==dock
  await snap('dock')
  await tv.button('LEFT')
  await asyncio.sleep(.5)
  await tv.button('ENTER')
  await asyncio.sleep(.7)
  await snap('next-landscape')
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
