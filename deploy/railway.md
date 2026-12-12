# Запуск бота на Railway

В репозитории уже лежат: `Dockerfile`, `.dockerignore`, `railway.json`, `Procfile`,
`runtime.txt` — Railway подхватит их сам. Бот работает как worker: порт не слушает,
это нормально.

## Через сайт

1. railway.app → **New Project** → **Deploy from GitHub repo** → выбрать
   `m68153541-gif/gamma-bot-v3` (для приватного репозитория дать доступ Railway GitHub App).
2. Открыть сервис → **Variables** → добавить:

   | Переменная | Значение |
   |---|---|
   | `TELEGRAM_BOT_TOKEN` | токен из @BotFather |
   | `GEMINI_API_KEY` | ключ Gemini |
   | `DATABASE_URL` | строка Postgres |
   | `MINIAPP_URL` | `https://m68153541-gif.github.io/gamma-bot-v3/miniapp/v23/` |
   | `MODELS` | `gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-2.5-flash-lite` |

3. **Deploy**. В логах должно быть: `[boot] старт процесса`, `[boot] база готова`,
   `Бот запущен: @gamma_valtbot`.

## Через CLI

```bash
npm i -g @railway/cli
railway login
railway init
railway variables --set TELEGRAM_BOT_TOKEN=... --set GEMINI_API_KEY=... --set DATABASE_URL=...
railway up
railway logs
```

## Важно

- План: на бесплатном триале сервис засыпает, для 24/7 нужен Hobby (~$5/мес).
- Один экземпляр. Не включайте одновременно GitHub Actions и Railway: два процесса
  на одном токене конфликтуют за `getUpdates`. Запуск бота в GitHub Actions уже
  отключён (`bot.yml` и `watchdog.yml` disabled).
- Прокси не нужен: Railway в EU/US, `api.telegram.org` доступен напрямую.
- Обновление: `git push` в `main` → Railway пересобирает и перезапускает сам.
