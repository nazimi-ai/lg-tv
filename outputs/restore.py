#!/usr/bin/env python3
"""Guide restoration of verified menu changes in reverse order, using the saved TV images."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
journal = json.loads((root / "changes.json").read_text())
if journal["model"] != "OLED65G1PUA":
    raise SystemExit("Unexpected TV model in journal.")
print("Press Home on the LG remote to return to LG Home. Ridgeline can stay installed.")
changes = journal["changes"]
if not changes:
    print("No TV changes recorded. Nothing to restore.")
for entry in reversed(changes):
    photo = root / entry["before_image"]
    if not photo.is_file():
        raise SystemExit(f"Missing baseline image: {photo}")
    print(f'On the OLED65G1PUA open {entry["menu"]}.')
    print(f'Restore {entry["setting"]} to {entry["original_value"]}. Compare with {photo}.')
    input("Press Return after verifying the original value on the TV, or Ctrl-C to stop. ")
