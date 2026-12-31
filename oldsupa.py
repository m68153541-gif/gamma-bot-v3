# -*- coding: utf-8 -*-
"""Проверка: доступна ли напрямую (через pooler) старая база Supabase nuvzz… и что в ней лежит."""
import os

import psycopg

REF = os.environ.get("SUPABASE_REF", "nuvzzcdmxyqezchqbhjs")
PASSWORD = os.environ.get("OLD_DB_PASSWORD", "")
REGIONS = ("eu-west-1", "eu-central-1", "eu-west-2", "eu-west-3", "eu-north-1",
           "us-east-1", "us-east-2", "us-west-1", "ap-southeast-1", "ap-south-1", "sa-east-1")
HOSTS = [f"aws-1-{r}.pooler.supabase.com" for r in REGIONS] + [f"aws-0-{r}.pooler.supabase.com" for r in REGIONS]

if not PASSWORD:
    raise SystemExit("нет OLD_DB_PASSWORD")

last = None
for host in HOSTS:
    dsn = f"postgresql://postgres.{REF}:{PASSWORD}@{host}:5432/postgres?sslmode=require&connect_timeout=10"
    try:
        with psycopg.connect(dsn, connect_timeout=10) as conn:
            conn.autocommit = True
            print("SUCCESS", host, flush=True)
            with conn.cursor() as cur:
                cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY 1")
                tabs = [r[0] for r in cur.fetchall()]
                print("tables:", tabs, flush=True)
                for t in tabs:
                    try:
                        cur.execute(f'SELECT count(*) FROM public."{t}"')
                        print("  count", t, cur.fetchone()[0], flush=True)
                    except Exception as exc:  # noqa: BLE001
                        print("  count", t, "err", type(exc).__name__, str(exc)[:100], flush=True)
                for tbl, col in (("events", "ts"), ("messages", "ts")):
                    try:
                        cur.execute(f"SELECT min({col}), max({col}) FROM {tbl}")
                        print(tbl, "ts range:", cur.fetchone(), flush=True)
                    except Exception as exc:  # noqa: BLE001
                        print("range", tbl, "err", type(exc).__name__, str(exc)[:120], flush=True)
                try:
                    cur.execute("SELECT user_id, username, last_seen FROM users ORDER BY user_id")
                    print("users:", cur.fetchall(), flush=True)
                except Exception as exc:  # noqa: BLE001
                    print("users err", type(exc).__name__, str(exc)[:120], flush=True)
                try:
                    cur.execute("SELECT connection_id, info::json->>'user_id', info::json->>'username', info::json->>'enabled', updated_at FROM connections ORDER BY updated_at")
                    print("connections:", cur.fetchall(), flush=True)
                except Exception as exc:  # noqa: BLE001
                    print("conn err", type(exc).__name__, str(exc)[:120], flush=True)
        break
    except Exception as exc:  # noqa: BLE001
        last = exc
        print("skip", host, type(exc).__name__, str(exc)[:120], flush=True)
else:
    print("FAILED ALL:", last, flush=True)
