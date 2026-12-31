# -*- coding: utf-8 -*-
"""Создаёт в Supabase очередь diana_jobs и RPC для голосового агента DianaLovis.

Запуск: GitHub Actions workflow diana_db.yml (секрет SUPABASE_DB_PASSWORD).
"""
import os

import psycopg

PASSWORD = os.environ.get("DB_PASSWORD", "")
REF = os.environ.get("SUPABASE_REF", "pvjrzugiabeuvqfdrdfo")
APP_KEY = "gamma-app-2f9c7a41"
REGIONS = ("eu-central-1", "eu-west-1", "eu-west-2", "eu-west-3", "eu-north-1",
           "us-east-1", "us-east-2", "us-west-1", "ap-southeast-1", "ap-south-1", "sa-east-1")
HOSTS = [f"aws-0-{r}.pooler.supabase.com" for r in REGIONS] + \
        [f"aws-1-{r}.pooler.supabase.com" for r in REGIONS]

SQL_PARTS = [
    """
    create table if not exists public.diana_jobs (
      id bigserial primary key,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now(),
      token text not null default '',
      user_id bigint not null default 0,
      status text not null default 'new',
      question text not null,
      history jsonb not null default '[]'::jsonb,
      voice text not null default 'Kore',
      answer text,
      audio bytea,
      err text
    )
    """,
    "create index if not exists diana_jobs_status_idx on public.diana_jobs (status, id)",
    "alter table public.diana_jobs enable row level security",
    """
    create or replace function public.diana_put(
      p_token text,
      p_question text,
      p_history jsonb default '[]'::jsonb,
      p_voice text default 'Kore'
    ) returns bigint
    language plpgsql security definer set search_path to public
    as $f$
    declare
      v_uid bigint := 0;
      v_id bigint;
    begin
      if coalesce(length(btrim(p_question)), 0) < 1 then
        return null;
      end if;
      begin
        select user_id into v_uid from public.panel_cache
         where token = coalesce(p_token, '') order by updated_at desc limit 1;
      exception when others then
        v_uid := 0;
      end;
      insert into public.diana_jobs(token, user_id, status, question, history, voice)
      values (
        coalesce(p_token, ''),
        coalesce(v_uid, 0),
        'new',
        left(btrim(p_question), 600),
        coalesce(p_history, '[]'::jsonb),
        coalesce(nullif(btrim(coalesce(p_voice, '')), ''), 'Kore')
      )
      returning id into v_id;
      delete from public.diana_jobs where created_at < now() - interval '2 hours';
      return v_id;
    end
    $f$
    """,
    """
    create or replace function public.diana_take(p_key text) returns jsonb
    language plpgsql security definer set search_path to public
    as $f$
    declare
      j public.diana_jobs;
    begin
      if coalesce(p_key, '') <> 'gamma-app-2f9c7a41' then
        return null;
      end if;
      select * into j from public.diana_jobs
       where status = 'new' order by id limit 1 for update skip locked;
      if j.id is null then
        return null;
      end if;
      update public.diana_jobs set status = 'work', updated_at = now() where id = j.id;
      return jsonb_build_object(
        'id', j.id, 'question', j.question, 'history', j.history,
        'voice', j.voice, 'token', j.token, 'user_id', j.user_id
      );
    end
    $f$
    """,
    """
    create or replace function public.diana_done(
      p_key text,
      p_id bigint,
      p_status text,
      p_answer text default null,
      p_audio_b64 text default null,
      p_err text default null
    ) returns boolean
    language plpgsql security definer set search_path to public
    as $f$
    begin
      if coalesce(p_key, '') <> 'gamma-app-2f9c7a41' then
        return false;
      end if;
      if coalesce(p_status, '') not in ('text', 'done', 'err') then
        return false;
      end if;
      update public.diana_jobs
         set status = p_status,
             answer = coalesce(p_answer, answer),
             audio = case when p_audio_b64 is not null then decode(p_audio_b64, 'base64') else audio end,
             err = p_err,
             updated_at = now()
       where id = p_id;
      return found;
    end
    $f$
    """,
    """
    create or replace function public.diana_get(p_id bigint, p_token text) returns jsonb
    language plpgsql security definer set search_path to public
    as $f$
    declare
      j public.diana_jobs;
    begin
      select * into j from public.diana_jobs
       where id = p_id and token = coalesce(p_token, '') limit 1;
      if j.id is null then
        return jsonb_build_object('status', 'missing');
      end if;
      return jsonb_build_object(
        'status', j.status,
        'answer', j.answer,
        'err', j.err,
        'audio', case when j.audio is not null then encode(j.audio, 'base64') else null end
      );
    end
    $f$
    """,
    "revoke all on function public.diana_put(text, text, jsonb, text) from public",
    "revoke all on function public.diana_take(text) from public",
    "revoke all on function public.diana_done(text, bigint, text, text, text, text) from public",
    "revoke all on function public.diana_get(bigint, text) from public",
    "grant execute on function public.diana_put(text, text, jsonb, text) to anon, authenticated",
    "grant execute on function public.diana_take(text) to anon, authenticated",
    "grant execute on function public.diana_done(text, bigint, text, text, text, text) to anon, authenticated",
    "grant execute on function public.diana_get(bigint, text) to anon, authenticated",
    "notify pgrst, 'reload schema'",
]


def apply(conn) -> None:
    with conn.cursor() as cur:
        for part in SQL_PARTS:
            cur.execute(part)
        # самопроверка: положить тестовое задание и удалить его
        cur.execute("select public.diana_put(%s, %s, %s::jsonb, %s)", ("", "selftest", "[]", "Kore"))
        jid = cur.fetchone()[0]
        cur.execute("select status from public.diana_jobs where id = %s", (jid,))
        row = cur.fetchone()
        cur.execute("select public.diana_get(%s, %s) ->> 'status'", (jid, ""))
        st = cur.fetchone()[0]
        cur.execute("delete from public.diana_jobs where id = %s", (jid,))
        print("SELF-TEST job", jid, "status", row, "get", st, flush=True)


def main() -> None:
    if not PASSWORD:
        raise SystemExit("нет DB_PASSWORD")
    last = None
    for host in HOSTS:
        dsn = (f"postgresql://postgres.{REF}:{PASSWORD}@{host}:5432/postgres"
               "?sslmode=require&connect_timeout=10")
        try:
            with psycopg.connect(dsn, connect_timeout=10) as conn:
                conn.autocommit = True
                apply(conn)
                print("SUCCESS", host, flush=True)
            return
        except Exception as exc:  # noqa: BLE001
            last = exc
            print("skip", host, type(exc).__name__, str(exc)[:140], flush=True)
    raise SystemExit("не удалось применить: %s" % last)


if __name__ == "__main__":
    main()
