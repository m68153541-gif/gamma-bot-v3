"""Ищет рабочий pooler-хост Supabase для секрета DB_PASSWORD."""
import os
import psycopg

PASSWORD = os.environ.get("DB_PASSWORD", "")
REF = os.environ.get("SUPABASE_REF", "nuvzzcdmxyqezchqbhjs")
REGIONS = ("eu-central-1", "eu-west-1", "eu-west-2", "eu-west-3", "eu-north-1",
           "us-east-1", "us-east-2", "us-west-1", "ap-southeast-1", "ap-south-1", "sa-east-1")
HOSTS = [f"aws-0-{r}.pooler.supabase.com" for r in REGIONS] +         [f"aws-1-{r}.pooler.supabase.com" for r in REGIONS]


def main() -> None:
    if not PASSWORD:
        print("нет DB_PASSWORD")
        return
    for host in HOSTS:
        dsn = (f"postgresql://postgres.{REF}:{PASSWORD}@{host}:5432/postgres"
               "?sslmode=require&connect_timeout=10")
        try:
            with psycopg.connect(dsn, connect_timeout=10) as conn:
                with conn.cursor() as cur:
                    cur.execute("select current_database(), current_user")
                    print("SUCCESS", host, cur.fetchone(), flush=True)
                try:
                    import migrate_cloud
                    migrate_cloud.apply(conn)
                    print("MIGRATION cloud_posts: ok", flush=True)
                except Exception as exc:
                    print("MIGRATION failed:", type(exc).__name__, str(exc)[:200], flush=True)
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT id, username, status, device, code, left(token,6), coalesce(user_id,0), created_at, updated_at FROM app_auth ORDER BY id DESC LIMIT 10")
                        for row in cur.fetchall():
                            print("  auth:", row, flush=True)
                except Exception as exc:
                    print("app_auth dump failed:", type(exc).__name__, str(exc)[:150], flush=True)
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT count(*), max(updated_at) FROM panel_cache")
                        print("panel_cache count/updated:", cur.fetchone(), flush=True)
                        cur.execute("SELECT user_id, payload->>'adm', payload->'ap', payload->>'main', jsonb_array_length(coalesce(payload->'admlist','[]'::jsonb)), left(coalesce(payload->>'u',''),30), updated_at FROM panel_cache ORDER BY updated_at DESC LIMIT 8")
                        for row in cur.fetchall():
                            print("  pc:", row, flush=True)
                        cur.execute("SELECT count(*) FROM connections")
                        print("connections count:", cur.fetchone(), flush=True)
                        cur.execute("SELECT user_id, key FROM settings WHERE key IN ('panel_token') ORDER BY user_id")
                        print("tokens users:", [r[0] for r in cur.fetchall()], flush=True)
                except Exception as exc:
                    print("pc diag failed:", type(exc).__name__, str(exc)[:150], flush=True)
                try:
                    import json as _json
                    import urllib.request as _ur
                    _body = _json.dumps({"p_token": "diag_probe_gh_1234567890", "p_user_id": 0,
                                         "p_payload": {"tag": "probe_gh"}, "p_days": 1}).encode()
                    _req = _ur.Request(
                        "https://nuvzzcdmxyqezchqbhjs.supabase.co/rest/v1/rpc/panel_cache_put",
                        data=_body, method="POST",
                        headers={"apikey": "sb_publishable_3Z3WWeqB8NXdqkXYuG7tiw_R16MK9z9",
                                 "Authorization": "Bearer sb_publishable_3Z3WWeqB8NXdqkXYuG7tiw_R16MK9z9",
                                 "Content-Type": "application/json"})
                    with _ur.urlopen(_req, timeout=15) as _r:
                        print("REST probe:", _r.status, _r.read().decode()[:120], flush=True)
                except Exception as exc:
                    print("REST probe failed:", type(exc).__name__, str(exc)[:200], flush=True)
                try:
                    import urllib.request as _ur2
                    with _ur2.urlopen("https://api.telegram.org/bot000:invalid/getMe", timeout=10) as _r2:
                        print("TG direct:", _r2.status, flush=True)
                except Exception as exc:
                    code = getattr(exc, "code", "")
                    print("TG direct:", type(exc).__name__, code, str(exc)[:120], flush=True)
                return
        except Exception as exc:
            print("fail", host, str(exc).splitlines()[0][:100], flush=True)


if __name__ == "__main__":
    main()
