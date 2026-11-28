import json, os, plistlib, shutil, subprocess
from pathlib import Path
from tv_tls import pinned_context
os.umask(0o077)
pin_file = Path("work/tv-cert.sha256")
pinned_context(pin_file.read_text().strip())
workspace = Path.cwd()
dest = Path.home() / "Library/Application Support/Ridgeline Power On"
dest.mkdir(parents=True, exist_ok=True)
label = "local.ridgeline.power-on"
baseline = workspace / "outputs/tv-baseline"
default = baseline / "latest" if (baseline / "latest").is_dir() else baseline
baseline = Path(os.environ.get("TV_BASELINE_DIR", default))
serial = json.loads((baseline / "system.json").read_text())["serialNumber"]
(dest/"target.json").write_text(json.dumps(dict(serial=serial, wifi=os.environ.get("TV_WIFI", "LGwebOSTV.local"),addresses=[os.environ.get("TV_WIRED", "LGwebOSTV.local"),os.environ.get("TV_WIFI", "LGwebOSTV.local")])))
shutil.copy2("work/power-on/watch.py",dest/"watch.py")
shutil.copy2("work/power-on/tv_tls.py",dest/"tv_tls.py")
shutil.copy2(pin_file, dest/"tv-cert.sha256")
shutil.copy2("work/tv-pairing.sqlite",dest/"pairing.sqlite")
shutil.copytree("work/tv-client",dest/"runtime",symlinks=True,dirs_exist_ok=True)
job = dict(Label=label,ProgramArguments=[str(dest/"runtime/bin/python"),str(dest/"watch.py")],RunAtLoad=True,KeepAlive=True,ThrottleInterval=15,StandardOutPath=str(dest/"service.log"),StandardErrorPath=str(dest/"errors.log"))
plist=Path.home()/"Library/LaunchAgents"/(label+".plist")
plist.write_bytes(plistlib.dumps(job))
domain="gui/"+str(os.getuid())
subprocess.run(["launchctl","bootstrap",domain,str(plist)],check=True)
