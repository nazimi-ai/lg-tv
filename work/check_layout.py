import os
import asyncio, os, io, ssl, urllib.request, subprocess, sys
from pathlib import Path
from bscpylgtv import WebOsClient
sys.path.append('/Library/Frameworks/Python.framework/Versions/3.11/lib/python3.11/site-packages')
from PIL import Image,ImageOps
async def main():
    os.umask(0o077)
    old=await WebOsClient.create(os.environ.get("TV_WIFI", "LGwebOSTV.local"),key_file_path='work/tv-pairing.sqlite',states=[])
    tv=await WebOsClient.create(os.environ.get("TV_WIRED", "LGwebOSTV.local"),client_key=old.client_key,storage=old.storage,states=[])
    await tv.connect()
    try:
        uri=(await tv.take_screenshot())['imageUri']
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
        with opener.open(uri,timeout=6) as response:
            im=Image.open(io.BytesIO(response.read()))
        for y in range(255,506):
            row=im.convert('L').crop((10,y,510,y+1)).point(lambda p:255 if p>80 else 0)
            box=row.getbbox()
            if box and y%6==0: print(y,box)
        return
    finally:
        await tv.disconnect()
asyncio.run(main())
