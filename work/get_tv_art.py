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
  apps=await tv.get_apps()
  apps += [a for a in await tv.get_apps_all() if a['id']=='com.webos.app.livetv']
  ids={'netflix','com.wbd.stream','com.apple.appletv','amazon','hulu','com.webos.app.livetv','com.webos.app.lgchannels'}
  from urllib.parse import urlsplit
  for app in apps:
   if app['id'] not in ids: continue
   print(app['id'],[k for k in app if 'icon' in k.lower()])
   uri=urlsplit(app['icon'])._replace(netloc=(os.environ.get("TV_WIRED", "LGwebOSTV.local") + ":3001")).geturl()
   try:
    with op.open(uri,timeout=6) as r: data=r.read()
    assert data.startswith(b'\x89PNG')
    Path('work/tile-art',app['id']+'.png').write_bytes(data)
   except Exception as e: print(type(e).__name__)
 finally: await tv.disconnect()
asyncio.run(main())
