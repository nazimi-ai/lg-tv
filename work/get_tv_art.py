import asyncio
import os
from pathlib import Path

from tv_capture import connect_tv, download_image, read_pin


async def main():
 os.umask(0o077)
 host = os.environ.get("TV_WIRED", "LGwebOSTV.local")
 pin = read_pin()
 tv = await connect_tv(host, pin)
 try:
  apps=await tv.get_apps()
  apps += [a for a in await tv.get_apps_all() if a['id']=='com.webos.app.livetv']
  ids={'netflix','com.wbd.stream','com.apple.appletv','amazon','hulu','com.webos.app.livetv','com.webos.app.lgchannels'}
  for app in apps:
   if app['id'] not in ids: continue
   print(app['id'],[k for k in app if 'icon' in k.lower()])
   try:
    data = await asyncio.to_thread(download_image, host, app['icon'], pin, "PNG")
    Path('work/tile-art',app['id']+'.png').write_bytes(data)
   except Exception as e: print(type(e).__name__)
 finally: await tv.disconnect()
asyncio.run(main())
