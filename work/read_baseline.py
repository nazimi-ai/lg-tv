import sys
import asyncio, json, os
from pathlib import Path
from bscpylgtv import WebOsClient

sys.path.insert(0, str(Path(__file__).resolve().parent / "power-on"))
from tv_tls import pinned_context

async def main():
    os.umask(0o077)
    tv = await WebOsClient.create(os.environ.get("TV_WIFI", "LGwebOSTV.local"),key_file_path='work/tv-pairing.sqlite',states=[],timeout_connect=6,connect_retry_attempts=1)
    tv._ssl_context = pinned_context(Path("work/tv-cert.sha256").read_text().strip())
    await asyncio.wait_for(tv.connect(),85)
    try:
        dest=Path('outputs/tv-baseline')
        dest.mkdir(exist_ok=True)
        for name, read in [('system',tv.get_system_info),('software',tv.get_software_info),('apps',tv.get_apps_all),('inputs',tv.get_inputs),('home-settings',lambda:tv.get_system_settings('option',['homePromotion','livePlus','homeAutoLaunch'])),('capture-response',tv.take_screenshot)]:
            try:
                result=await asyncio.wait_for(read(),10)
                (dest/(name+'.json')).write_text(json.dumps(result,indent=2))
                print('Saved',name,flush=True)
            except Exception as err:
                print(name, type(err).__name__,str(err)[:180],flush=True)
    finally:
        await tv.disconnect()
asyncio.run(main())
