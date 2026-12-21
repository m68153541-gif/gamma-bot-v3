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

-- Заявки из мини-аппа к боту (назначение админов и правка их прав)
CREATE TABLE IF NOT EXISTS bot_requests(
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT,
    kind TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    taken_at TIMESTAMPTZ
);

CREATE OR REPLACE FUNCTION panel_bot_request(p_token text, p_kind text, p_payload jsonb DEFAULT '{}'::jsonb)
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
    IF p_kind NOT IN ('adminadd', 'adminedit', 'adminremove', 'setlang', 'techbreak', 'techbreak_stop') THEN
        RETURN jsonb_build_object('ok', false, 'error', 'kind');
    END IF;
    IF p_kind <> 'setlang' AND uid <> 8513244807 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'admin');
    END IF;
    IF p_kind IN ('adminedit', 'adminremove')
       AND coalesce(p_payload->>'uid', '') <> '' AND coalesce((p_payload->>'uid'), '') !~ '^[0-9]+$' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'uid');
    END IF;
    IF p_kind = 'setlang' THEN
        IF NOT (coalesce(p_payload->>'lang', '') IN ('diana', 'lerwaxik') OR coalesce((p_payload->>'install'), '') = 'true') THEN
            RETURN jsonb_build_object('ok', false, 'error', 'lang');
        END IF;
    END IF;
    INSERT INTO bot_requests(user_id, kind, payload)
    VALUES (uid, p_kind, coalesce(p_payload, '{}'::jsonb));
    RETURN jsonb_build_object('ok', true);
