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

CREATE TABLE IF NOT EXISTS mirrors(
    user_id BIGINT PRIMARY KEY,
    token TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE OR REPLACE FUNCTION panel_set(p_token text, p_key text, p_value text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    INSERT INTO settings(user_id, key, value) VALUES (uid, p_key, p_value)
    ON CONFLICT(user_id, key) DO UPDATE SET value = EXCLUDED.value;
    RETURN jsonb_build_object('ok', true);
END;
$$;

CREATE OR REPLACE FUNCTION panel_mirror(p_token text, p_bot_token text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    IF p_bot_token IS NULL OR length(p_bot_token) < 20 OR position(':' in p_bot_token) = 0 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'format');
    END IF;
    INSERT INTO mirrors(user_id, token) VALUES (uid, p_bot_token)
    ON CONFLICT(user_id) DO UPDATE SET token = EXCLUDED.token, created_at = now();
    RETURN jsonb_build_object('ok', true);
END;
$$;

CREATE OR REPLACE FUNCTION panel_delete_media(p_token text, p_id bigint)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint; owner_ok boolean;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    SELECT true INTO owner_ok
      FROM messages m
      JOIN connections k ON k.connection_id = m.connection_id
     WHERE m.id = p_id AND (k.info::json->>'user_id')::bigint = uid
     LIMIT 1;
    IF owner_ok IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'notfound');
    END IF;
    DELETE FROM media_blobs WHERE message_id = p_id;
    DELETE FROM messages WHERE id = p_id;
    RETURN jsonb_build_object('ok', true);
END;
$$;

CREATE OR REPLACE FUNCTION panel_delete_chat(p_token text, p_chat bigint)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint; ok boolean;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    SELECT true INTO ok
      FROM messages m
      JOIN connections k ON k.connection_id = m.connection_id
     WHERE m.chat_id = p_chat AND (k.info::json->>'user_id')::bigint = uid
     LIMIT 1;
    IF ok IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'notfound');
    END IF;
    DELETE FROM media_blobs WHERE message_id IN (
        SELECT m.id FROM messages m
        JOIN connections k ON k.connection_id = m.connection_id
        WHERE m.chat_id = p_chat AND (k.info::json->>'user_id')::bigint = uid
    );
    DELETE FROM messages m USING connections k
     WHERE m.connection_id = k.connection_id AND m.chat_id = p_chat
       AND (k.info::json->>'user_id')::bigint = uid;
    DELETE FROM peers p USING connections k
     WHERE p.connection_id = k.connection_id AND p.chat_id = p_chat
       AND (k.info::json->>'user_id')::bigint = uid;
    DELETE FROM chats c USING connections k
     WHERE c.connection_id = k.connection_id AND c.chat_id = p_chat
       AND (k.info::json->>'user_id')::bigint = uid;
    RETURN jsonb_build_object('ok', true);
END;
$$;

REVOKE ALL ON FUNCTION panel_delete_chat(text, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_delete_chat(text, bigint) TO anon, authenticated;

REVOKE ALL ON FUNCTION panel_delete_media(text, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_delete_media(text, bigint) TO anon, authenticated;

REVOKE ALL ON FUNCTION panel_set(text, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_set(text, text, text) TO anon, authenticated;
REVOKE ALL ON FUNCTION panel_mirror(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_mirror(text, text) TO anon, authenticated;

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
