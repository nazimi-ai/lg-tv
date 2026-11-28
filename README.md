# Ridgeline for LG webOS

A remote-controlled favorites dock with offline rotating landscapes, built for the LG G1 on webOS 6.5. The app source and launcher artwork live in `outputs/Ridgeline`. Edit `favorites.js` to change the dock order.

## Package and install

From the repository root, install the webOS CLI and package the app.

```sh
npm install --prefix work/sdk
work/sdk/node_modules/.bin/ares-package --no-minify -o outputs outputs/Ridgeline
```

Enable LG Developer Mode on the TV and pair the CLI using [LG’s setup guide](https://webostv.developer.lge.com/develop/getting-started/developer-mode-app). With the CLI device registered as `ridgeline-g1`, run:

```sh
work/sdk/node_modules/.bin/ares-install -d ridgeline-g1 outputs/local.ridgeline.dock_1.0.4_all.ipk
work/sdk/node_modules/.bin/ares-launch -d ridgeline-g1 local.ridgeline.dock
```

## Local TV tools

The Python and Swift sources in `work/` cover pairing, baseline capture, launcher artwork, on-TV verification, and session-time checks. Several scripts are snapshots from earlier dock versions. Run tools from the repository root. Set `TV_WIFI` and `TV_WIRED` to the TV addresses if its mDNS hostname does not resolve. Keep the same pairing host value across runs. Verification can change the foreground app.

For the macOS power-on watcher, create a Python 3.11 environment at `work/tv-client`, install `bscpylgtv==0.5.5` and `Pillow`, and run `work/read_baseline.py` with that environment to pair and capture local device information. Run `work/power-on/install.py` once from the root to register the per-user login service. The Mac must be awake on the TV network. The disable script in `outputs/` turns off the service.

`outputs/restore.py` walks through the recorded settings in reverse order and uses the original before-images from the owner's local backup. Device credentials, session data, and screenshots are kept locally.
