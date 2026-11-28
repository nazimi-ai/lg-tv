import os
import asyncio, ssl, urllib.request, os
from pathlib import Path
from bscpylgtv import WebOsClient
async def main():
 os.umask(0o077)
 tv=await WebOsClient.create(os.environ.get("TV_WIFI", "LGwebOSTV.local"),key_file_path='work/tv-pairing.sqlite',states=[])
 await tv.connect()
 dest=Path('outputs/tv-baseline')
 while True:
  cmd=input('remote> ').strip()
  if cmd=='quit': break
  if cmd=='store': await tv.launch_app('com.webos.app.discovery')
  elif cmd=='query': await tv.insert_text('Developer Mode')
  elif cmd=='submit': await tv.send_enter()
  elif cmd=='settings': await tv.launch_app('com.palm.app.settings')
  elif cmd in ['UP','DOWN','LEFT','RIGHT','ENTER','BACK','HOME']: await tv.button(cmd)
  elif cmd!='capture': continue
  await asyncio.sleep(2)
  result=await tv.take_screenshot()
  opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
  with opener.open(result['imageUri'],timeout=5) as r: data=r.read()
  assert data.startswith(b'\xff\xd8')
  p=dest/f'{len(list(dest.glob("*.jpg")))+1:02d}-{cmd.lower()}.jpg'
  p.write_bytes(data)
  print(p,flush=True)
 await tv.disconnect()
asyncio.run(main())
