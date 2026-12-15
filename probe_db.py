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
                return
        except Exception as exc:
            print("fail", host, str(exc).splitlines()[0][:100], flush=True)


if __name__ == "__main__":
    main()
