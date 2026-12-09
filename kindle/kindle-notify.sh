#!/usr/bin/env bash
# ~/.local/bin/kindle-notify.sh
# Run by kindle-connected.service. Anything echoed here lands in
#   journalctl --user -u kindle-connected
set -euo pipefail

echo "Kindle connected, sending notification"
notify-send \
  --app-name="Daily Scroll" \
  --icon=drive-removable-media \
  --urgency=normal \
  "Kindle connected" \
  "Ready for today's edition."
