import asyncio
import io
import os
from pathlib import Path

from PIL import Image, ImageDraw

from tv_capture import connect_tv, read_pin, screenshot


async def main():
 os.umask(0o077)
 host = os.environ.get("TV_WIRED", "LGwebOSTV.local")
 pin = read_pin()
 tv = await connect_tv(host, pin, timeout=20)
 dest=Path('outputs/tv-baseline')
 while True:
  cmd=input('remote> ').strip()
  if cmd=='quit': break
  if cmd=='dev': await tv.launch_app(next(a['id'] for a in await tv.get_apps_all() if a.get('title')=='Developer Mode'))
  elif cmd in ['UP','DOWN','LEFT','RIGHT','ENTER','BACK','HOME']: await tv.button(cmd)
  elif cmd!='capture': continue
  await asyncio.sleep(1.1)
  data = await screenshot(tv, host, pin)
  p=dest/f'{len(list(dest.glob("*.jpg")))+1:02d}-{cmd.lower()}.jpg'
  im=Image.open(io.BytesIO(data))
  if cmd!='dock':
   ImageDraw.Draw(im).rectangle((0,335,505,540),fill='black')
   ImageDraw.Draw(im).rectangle((210,228,490,335),fill='black')
  im.save(p)
  print(p,flush=True)
 await tv.disconnect()
asyncio.run(main())
