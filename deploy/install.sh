#!/usr/bin/env bash
# Установка и запуск бота на Ubuntu-сервере (Oracle Cloud, Ampere/ARM или любой другой).
# Запуск:  bash deploy/install.sh
set -euo pipefail

REPO="${REPO:-https://github.com/m68153541-gif/gamma-bot-v3.git}"
APP_DIR="${APP_DIR:-/opt/gamma-bot}"
SERVICE_USER="${SERVICE_USER:-$(whoami)}"

echo "[1/6] пакеты"
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip git

echo "[2/6] каталог $APP_DIR"
sudo mkdir -p "$APP_DIR"
sudo chown "$SERVICE_USER":"$SERVICE_USER" "$APP_DIR"

echo "[3/6] код"
if [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" pull --ff-only
else
  git clone "$REPO" "$APP_DIR"
fi

echo "[4/6] окружение"
if [ ! -d "$APP_DIR/venv" ]; then
  python3 -m venv "$APP_DIR/venv"
fi
"$APP_DIR/venv/bin/pip" install --upgrade pip >/dev/null
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

if [ ! -f "$APP_DIR/.env" ]; then
  cp "$APP_DIR/deploy/env.example" "$APP_DIR/.env"
  chmod 600 "$APP_DIR/.env"
  echo "    создан $APP_DIR/.env — впишите токены и перезапустите службу"
fi

echo "[5/6] systemd"
sed "s#__APP_DIR__#$APP_DIR#g; s#__USER__#$SERVICE_USER#g" \
  "$APP_DIR/deploy/mybot.service" | sudo tee /etc/systemd/system/mybot.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable mybot

echo "[6/6] запуск"
if grep -q "TELEGRAM_BOT_TOKEN=$" "$APP_DIR/.env"; then
  echo "    .env пока пустой: заполните TELEGRAM_BOT_TOKEN, GEMINI_API_KEY, DATABASE_URL"
  echo "    затем: sudo systemctl restart mybot"
else
  sudo systemctl restart mybot
  sleep 4
  sudo systemctl --no-pager status mybot | head -n 15
fi
