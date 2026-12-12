#!/usr/bin/env bash
# Обновление кода на сервере и перезапуск бота.
set -euo pipefail
APP_DIR="${APP_DIR:-/opt/gamma-bot}"
git -C "$APP_DIR" pull --ff-only
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" >/dev/null
sudo systemctl restart mybot
sleep 3
sudo systemctl --no-pager status mybot | head -n 12
