import asyncio
import os
from pathlib import Path

from tv_capture import connect_tv, read_pin, screenshot


async def main():
 os.umask(0o077)
 host = os.environ.get("TV_WIFI", "LGwebOSTV.local")
 pin = read_pin()
 tv = await connect_tv(host, pin)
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
  data = await screenshot(tv, host, pin)
  p=dest/f'{len(list(dest.glob("*.jpg")))+1:02d}-{cmd.lower()}.jpg'
  p.write_bytes(data)
  print(p,flush=True)
 await tv.disconnect()
asyncio.run(main())
