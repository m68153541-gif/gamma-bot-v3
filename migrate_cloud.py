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

CREATE TABLE IF NOT EXISTS app_auth(
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL DEFAULT '',
    code TEXT NOT NULL DEFAULT '',
    device TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'new',
    token TEXT NOT NULL DEFAULT '',
    user_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT now() + interval '15 minutes'
);

CREATE OR REPLACE FUNCTION app_auth_request(p_key text, p_username text, p_device text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_u text;
    v_code text;
    v_id bigint;
BEGIN
    IF p_key IS NULL OR p_key <> 'gamma-app-2f9c7a41' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'key');
    END IF;
    v_u := lower(btrim(coalesce(p_username, '')));
    v_u := ltrim(v_u, '@');
    IF v_u = '' OR length(v_u) > 40 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'username');
    END IF;
    v_code := lpad((floor(random() * 9000) + 1000)::int::text, 4, '0');
    INSERT INTO app_auth(username, code, device, status, created_at, updated_at, expires_at)
    VALUES (v_u, v_code, left(coalesce(p_device, ''), 120), 'new', now(), now(), now() + interval '15 minutes')
    RETURNING id INTO v_id;
    RETURN jsonb_build_object('ok', true, 'id', v_id, 'status', 'new');
END;
$$;
GRANT EXECUTE ON FUNCTION app_auth_request(text, text, text) TO anon, authenticated;

CREATE OR REPLACE FUNCTION app_auth_status(p_id bigint)
RETURNS jsonb
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT coalesce((
        SELECT jsonb_build_object(
            'ok', true, 'status', status,
            'token', CASE WHEN status = 'ok' THEN token ELSE '' END,
            'user_id', coalesce(user_id, 0))
        FROM app_auth WHERE id = p_id LIMIT 1
    ), jsonb_build_object('ok', false, 'error', 'notfound'));
$$;
GRANT EXECUTE ON FUNCTION app_auth_status(bigint) TO anon, authenticated;

CREATE OR REPLACE FUNCTION app_auth_verify(p_id bigint, p_code text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    r record;
BEGIN
    SELECT * INTO r FROM app_auth WHERE id = p_id LIMIT 1;
    IF NOT FOUND THEN
        RETURN jsonb_build_object('ok', false, 'error', 'notfound');
    END IF;
    IF r.expires_at < now() THEN
        RETURN jsonb_build_object('ok', false, 'error', 'expired');
    END IF;
    IF r.status = 'nouser' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'nouser');
    END IF;
    IF btrim(coalesce(p_code, '')) <> r.code THEN
        RETURN jsonb_build_object('ok', false, 'error', 'code');
    END IF;
    UPDATE app_auth SET status = 'verified', updated_at = now() WHERE id = p_id;
    RETURN jsonb_build_object('ok', true, 'status', 'verified');
END;
$$;
GRANT EXECUTE ON FUNCTION app_auth_verify(bigint, text) TO anon, authenticated;

CREATE OR REPLACE FUNCTION app_auth_pending(p_key text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    res jsonb;
BEGIN
    IF p_key IS NULL OR p_key <> 'gamma-app-2f9c7a41' THEN
        RETURN '[]'::jsonb;
    END IF;
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', id, 'u', username, 'code', code, 'dev', device, 'st', status, 'uid', coalesce(user_id, 0)
    ) ORDER BY id), '[]'::jsonb)
    INTO res
    FROM app_auth WHERE status IN ('new', 'verified') AND expires_at > now();
    RETURN res;
END;
$$;
GRANT EXECUTE ON FUNCTION app_auth_pending(text) TO anon, authenticated;

CREATE OR REPLACE FUNCTION app_auth_set(p_key text, p_id bigint, p_status text, p_token text DEFAULT '', p_user_id bigint DEFAULT NULL)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF p_key IS NULL OR p_key <> 'gamma-app-2f9c7a41' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'key');
    END IF;
    UPDATE app_auth SET
        status = p_status,
        token = coalesce(p_token, ''),
        user_id = CASE WHEN p_user_id IS NOT NULL AND p_user_id > 0 THEN p_user_id ELSE user_id END,
        updated_at = now()
    WHERE id = p_id;
    RETURN jsonb_build_object('ok', true);
END;
$$;
GRANT EXECUTE ON FUNCTION app_auth_set(text, bigint, text, text, bigint) TO anon, authenticated;
"""


def apply(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(SQL)
    conn.commit()