END;
$$;
REVOKE ALL ON FUNCTION panel_bot_request(text, text, jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_bot_request(text, text, jsonb) TO anon, authenticated;

CREATE OR REPLACE FUNCTION bot_requests_take(p_key text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE out jsonb;
BEGIN
    IF coalesce(p_key, '') <> 'gamma-app-2f9c7a41' THEN
        RETURN '[]'::jsonb;
    END IF;
    WITH taken AS (
        UPDATE bot_requests SET status = 'done', taken_at = now()
         WHERE id IN (SELECT id FROM bot_requests WHERE status = 'new' ORDER BY id LIMIT 20)
        RETURNING id, user_id, kind, payload
    )
    SELECT coalesce(jsonb_agg(jsonb_build_object('id', id, 'uid', user_id, 'kind', kind, 'payload', payload) ORDER BY id), '[]'::jsonb)
      INTO out FROM taken;
    RETURN out;
END;
$$;
REVOKE ALL ON FUNCTION bot_requests_take(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION bot_requests_take(text) TO anon, authenticated;

-- Меню проверки: постоянные админы или назначенный админ с правом «check»
CREATE OR REPLACE FUNCTION panel_admin_lookup(p_token text, p_query text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint; q text; t record; pl jsonb;
BEGIN
    SELECT user_id, payload INTO uid, pl FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL OR NOT (uid = ANY(panel_admin_ids()) OR coalesce(pl->'ap', '[]'::jsonb) ? 'check') THEN
        RETURN jsonb_build_object('ok', false, 'error', 'admin');
    END IF;
    q := lower(btrim(coalesce(p_query, ''), '@ '));
    IF q = '' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'empty');
    END IF;
    SELECT user_id, username, first_name INTO t FROM users
     WHERE lower(coalesce(username, '')) = q OR user_id::text = q LIMIT 1;
    IF t.user_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'nouser');
    END IF;
    IF t.user_id = 8513244807 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'locked');
    END IF;
    RETURN jsonb_build_object('ok', true, 'id', t.user_id,
        'u', coalesce(t.username, ''), 'n', coalesce(t.first_name, ''));
END;
$$;
REVOKE ALL ON FUNCTION panel_admin_lookup(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_admin_lookup(text, text) TO anon, authenticated;

CREATE OR REPLACE FUNCTION panel_admin_payload(p_token text, p_uid bigint)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    viewer bigint;
    pl jsonb;
    cids text[];
    u record;
    dlg record;
    dialogs jsonb := '[]'::jsonb;
    msgs jsonb;
    cnt record;
    tot record;
    mods json;
BEGIN
    SELECT user_id, payload INTO viewer, pl FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF viewer IS NULL OR NOT (viewer = ANY(panel_admin_ids()) OR coalesce(pl->'ap', '[]'::jsonb) ? 'check') THEN
        RETURN jsonb_build_object('ok', false, 'error', 'admin');
    END IF;

    IF p_uid = 8513244807 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'locked');
    END IF;
    SELECT * INTO u FROM users WHERE user_id = p_uid;
    IF u.user_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'nouser');
    END IF;

    IF p_uid = 8513244807 THEN
        SELECT array_agg(connection_id) INTO cids FROM connections;
    ELSE
        SELECT array_agg(connection_id) INTO cids FROM connections
         WHERE (info::json->>'user_id')::bigint = p_uid;
    END IF;
    cids := coalesce(cids, ARRAY[]::text[]);

    SELECT count(*) AS ms,
           coalesce(sum(CASE WHEN deleted = 1 THEN 1 ELSE 0 END), 0) AS dl,
           coalesce(sum(CASE WHEN edited = 1 THEN 1 ELSE 0 END), 0) AS ed,
           coalesce(sum(CASE WHEN coalesce(media, '') <> '' THEN 1 ELSE 0 END), 0) AS md
      INTO tot FROM messages WHERE connection_id = ANY(cids);

    FOR dlg IN
        SELECT p.chat_id,
               max(p.username) AS username,
               max(coalesce(nullif(p.name, ''), nullif(p.username, ''))) AS name,
               max(p.last_seen) AS seen
          FROM peers p
         WHERE p.connection_id = ANY(cids)
         GROUP BY p.chat_id
         ORDER BY max(p.last_seen) DESC
         LIMIT 40
    LOOP
        SELECT jsonb_agg(jsonb_build_object(
                   'r', CASE WHEN m.role = 'me' THEN 'me' ELSE 'in' END,
                   't', left(coalesce(m.text, ''), 300),
                   's', substr(coalesce(m.ts, ''), 12, 5),
                   'x', CASE WHEN m.deleted = 1 THEN 1 ELSE 0 END,
                   'e', CASE WHEN m.edited = 1 THEN 1 ELSE 0 END,
                   'md', coalesce(m.media, ''),
                   'b', CASE WHEN m.burn = 1 THEN 1 ELSE 0 END,
                   'f', coalesce(m.file_id, ''),
                   'id', m.id,
                   'a', left(coalesce(m.author_username, ''), 32)
               ) ORDER BY m.id)
          INTO msgs
          FROM (SELECT * FROM messages
                 WHERE chat_id = dlg.chat_id AND connection_id = ANY(cids)
                 ORDER BY id DESC LIMIT 40) m;

        SELECT count(*) AS c,
               coalesce(sum(CASE WHEN deleted = 1 THEN 1 ELSE 0 END), 0) AS dl
          INTO cnt
          FROM messages WHERE chat_id = dlg.chat_id AND connection_id = ANY(cids);

        dialogs := dialogs || jsonb_build_array(jsonb_build_object(
            'i', dlg.chat_id,
            'u', coalesce(dlg.username, ''),
            'n', left(coalesce(dlg.name, dlg.username, 'Без имени'), 24),
            't', substr(coalesce(dlg.seen, ''), 12, 5),
            'c', cnt.c, 'dl', cnt.dl, 'ed', 0, 'md', 0,
            'm', coalesce(msgs, '[]'::jsonb)));
    END LOOP;

    SELECT coalesce(array_to_json(array_agg(z.m)), '[]'::json)
      INTO mods
      FROM (SELECT unnest(string_to_array(
                coalesce((SELECT value FROM settings WHERE user_id = p_uid AND key = 'modules'), ''),
                ',')) AS m) z
     WHERE z.m <> '';

    RETURN jsonb_build_object(
        'ok', true,
        'c', CASE WHEN EXISTS (SELECT 1 FROM connections k
                  WHERE k.connection_id = ANY(cids)
                    AND (k.info::json->>'is_enabled') = 'true') THEN 1 ELSE 0 END,
        'id', p_uid,
        'u', coalesce(u.username, ''),
        'n', coalesce(u.first_name, ''),
        'b', 'gamma_valtbot',
        'adm', 0,
        'own', '{}'::jsonb,
        's', jsonb_build_object(
            'ch', (SELECT count(*) FROM peers WHERE connection_id = ANY(cids)),
            'ms', tot.ms, 'dl', tot.dl, 'ed', tot.ed, 'md', tot.md),
        'st', jsonb_build_object(
            'ai', coalesce((SELECT value FROM settings WHERE user_id = p_uid AND key = 'autoai'), '0'),
            'afk', coalesce((SELECT value FROM settings WHERE user_id = p_uid AND key = 'afk'), '0'),
            'fmt', coalesce((SELECT value FROM settings WHERE user_id = p_uid AND key = 'format'), 'text'),
            'pr', left(coalesce((SELECT value FROM settings WHERE user_id = p_uid AND key = 'prompt'), ''), 60),
            'mods', mods),
        'd', dialogs,
        'view', jsonb_build_object('id', p_uid, 'u', coalesce(u.username, ''),
                                   'n', coalesce(u.first_name, ''))
    );
END;
$$;
REVOKE ALL ON FUNCTION panel_admin_payload(text, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_admin_payload(text, bigint) TO anon, authenticated;
"""


def apply(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(SQL)
    conn.commit()
