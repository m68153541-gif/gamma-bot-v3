# Запуск на обычном хостинге (не Railway)

В репозитории есть три пути — подходит любой тип хостинга.

## 1. VPS / сервер с root и SSH (Ubuntu)

```bash
ssh ubuntu@IP
git clone https://github.com/m68153541-gif/gamma-bot-v3.git /tmp/gb
sudo bash /tmp/gb/deploy/install.sh
```

Дальше вписать токены в `/opt/gamma-bot/.env` и `sudo systemctl restart mybot`.
Служба сама поднимается после перезагрузки и перезапускается при падении.

## 2. Хостинг с Docker

```bash
docker build -t gamma-bot .
docker run -d --name gamma-bot --restart always --env-file .env gamma-bot
```

## 3. Хостинг без Docker и без root (панель, SSH-аккаунт, cron)

```bash
cd ~/gamma-bot
bash run.sh          # создаст .venv, поставит зависимости, запустит бота
```

Держать процесс живым:

- через панель: команда запуска `bash run.sh` в разделе «Постоянные процессы / Supervisor»;
- через cron (перезапуск каждые 5 минут, если упал):

```cron
*/5 * * * * cd $HOME/gamma-bot && (pgrep -f "bot.py" >/dev/null || nohup bash run.sh >> bot.log 2>&1 &)
```

## Общее для всех вариантов

Переменные окружения (или файл `.env`):

- `TELEGRAM_BOT_TOKEN` — токен из @BotFather
- `GEMINI_API_KEY` — ключ Gemini
- `DATABASE_URL` — строка Postgres
- `MINIAPP_URL` — `https://m68153541-gif.github.io/gamma-bot-v3/miniapp/v23/`
- `MODELS` — список моделей (есть значение по умолчанию)

Проверка, что бот поднялся: в логе строки `[boot] старт процесса` →
`[boot] база готова` → `Бот запущен: @gamma_valtbot`.

Важно: запускать только один экземпляр. В GitHub Actions бот уже отключён
(`bot.yml` и `watchdog.yml` — disabled).

Если панель хостинга разрешает только PHP и не даёт запускать фоновые процессы,
polling-бота там не поднять — нужен VPS или контейнер.
