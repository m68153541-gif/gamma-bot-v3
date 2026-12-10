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

CREATE TABLE IF NOT EXISTS media_blobs(
    message_id BIGINT PRIMARY KEY,
    mime TEXT DEFAULT '',
    data TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE OR REPLACE FUNCTION panel_media(p_token text, p_id bigint)
RETURNS jsonb
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT jsonb_build_object('mime', b.mime, 'data', b.data)
    FROM media_blobs b
    JOIN messages m ON m.id = b.message_id
    JOIN panel_cache c ON c.token = p_token AND c.expires_at > now()
    JOIN connections k ON k.connection_id = m.connection_id
    WHERE b.message_id = p_id
      AND (k.info::json->>'user_id')::bigint = c.user_id
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION panel_media(text, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_media(text, bigint) TO anon, authenticated;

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
