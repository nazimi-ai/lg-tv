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
  await asyncio.sleep(3)
  await tv.button('LEFT')
  await asyncio.sleep(.7)
  await snap('landscape-icon-focused')
  await tv.button('ENTER')
  await asyncio.sleep(.7)
  assert await tv.get_current_app()==dock
  await snap('landscape-icon-activated')
 finally: await tv.disconnect()
asyncio.run(main())
