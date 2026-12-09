#!/usr/bin/env bash
# Installs the Kindle notifier. Run from this folder as your normal user
# (it calls sudo only for the udev rule).
set -euo pipefail
cd "$(dirname "$0")"

install -Dm755 kindle-notify.sh          "$HOME/.local/bin/kindle-notify.sh"
install -Dm644 kindle-connected.service  "$HOME/.config/systemd/user/kindle-connected.service"
systemctl --user daemon-reload

sudo install -Dm644 99-kindle.rules /etc/udev/rules.d/99-kindle.rules
sudo udevadm control --reload-rules

echo "Installed. Test the notification now with:"
echo "  systemctl --user start kindle-connected.service"
echo "Then unplug and replug the Kindle."
