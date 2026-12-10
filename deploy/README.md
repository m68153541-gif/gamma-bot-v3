# Развёртывание на сервере (Ubuntu 24.04)

## Что нужно от владельца
1. Публичный IP сервера.
2. SSH-ключ (файл) или пароль пользователя `ubuntu`.
3. Адрес Cloudflare Worker вида `name.user.workers.dev`.

## Порядок
```bash
git clone https://github.com/m68153541-gif/gamma-bot-v3.git
cd gamma-bot-v3
cp .env.example .env   # вписать токен, DATABASE_URL, GEMINI_API_KEY, TG_PROXY
bash deploy/setup.sh name.user.workers.dev
```

`.env`:
```
TELEGRAM_BOT_TOKEN=...
DATABASE_URL=postgresql://...
GEMINI_API_KEY=...
TG_PROXY=http://127.0.0.1:8080
```

## Проверка
```bash
systemctl status gammabot
journalctl -u gammabot -n 50 --no-pager
curl -s -x http://127.0.0.1:8080 https://api.telegram.org
```
