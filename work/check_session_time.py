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
  sys.path.append("/Library/Frameworks/Python.framework/Versions/3.11/lib/python3.11/site-packages")
  from PIL import Image
  import io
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
