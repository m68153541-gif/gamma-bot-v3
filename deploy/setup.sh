#!/usr/bin/env bash
set -euo pipefail

WORKER_HOST="${1:-}"
if [ -z "$WORKER_HOST" ]; then
  echo "usage: setup.sh <worker-host>.workers.dev"
  exit 1
fi

sudo apt update
sudo apt install -y python3 python3-pip python3-venv git

# прокси
pip3 install --user tgwsapiproxy

sudo cp deploy/tgwsapiproxy.service /etc/systemd/system/tgwsapiproxy@.service
sudo cp deploy/gammabot.service /etc/systemd/system/gammabot.service

# бот
cd /home/ubuntu/gamma-bot-v3
python3 -m venv venv
. venv/bin/activate
pip install -r requirements.txt

sudo systemctl daemon-reload
sudo systemctl enable "tgwsapiproxy@${WORKER_HOST}" gammabot
sudo systemctl start "tgwsapiproxy@${WORKER_HOST}" gammabot
sleep 2
sudo systemctl --no-pager status gammabot | head -n 15
