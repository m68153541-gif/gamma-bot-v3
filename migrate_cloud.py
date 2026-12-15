"""SQL-миграция для Supabase: запись кэша панели и общие блоки облака."""

SQL = """
CREATE TABLE IF NOT EXISTS cloud_posts(
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION panel_cache_put(p_token text, p_user_id bigint, p_payload jsonb, p_days int DEFAULT 30)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF p_token IS NULL OR length(p_token) < 8 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    INSERT INTO panel_cache(token, user_id, payload, updated_at, expires_at)
    VALUES (p_token, p_user_id, p_payload, now(),
            now() + make_interval(days => greatest(1, least(coalesce(p_days, 30), 365))))
    ON CONFLICT(token) DO UPDATE SET
        user_id = EXCLUDED.user_id,
        payload = EXCLUDED.payload,
        updated_at = now(),
        expires_at = EXCLUDED.expires_at;
    RETURN jsonb_build_object('ok', true);
END;
$$;
GRANT EXECUTE ON FUNCTION panel_cache_put(text, bigint, jsonb, int) TO anon, authenticated;

CREATE OR REPLACE FUNCTION panel_cloud_list()
RETURNS jsonb
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', q.id, 'n', q.name, 't', q.body, 'ts', q.ts
    ) ORDER BY q.id), '[]'::jsonb)
    FROM (
        SELECT id, name, body,
               to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS ts
        FROM cloud_posts ORDER BY id DESC LIMIT 200
    ) q;
$$;
GRANT EXECUTE ON FUNCTION panel_cloud_list() TO anon, authenticated;

CREATE OR REPLACE FUNCTION panel_cloud_add(p_token text, p_name text, p_text text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    uid bigint;
    v_name text;
    v_text text;
    new_id bigint;
    v_ts text;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    IF uid <> 8513244807 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'admin');
    END IF;
    v_text := btrim(coalesce(p_text, ''));
    v_name := btrim(coalesce(p_name, ''));
    IF v_text = '' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'empty');
    END IF;
    v_name := left(v_name, 80);
    IF v_name = '' THEN v_name := 'Без имени'; END IF;
    v_text := left(v_text, 4000);
    INSERT INTO cloud_posts(name, body) VALUES (v_name, v_text)
    RETURNING id, to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') INTO new_id, v_ts;
    RETURN jsonb_build_object('ok', true,
        'post', jsonb_build_object('id', new_id, 'n', v_name, 't', v_text, 'ts', v_ts));
END;
$$;
GRANT EXECUTE ON FUNCTION panel_cloud_add(text, text, text) TO anon, authenticated;

CREATE OR REPLACE FUNCTION panel_cloud_del(p_token text, p_id bigint)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    uid bigint;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    IF uid <> 8513244807 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'admin');
    END IF;
    DELETE FROM cloud_posts WHERE id = p_id;
    RETURN jsonb_build_object('ok', true);
END;
$$;
GRANT EXECUTE ON FUNCTION panel_cloud_del(text, bigint) TO anon, authenticated;
"""


def apply(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(SQL)
    conn.commit()
