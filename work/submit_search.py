import os
import asyncio
from bscpylgtv import WebOsClient
async def main():
 t=await WebOsClient.create(os.environ.get("TV_WIFI", "LGwebOSTV.local"),key_file_path='work/tv-pairing.sqlite',states=[])
 await t.connect()
 await t.send_enter_key()
 await t.disconnect()
asyncio.run(main())
