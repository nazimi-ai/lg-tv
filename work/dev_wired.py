import os
import asyncio, ssl, urllib.request, os
from pathlib import Path
import io, sys
sys.path.append("/Library/Frameworks/Python.framework/Versions/3.11/lib/python3.11/site-packages")
from PIL import Image,ImageDraw
from bscpylgtv import WebOsClient
async def main():
 os.umask(0o077)
 tv=await WebOsClient.create(os.environ.get("TV_WIFI", "LGwebOSTV.local"),key_file_path='work/tv-pairing.sqlite',states=[])
 old = tv
 tv = await WebOsClient.create(os.environ.get("TV_WIRED", "LGwebOSTV.local"), client_key=old.client_key, storage=old.storage,states=[])
 await asyncio.wait_for(tv.connect(),20)
 dest=Path('outputs/tv-baseline')
 while True:
  cmd=input('remote> ').strip()
  if cmd=='quit': break
  if cmd=='dev': await tv.launch_app(next(a['id'] for a in await tv.get_apps_all() if a.get('title')=='Developer Mode'))
  elif cmd in ['UP','DOWN','LEFT','RIGHT','ENTER','BACK','HOME']: await tv.button(cmd)
  elif cmd!='capture': continue
  await asyncio.sleep(1.1)
  result=await tv.take_screenshot()
  opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
  with opener.open(result['imageUri'],timeout=5) as r: data=r.read()
  assert data.startswith(b'\xff\xd8')
  p=dest/f'{len(list(dest.glob("*.jpg")))+1:02d}-{cmd.lower()}.jpg'
  im=Image.open(io.BytesIO(data))
  if cmd!='dock':
   ImageDraw.Draw(im).rectangle((0,335,505,540),fill='black')
   ImageDraw.Draw(im).rectangle((210,228,490,335),fill='black')
  im.save(p)
  print(p,flush=True)
 await tv.disconnect()
asyncio.run(main())
