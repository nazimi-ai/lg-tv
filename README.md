# Ridgeline for LG webOS

| Before · LG Home | After · Ridgeline |
| --- | --- |
| ![LG Home with featured content, channel recommendations, and an app row](docs/images/lg-home.jpg) | ![Ridgeline on an LG TV, with nine app tiles beneath a layered mountain landscape](docs/images/ridgeline-dock.png) |

Ridgeline is a lightweight TV app with a favorites dock and rotating mountain landscapes. It bundles its artwork and wallpapers locally. Use the remote’s left and right buttons to select a tile and press **OK** to launch it. The mountain-and-arrow button advances the wallpaper, which also changes automatically every two minutes.

Tested on an **LG OLED65G1PUA** running **webOS 6.5.3-47**. The dock includes Netflix, HBO Max, Apple TV, Prime Video, Hulu, Disney+, YouTube, Live TV, and LG Channels. Each shortcut opens an app already installed on the TV. The LG Home button still opens LG Home.

## 1. Create or activate an LG Developer account

1. On your computer or phone, open the [LG webOS Developer sign-in page](https://webostv.developer.lge.com/login).
2. If you already have an LG account with an email and password, sign in with it. Otherwise, select **Create Account**, register with your email address, and follow LG’s verification and account setup prompts. Complete any developer-site terms shown after signing in.
3. Use an **LG account password** for the TV app. A Gmail address works as the user ID. The TV’s Developer Mode app provides email and password fields, so a Google-only social login can leave you without a usable LG password. If you already registered that way, check your profile in LG Account before creating another account. [LG’s guidance on Google sign-in](https://forum.webostv.developer.lge.com/t/dev-mode-login-with-google-account/25212)
4. Keep your LG password on your own devices. The project and its installation commands do not need it.

## 2. Enable Developer Mode on the TV

1. Connect the TV and computer to the same local network. On the G1, press **Home → Apps**, search for **Developer Mode**, and install the app published by **LGE**.
2. Open the app. Enter the full email address you used on the developer site as **User ID**, enter your LG password, and select **Login**. Your developer nickname is not required.
3. Turn **Dev Mode Status** on, select **Restart**, and let the TV reboot.
4. Reopen **Developer Mode** and turn **Key Server** on. Note the TV’s IP address for the network connection you’re using. Leave the app open for pairing.

LG’s guide shows the [installation, reboot, and Key Server screens](https://webostv.developer.lge.com/develop/getting-started/developer-mode-app).

## 3. Pair the development computer

Install Node.js and npm on the computer. Run these commands from the repository root. Use the same terminal for the remaining installation steps.

```sh
npm install --prefix work/sdk
export PATH="$PWD/work/sdk/node_modules/.bin:$PATH"
ares-setup-device
```

Choose **add** in the device setup. Enter the following values when prompted.

| Field | Value |
| --- | --- |
| Device name | `ridgeline-g1` |
| IP address | The address displayed on your TV |
| Port | `9922` |
| SSH user | `prisoner` |
| SSH password | Leave empty |

Save the device, then request its key. At the passphrase prompt, type the **case-sensitive six-character passphrase** shown in Developer Mode on the TV.

```sh
ares-novacom --device ridgeline-g1 --getkey
ares-device --device ridgeline-g1 --system-info
```

Check that the reported model is your TV before installing. The CLI keeps the pairing key on the computer. Keep private keys, passphrases, and device configuration out of Git.

## 4. Build, install, and open Ridgeline

```sh
ares-package --no-minify -o outputs outputs/Ridgeline
ares-install --device ridgeline-g1 outputs/local.ridgeline.dock_1.0.4_all.ipk
ares-launch --device ridgeline-g1 local.ridgeline.dock
```

The filename above is for version 1.0.4. When building another version, use the filename printed by the packager. The new Ridgeline tile also appears in the LG app list.

To customize the dock, edit [favorites.js](outputs/Ridgeline/favorites.js) and put the corresponding artwork in [icons](outputs/Ridgeline/icons) as `<app-id>.png`. Use launch IDs from the target TV. Increment the version in [appinfo.json](outputs/Ridgeline/appinfo.json), package again, and install the new package over the existing one.

## Keep Ridgeline installed

Open **Developer Mode** and check **Remain Session**. The G1 used for this project showed approximately 999 hours after activation, about 41 days. While the TV has internet access and the timer is still active, select **Extend Session Time** and verify the displayed time. A weekly check leaves room for a missed renewal.

If the session expires and the TV reboots, LG disables Developer Mode and removes developer-installed apps. To recover, sign in to Developer Mode, enable it again, pair the computer if needed, and reinstall the saved package. The owner’s scheduled renewal runs separately from this repository. [LG session lifecycle](https://webostv.developer.lge.com/develop/getting-started/developer-mode-app)

## Open Ridgeline from the remote or at power-on

**TV-only shortcut.** With Ridgeline open, hold an unused number from **1–8** on the LG Magic Remote and confirm the Quick Access assignment. Hold that number to return to Ridgeline. Hold **0** to edit shortcuts.

**Automatic launch with a Mac.** The stock G1 offers LG Home or Recent Input at startup. The optional [power-on watcher](work/power-on/watch.py) runs as a macOS login service, detects the TV waking, and launches Ridgeline over the local network. The Mac must be awake, logged in, and on that network. Codex can be closed. [LG startup settings](https://www.lg.com/au/support/product-support/troubleshoot/help-library/cs-CT52001891-20153529296644OLT/)

### Optional macOS watcher setup

The watcher uses a separate LG remote-control pairing. Have the TV on and the remote handy to approve the connection. From the repo root, set the addresses to those shown on your TV. For a single network connection, use the same address for both.

```sh
export TV_WIFI="LGwebOSTV.local"
export TV_WIRED="LGwebOSTV.local"
python3.11 -m venv work/tv-client
work/tv-client/bin/pip install 'bscpylgtv==0.5.5' Pillow
# On a trusted home LAN, use the current IP shown on the physical TV.
printf "TV IP address: "
read -r tv_ip
work/tv-client/bin/python work/power-on/tv_tls.py "$tv_ip" work/tv-cert.sha256
work/tv-client/bin/python work/read_baseline.py
```

Accept the TV’s on-screen pairing request. Each invocation prints a fresh directory under `outputs/tv-baseline/`. Check its `manifest.json`, TV identity in `system.json`, and actual screenshot in `screen.jpg`. Failed reads are recorded per file and cause a nonzero exit. Missing inventories, entries without IDs, and incomplete settings are recorded as failures. Empty inventory lists are valid. Only a fully successful capture updates `outputs/tv-baseline/latest`. A TV may deny the home-settings request while the other files succeed. If you have inspected a partial run and need its system or app inventory for setup, set `TV_BASELINE_DIR` to that specific run. Older flat baseline directories remain readable. The baseline contains inventory and settings data available through the remote API. Keep it private.

```sh
work/tv-client/bin/python work/power-on/install.py
launchctl print "gui/$(id -u)/local.ridgeline.power-on"
```

The watcher checks the saved certificate on the authentication connection before sending its pairing key. A changed certificate requires deliberate re-enrollment from a trusted network. The remote, timer, backup, artwork, and verification tools use the same enrolled certificate for remote-control connections and TV image downloads. It opens Ridgeline only after observing standby followed by active power. Power notifications trigger wake handling immediately. After 60 seconds without an update, the watcher checks the current power state once. Each observed wake can trigger one launch request. If you switch apps or the acknowledgement gets lost, the watcher waits for the next standby. During an outage it spaces retry rounds from 3 to 15 seconds apart. A verified connection resets the delay.

Run the installer to install, update, or re-enable the service after disabling it. It stages the watcher, runtime, and private pairing in your user Library, preserves wake history and logs, and checks that macOS reports the service running. To verify, put the TV in standby, turn it on, and check that Ridgeline opens. The service writes its result to `~/Library/Application Support/Ridgeline Power On/service.log`. To disable it, run [disable-ridgeline-power-on.command](outputs/disable-ridgeline-power-on.command).

## Verify the dock

From the repository root, run `work/tv-client/bin/python work/check_dock.py` with the paired TV on and the CLI device configured. It compares the sky before and after pressing **Next landscape**, confirms Ridgeline kept focus, opens each app, checks its foreground ID against the order in `favorites.js`, saves screenshots in a fresh run directory, and exits with an error on a mismatch. It attempts to return to Ridgeline afterward.

For an offline check of the backup and dock scripts, run `work/tv-client/bin/python -m unittest discover -s work -p test_capture_and_dock.py`. This uses simulated TV responses and requires Node.js for loading the favorites list.

## Troubleshooting and project files

| Symptom | What to check |
| --- | --- |
| Developer Mode rejects the login | First sign in to the developer website with the same full email address and LG account password. |
| The CLI cannot reach the TV | Verify the TV’s current IP, the shared network, and Dev Mode Status after reboot. If DHCP changed its IP, update the CLI device with `ares-setup-device`. |
| Key retrieval fails | Reopen Developer Mode, turn on Key Server, and enter the current on-screen passphrase with matching capitalization. |
| A tile opens the wrong app or fails | Check that the app is installed on this TV and confirm its launch ID. IDs can vary by app version or region. |
| The dock disappeared after a reboot | Check the Developer Mode session and follow the recovery steps above. |

[App source](outputs/Ridgeline) includes the dock, navigation, wallpapers, and local icons. [Device tools](work) include baseline capture, artwork retrieval, timer checks, and on-TV verification scripts. Several scripts capture earlier revisions of the dock and change the foreground app when run. Review their target and expected layout before running them.

[Guided restore](outputs/restore.py) walks through the recorded TV settings in reverse order. It expects the owner's original before-images in a private local backup. Installing Ridgeline alone does not apply those TV settings. Screenshots, account credentials, pairing databases, and keys are excluded from the repository.
