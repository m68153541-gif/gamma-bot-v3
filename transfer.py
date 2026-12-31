# -*- coding: utf-8 -*-
"""Переносит все таблицы public из старой базы (OLD_DATABASE_URL, Neon) в новую (DATABASE_URL, Supabase).

Как работает:
- читает список таблиц и колонок из старой базы;
- в новой базе очищает таблицы-приёмники (TRUNCATE) и заливает старые строки как есть (COPY),
  чтобы все ID, id диалогов/сообщений и привязки совпали 1:1;
- после заливки поправляет последовательности (serial/identity), чтобы новые записи
  не конфликтовали со старыми id;
- печатает сверку количества строк до/после.

Запуск: GitHub Actions workflow transfer.yml (секреты OLD_DATABASE_URL и DATABASE_URL).
"""
import io
import os
import sys

import psycopg

OLD_URL = (os.environ.get("OLD_DATABASE_URL") or "").strip()
NEW_URL = (os.environ.get("DATABASE_URL") or "").strip()
DRY = (os.environ.get("DRY_RUN") or "").strip() in ("1", "true", "yes")


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def tables(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables"
            " WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name"
        )
        return [r[0] for r in cur.fetchall()]


def columns(conn, table):
    """Обычные (не генерируемые) колонки таблицы в порядке объявления."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT column_name, is_generated, is_identity, column_default"
            " FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
            (table,),
        )
        out = []
        for name, is_gen, is_ident, default in cur.fetchall():
            if is_gen == "ALWAYS":
                continue
            out.append((name, bool(is_gen), bool(is_ident), default or ""))
        return out


def count(conn, table):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM public." + q(table))
        return int(cur.fetchone()[0])


def table_bytes(conn, table):
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_total_relation_size(%s::regclass)", ("public." + q(table),))
            return int(cur.fetchone()[0] or 0)
    except Exception:
        return 0


def copy_table(old, new, table, cols):
    collist = ", ".join(q(c[0]) for c in cols)
    total = 0
    # считаем через COPY FROM STDIN на новой базе, данные тянем через COPY TO STDOUT из старой
    with old.cursor().copy(f"COPY (SELECT {collist} FROM public.{q(table)}) TO STDOUT") as src:
        with new.cursor().copy(f"COPY public.{q(table)} ({collist}) FROM STDIN") as dst:
            while True:
                chunk = src.read(1 << 20)
                if not chunk:
                    break
                dst.write(chunk)
                total += len(chunk)
    return total


def fix_sequences(new, table, cols):
    for name, _gen, _ident, default in cols:
        if not (default.startswith("nextval(") or _ident):
            continue
        try:
            with new.cursor() as cur:
                cur.execute("SELECT pg_get_serial_sequence(%s, %s)", ("public." + q(table), name))
                row = cur.fetchone()
                seq = row[0] if row else None
                if not seq:
                    continue
                cur.execute(f"SELECT COALESCE(MAX({q(name)}), 0) FROM public.{q(table)}")
                mx = int(cur.fetchone()[0] or 0)
                if mx <= 0:
                    continue
                cur.execute("SELECT setval(%s::regclass, %s, true)", (seq, mx))
                got = cur.fetchone()[0]
                print(f"  seq {table}.{name} -> {got}", flush=True)
        except Exception as exc:
            print(f"  seq {table}.{name}: ошибка {type(exc).__name__}: {str(exc)[:160]}", flush=True)


def main() -> None:
    if not OLD_URL or not NEW_URL:
        raise SystemExit("нет OLD_DATABASE_URL или DATABASE_URL")
    if OLD_URL == NEW_URL:
        raise SystemExit("OLD_DATABASE_URL и DATABASE_URL совпадают — перенос не нужен")

    old = psycopg.connect(OLD_URL, autocommit=True, connect_timeout=20)
    new = psycopg.connect(NEW_URL, autocommit=True, connect_timeout=20)

    old_tables = tables(old)
    new_tables = set(tables(new))
    print("Таблиц в старой базе:", len(old_tables), flush=True)
    print("Старые таблицы:", ", ".join(old_tables), flush=True)

    plan = []
    for t in old_tables:
        if t not in new_tables:
            print(f"[пропуск] {t}: в новой базе нет такой таблицы", flush=True)
            continue
        oc = columns(old, t)
        nc = {c[0] for c in columns(new, t)}
        cols = [c for c in oc if c[0] in nc]
        if not cols:
            print(f"[пропуск] {t}: нет общих колонок", flush=True)
            continue
        if len(cols) != len(oc):
            missing = [c[0] for c in oc if c[0] not in nc]
            print(f"[внимание] {t}: в новой базе нет колонок {missing} — они будут пропущены", flush=True)
        plan.append((t, cols))

    print("\nПлан переноса (старая -> новая):", flush=True)
    total_old = 0
    for t, _ in plan:
        try:
            co = count(old, t)
            cn = count(new, t)
            sz = table_bytes(old, t)
        except Exception as exc:
            co, cn, sz = -1, -1, 0
            print(f"  {t}: ошибка чтения {type(exc).__name__}: {str(exc)[:160]}", flush=True)
        total_old += max(co, 0)
        print(f"  {t}: old={co} new={cn} old_size={sz / 1024:.0f}KB", flush=True)
    print("Итого строк в старой базе:", total_old, flush=True)

    if DRY:
        print("DRY_RUN=1 — только план, ничего не меняю.", flush=True)
        return

    # 1) чистим таблицы-приёмники в новой базе (одним TRUNCATE, чтобы не было проблем с FK)
    names = ", ".join("public." + q(t) for t, _ in plan)
    with new.cursor() as cur:
        cur.execute("TRUNCATE TABLE " + names + " RESTART IDENTITY CASCADE")
    print("Новая база очищена (TRUNCATE).", flush=True)

    # 2) копируем данные
    for t, cols in plan:
        try:
            nbytes = copy_table(old, new, t, cols)
            print(f"[ok] {t}: скопировано, {nbytes / 1024:.0f}KB", flush=True)
        except Exception as exc:
            print(f"[ОШИБКА] {t}: {type(exc).__name__}: {str(exc)[:300]}", flush=True)
            raise

    # 3) последовательности
    print("Последовательности:", flush=True)
    for t, cols in plan:
        fix_sequences(new, t, cols)

    # 4) сверка
    print("\nСверка (old / new):", flush=True)
    bad = 0
    for t, _ in plan:
        try:
            co = count(old, t)
            cn = count(new, t)
            mark = "ok" if co == cn else "РАСХОЖДЕНИЕ"
            if co != cn:
                bad += 1
            print(f"  {t}: {co} / {cn} {mark}", flush=True)
        except Exception as exc:
            print(f"  {t}: ошибка сверки {type(exc).__name__}: {str(exc)[:160]}", flush=True)
    print("ПЕРЕНОС ЗАВЕРШЁН" if not bad else f"ПЕРЕНОС ЗАВЕРШЁН С РАСХОЖДЕНИЯМИ: {bad}", flush=True)


if __name__ == "__main__":
    main()
