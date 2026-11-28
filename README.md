# Ridgeline for LG webOS

| Before · LG Home | After · Ridgeline |
| --- | --- |
| ![LG Home with featured content, channel recommendations, and an app row](docs/images/lg-home.jpg) | ![Ridgeline on an LG TV, with nine app tiles beneath a layered mountain landscape](docs/images/ridgeline-dock.png) |

Ridgeline is a lightweight TV app with a favorites dock and rotating mountain landscapes. The TV runs HTML, CSS, and JavaScript. It loads the app logos from the package and draws the mountains on a canvas. Use the remote’s left and right buttons to select a tile and press **OK** to launch it. The mountain-and-arrow button advances the wallpaper, which also changes automatically every two minutes while Ridgeline is visible.

Tested on an **LG OLED65G1PUA** running **webOS 6.5.3-47**. The dock includes Netflix, HBO Max, Apple TV, Prime Video, Hulu, Disney+, YouTube, Live TV, and LG Channels. Each shortcut opens an app already installed on the TV. The Home button opens LG Home.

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

Install Node.js and npm on the computer. From the repository root, run the commands below in a POSIX-compatible shell such as zsh or bash. Use the same terminal for the remaining installation steps.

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
package_name=$(node -p 'const app = require("./outputs/Ridgeline/appinfo.json"); app.id + "_" + app.version + "_all.ipk"')
ares-install --device ridgeline-g1 "outputs/$package_name"
ares-launch --device ridgeline-g1 local.ridgeline.dock
```

The install command uses the package version from the app manifest. The manifest declares the permission used to open favorites through the webOS Application Manager. [LG access control groups](https://webostv.developer.lge.com/develop/guides/acg-guide)

Once installed, Ridgeline also appears in the LG app list.

To customize the dock, edit [favorites.js](outputs/Ridgeline/favorites.js) and put the corresponding artwork in [icons](outputs/Ridgeline/icons) as `<app-id>.png`. Use launch IDs from the target TV. Increment the version in [appinfo.json](outputs/Ridgeline/appinfo.json), package again, and install the new package over the existing one.

## Keep Ridgeline installed

On the TV, open **Developer Mode** and check **Remain Session**. Before the timer reaches zero, connect the TV to the internet, select **Extend**, and confirm the displayed time increases. If the timer expires and the TV reboots, LG disables Developer Mode and removes developer-installed apps. Enable Developer Mode again, pair the computer if needed, and reinstall Ridgeline. [LG session lifecycle](https://webostv.developer.lge.com/develop/getting-started/developer-mode-app)

## Open Ridgeline from the remote or at power-on

**TV-only shortcut.** With Ridgeline open, hold an unused number from **1–8** on the LG Magic Remote and confirm the Quick Access assignment. Hold that number to return to Ridgeline. Hold **0** to edit shortcuts. [LG Magic Remote guide](https://www.lg.com/uk/lg-experience/lg-lab/magic-remote-user-guide1/)

**Automatic launch with a Mac.** The optional Python watcher runs under your macOS login. It must observe standby followed by active power to launch Ridgeline. Keep the Mac awake, logged in, and on the TV’s network for both events. [Power-on watcher](work/power-on/watch.py)

### Set up remote pairing and capture a baseline

The Mac watcher and the on-TV dock check use a separate remote-control pairing. Install Python 3.11 and run the following from the repository root. On your trusted home network, enter the active IP shown on the TV. The baseline uses `TV_WIFI` even if that address is wired. If the TV has a second reachable wired address, set `TV_WIRED` to it.

```sh
printf "Active IP shown on the TV: "
read -r TV_WIFI
export TV_WIFI
export TV_WIRED="$TV_WIFI"
python3.11 -m venv work/tv-client
work/tv-client/bin/pip install 'bscpylgtv==0.5.5' Pillow
work/tv-client/bin/python work/power-on/tv_tls.py "$TV_WIFI" work/tv-cert.sha256
work/tv-client/bin/python work/read_baseline.py
```

Approve the remote pairing on the TV when prompted. The capture prints its private directory under `outputs/tv-baseline/`. Check `manifest.json` for each file’s status, `system.json` for the TV identity, and `screen.jpg` for the captured screen. A complete run updates `outputs/tv-baseline/latest`. A missing inventory or incomplete settings response marks the run partial and leaves the last complete capture available. An empty inventory list is valid.

### Install the optional macOS watcher

The installer reads the TV serial number from the baseline. If the TV denied a settings request, inspect the partial run’s `system.json` and export `TV_BASELINE_DIR` with that run’s directory before installing. Keep the same `TV_WIFI` value you used for pairing.

```sh
work/tv-client/bin/python work/power-on/install.py
launchctl print "gui/$(id -u)/local.ridgeline.power-on"
```

The watcher verifies the enrolled TV certificate before sending the pairing key and checks the TV serial number before monitoring power. Power notifications trigger wake handling. After 60 seconds without an update, it queries the power state. It sends at most one launch request per observed wake, including when the acknowledgement is lost. During an outage it waits 3 to 15 seconds between retry rounds. A verified connection resets the delay.

Run the installer to install, update, or re-enable the service after disabling it. It stages the watcher, runtime, and private pairing in your user Library, preserves wake history and logs, and checks that macOS reports the service running. To verify, put the TV in standby, turn it on, and check that Ridgeline opens. The service writes its result to `~/Library/Application Support/Ridgeline Power On/service.log`. To disable it, run [disable-ridgeline-power-on.command](outputs/disable-ridgeline-power-on.command).

## Verify the dock

With Ridgeline installed and the TV on, complete the CLI and remote pairing steps above. Confirm that the CLI device `ridgeline-g1` and `TV_WIRED` point to the same TV. Run this command from the repository root.

```sh
work/tv-client/bin/python work/check_dock.py
```

This check takes control of the screen. It verifies that **Next landscape** changes the sky while Ridgeline stays open, then launches each favorite and checks its foreground app ID. Screenshots go into a new directory under `outputs/dock-verification/`. The check exits with an error on a mismatch and attempts to reopen Ridgeline afterward.

### Run the tests without a TV

With the Python environment above and Node.js available, run the backup and dock tests. On macOS, also run the watcher and installer tests. The watcher tests use OpenSSL and a temporary local connection. The installer tests simulate the macOS service manager.

```sh
work/tv-client/bin/python -m unittest discover -s work -p test_capture_and_dock.py
work/tv-client/bin/python -m unittest discover -s work/power-on
```

## Troubleshooting and project files

| Symptom | What to check |
| --- | --- |
| Developer Mode rejects the login | First sign in to the developer website with the same full email address and LG account password. |
| The CLI cannot reach the TV | Verify the TV’s current IP, the shared network, and Dev Mode Status after reboot. If DHCP changed its IP, update the CLI device with `ares-setup-device`. |
| Key retrieval fails | Reopen Developer Mode, turn on Key Server, and enter the current on-screen passphrase with matching capitalization. |
| A tile opens the wrong app or fails | Check that the app is installed on this TV and confirm its launch ID. IDs can vary by app version or region. |
| The dock disappeared after a reboot | Check the Developer Mode session and follow the recovery steps above. |

The guided restore walks through the settings listed in the TV’s change journal. It requires the corresponding before-images at the paths in that journal. Keep personal captures, pairing databases, and keys private. [Guided restore](outputs/restore.py) · [Change journal](outputs/changes.json)
