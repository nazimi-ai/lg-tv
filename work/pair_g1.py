import asyncio
import io
import os
import subprocess
from pathlib import Path

from PIL import Image, ImageOps

from tv_capture import connect_tv, read_pin, screenshot


async def main():
    os.umask(0o077)
    host = os.environ.get("TV_WIRED", "LGwebOSTV.local")
    pin = read_pin()
    tv = await connect_tv(host, pin)
    try:
        await tv.launch_app(next(a['id'] for a in await tv.get_apps_all() if a.get('title')=='Developer Mode'))
        await tv.button('UP')
        await asyncio.sleep(1.5)
        data = await screenshot(tv, host, pin)
        im = Image.open(io.BytesIO(data))
        area=im.crop((200,332,525,490))
        area=ImageOps.autocontrast(area.convert('L')).resize((1300,632))
        buf=io.BytesIO()
        area.save(buf,format='PNG')
        code=subprocess.run(['work/fastcode'],input=buf.getvalue(),capture_output=True,timeout=10)
        if code.returncode or len(code.stdout)!=6:
            raise RuntimeError('Pairing code could not be read.')
        cli=Path('work/sdk/node_modules/.bin')
        env=dict(os.environ, APPDATA=str(Path('work/cli-state').resolve()))
        proc=subprocess.Popen([cli/'ares-novacom','-d','ridgeline-g1','--getkey'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env)
        prompt=b''
        while not prompt.endswith(b'input passphrase:'):
            byte=proc.stdout.read(1)
            if not byte: raise RuntimeError('LG key retrieval failed.')
            prompt+=byte
        proc.communicate(code.stdout+b'\n',timeout=12)
        if proc.returncode: raise RuntimeError('LG key registration failed.')
        verify=subprocess.run([cli/'ares-device','-d','ridgeline-g1','--system-info'],env=env,capture_output=True,timeout=20)
        if verify.returncode: raise RuntimeError('LG CLI did not authenticate.')
        print(verify.stdout.decode())
    finally:
        await tv.disconnect()
asyncio.run(main())
