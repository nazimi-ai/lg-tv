#!/bin/zsh
set -eu
job=local.ridgeline.power-on
domain="gui/$(id -u)"
launchctl disable "$domain/$job"
if launchctl print "$domain/$job" >/dev/null 2>&1; then
  launchctl bootout "$domain/$job"
fi
echo "Ridgeline automatic launch is disabled on this Mac."
