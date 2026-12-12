#!/usr/bin/env bash
# Запуск бота без root и без systemd (любой хостинг с python3).
# Первый запуск создаёт .venv и ставит зависимости.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Нет python3. Установите: apt install -y python3 python3-venv python3-pip"
  exit 1
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate
pip install --upgrade pip >/dev/null
pip install -r requirements.txt

if [ ! -f .env ]; then
  echo "Нет файла .env — скопируйте deploy/env.example в .env и впишите токены"
  exit 1
fi

exec python bot.py
