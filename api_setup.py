import store

SQL = '''
CREATE TABLE IF NOT EXISTS panel_cache(
    token TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    payload JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE OR REPLACE FUNCTION panel_get(p_token text)
RETURNS jsonb
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT payload FROM panel_cache
    WHERE token = p_token AND expires_at > now()
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION panel_get(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_get(text) TO anon, authenticated;
'''


def main() -> None:
    store.init()
    with store.connect() as conn:
        with conn.cursor() as cur:
            cur.execute(SQL)
    print("api ready", flush=True)


if __name__ == "__main__":
    main()
