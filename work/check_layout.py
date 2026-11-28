import asyncio
import io
import os

from PIL import Image, ImageOps

from tv_capture import connect_tv, read_pin, screenshot


async def main():
    os.umask(0o077)
    host = os.environ.get("TV_WIRED", "LGwebOSTV.local")
    pin = read_pin()
    tv = await connect_tv(host, pin)
    try:
        data = await screenshot(tv, host, pin)
        im = Image.open(io.BytesIO(data))
        for y in range(255,506):
            row=im.convert('L').crop((10,y,510,y+1)).point(lambda p:255 if p>80 else 0)
            box=row.getbbox()
            if box and y%6==0: print(y,box)
        return
    finally:
        await tv.disconnect()
asyncio.run(main())
