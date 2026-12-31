# -*- coding: utf-8 -*-
"""Дозапись подключений, которых нет в базе (появились, пока база лежала).

Берёт список cid из FIX_CIDS (через запятую), для каждого спрашивает Telegram
(get_business_connection) через refresh_one — это сохраняет подключение в базу,
шлёт владельцу уведомление «Аккаунт подключён» (если его ещё не было) и
обновляет статус в уже отправленном меню. В конце пересобирает снимки панели
для всех владельцев, чтобы в Панельке правильно показывалось «подключено».

Запуск: GitHub Actions workflow fixconn.yml.
"""
import asyncio
import os

import store
import bot as botmod
from aiogram import Bot

CIDS = [c.strip() for c in (os.environ.get("FIX_CIDS") or "").split(",") if c.strip()]


async def main() -> None:
    store.init()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise SystemExit("нет TELEGRAM_BOT_TOKEN")
    b = Bot(token=token)
    print("Подключений до:", len(store.connections()), flush=True)
    for cid in CIDS:
        try:
            info = await botmod.refresh_one(b, cid)
            if info:
                print(f"refresh {cid[:14]} -> user={info.get('user_id')} @{info.get('username')} enabled={info.get('enabled')} can_reply={info.get('can_reply')}", flush=True)
            else:
                print(f"refresh {cid[:14]} -> None (Telegram не подтвердил)", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"refresh {cid[:14]} ошибка: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
    rows = store.connections()
    print("Подключений после:", len(rows), flush=True)
    owners = set()
    for cid, info in rows.items():
        print(f"  conn {cid[:14]} user={info.get('user_id')} @{info.get('username')} enabled={info.get('enabled')}", flush=True)
        try:
            if info.get("user_id"):
                owners.add(int(info["user_id"]))
        except Exception:
            pass
    for uid in sorted(owners):
        try:
            store.refresh_panel(uid)
            print(f"  панель пересобрана для {uid}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"  панель {uid}: {type(exc).__name__}: {str(exc)[:160]}", flush=True)
    if (os.environ.get("NOTIFY_CONN") or "").strip() in ("1", "true", "yes"):
        notified = set()
        for cid, info in rows.items():
            if not info.get("enabled"):
                continue
            try:
                uid = int(info.get("user_id") or 0)
            except Exception:
                uid = 0
            if not uid or uid in notified:
                continue
            notified.add(uid)
            try:
                await b.send_message(uid, "🟢 «Аккаунт подключён»\n«Теперь читаю бизнес-чаты и вижу переписку».")
                print(f"  уведомление о подключении отправлено {uid}", flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"  уведомление {uid} не ушло: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
    try:
        await b.session.close()
    except Exception:
        pass
    print("ГОТОВО", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
