# Перенос бота на свой сервер (24/7)

Готовый комплект: `install.sh`, `mybot.service`, `update.sh`, `env.example`.

## Что делаете вы (без этого не обойтись)

Регистрация в Oracle Cloud и создание машины — это действия в вашем аккаунте:
нужны ваша почта, банковская карта для проверки и подтверждение личности.
Я не могу зарегистрировать аккаунт и нажать «Create Instance» за вас.

1. cloud.oracle.com → Start for free → Always Free.
2. Compute → Instances → Create instance.
3. Image: **Ubuntu 24.04** (или 22.04). Shape: **VM.Standard.A1.Flex**, 1 OCPU / 6 ГБ (ARM).
4. В Networking: **Assign a public IPv4 address** + **Reserved public IP** (чтобы адрес не менялся).
5. SSH-ключ: сгенерируйте или загрузите свой. Сохраните приватный ключ.
6. После создания возьмите **публичный IP**, пользователя `ubuntu` и файл ключа.

Дальше пришлите мне IP, пользователя и ключ (или запустите скрипт сами — команда ниже).

## Запуск на сервере

```bash
ssh -i ключ ubuntu@IP
git clone https://github.com/m68153541-gif/gamma-bot-v3.git /tmp/gb
sudo bash /tmp/gb/deploy/install.sh
```

Скрипт поставит python3/venv/git, склонирует репозиторий в `/opt/gamma-bot`,
создаст venv, поставит зависимости, сделает службу `mybot` с `Restart=always`
и включит автозапуск.

## Токены

Значения берутся из GitHub: репозиторий → Settings → Secrets and variables → Actions
(`TELEGRAM_BOT_TOKEN`, `GEMINI_API_KEY`, `DATABASE_URL`).
Впишите их в `/opt/gamma-bot/.env` (образец — `deploy/env.example`), затем:

```bash
sudo systemctl restart mybot
journalctl -u mybot -f
```

В логе должно быть: `[boot] старт процесса`, `[boot] база готова`, `Бот запущен: @gamma_valtbot`.

## Обновления кода

```bash
sudo bash /opt/gamma-bot/deploy/update.sh
```

## Важно после переезда

- Выключить запуск бота в GitHub Actions (`.github/workflows/bot.yml`), иначе два
  экземпляра будут драться за один `getUpdates`. Скажите — отключу расписание.
- Прокси (`TG_PROXY`) нужен только если сервер не может достучаться до
  `api.telegram.org` напрямую. На Oracle (Франкфурт/Амстердам и др.) доступ прямой,
  поэтому строка в `.env` остаётся закомментированной.
