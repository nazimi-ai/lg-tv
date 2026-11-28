import asyncio
import os

from tv_capture import connect_tv, read_pin


async def main():
 host = os.environ.get("TV_WIFI", "LGwebOSTV.local")
 pin = read_pin()
 tv = await connect_tv(host, pin)
 await tv.send_enter_key()
 await tv.disconnect()
asyncio.run(main())
