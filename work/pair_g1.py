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
        await tv.launch_app(next(a['id'] for a in await tv.get_apps_all() if a.get('title')=='Developer Mode'))
        await tv.button('UP')
        await asyncio.sleep(1.5)
        uri=(await tv.take_screenshot())['imageUri']
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
        with opener.open(uri,timeout=6) as response:
            im=Image.open(io.BytesIO(response.read()))
        area=im.crop((200,332,525,490))
        area=ImageOps.autocontrast(area.convert('L')).resize((1300,632))
        buf=io.BytesIO()
        area.save(buf,format='PNG')
        pin=subprocess.run(['work/fastcode'],input=buf.getvalue(),capture_output=True,timeout=10)
        if pin.returncode or len(pin.stdout)!=6:
            raise RuntimeError('Pairing code could not be read.')
        cli=Path('work/sdk/node_modules/.bin')
        env=dict(os.environ, APPDATA=str(Path('work/cli-state').resolve()))
        proc=subprocess.Popen([cli/'ares-novacom','-d','ridgeline-g1','--getkey'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env)
        prompt=b''
        while not prompt.endswith(b'input passphrase:'):
            byte=proc.stdout.read(1)
            if not byte: raise RuntimeError('LG key retrieval failed.')
            prompt+=byte
        proc.communicate(pin.stdout+b'\n',timeout=12)
        if proc.returncode: raise RuntimeError('LG key registration failed.')
        verify=subprocess.run([cli/'ares-device','-d','ridgeline-g1','--system-info'],env=env,capture_output=True,timeout=20)
        if verify.returncode: raise RuntimeError('LG CLI did not authenticate.')
        print(verify.stdout.decode())
    finally:
        await tv.disconnect()
asyncio.run(main())
