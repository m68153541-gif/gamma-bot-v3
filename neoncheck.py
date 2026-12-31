# -*- coding: utf-8 -*-
"""Диагностика старой базы Neon: что и на какую дату в ней осталось."""
import os

import psycopg

URL = os.environ["OLD_DATABASE_URL"]

with psycopg.connect(URL, autocommit=True, connect_timeout=20) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY 1")
        print("tables:", [r[0] for r in cur.fetchall()], flush=True)

        cur.execute("SELECT user_id, username, first_name, last_seen FROM users ORDER BY user_id")
        print("=== users ===", flush=True)
        for r in cur.fetchall():
            print("  ", r, flush=True)

        cur.execute("SELECT connection_id, info::json->>'user_id', info::json->>'username', info::json->>'enabled', updated_at FROM connections ORDER BY updated_at")
        print("=== connections ===", flush=True)
        for r in cur.fetchall():
            print("  ", r, flush=True)

        for tbl, col in (("events", "ts"), ("messages", "ts")):
            try:
                cur.execute(f"SELECT min({col}), max({col}), count(*) FROM {tbl}")
                print(tbl, cur.fetchone(), flush=True)
            except Exception as exc:  # noqa: BLE001
                print("err", tbl, type(exc).__name__, str(exc)[:160], flush=True)

        try:
            cur.execute("SELECT id, kind, cid, ts FROM events ORDER BY id DESC LIMIT 15")
            print("=== последние events ===", flush=True)
            for r in cur.fetchall():
                print("  ", r, flush=True)
        except Exception as exc:  # noqa: BLE001
            print("events list err", type(exc).__name__, str(exc)[:160], flush=True)
