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
    LEFT JOIN dialogs d ON d.id = m.dialog_id
    JOIN panel_cache c ON c.token = p_token AND c.expires_at > now()
    WHERE b.message_id = p_id
      AND (d.owner_user_id = c.user_id
           OR EXISTS (SELECT 1 FROM connections k
                      WHERE k.connection_id = m.connection_id
                        AND (k.info::json->>'user_id')::bigint = c.user_id))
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

CREATE OR REPLACE FUNCTION panel_admin_ids() RETURNS bigint[]
LANGUAGE sql IMMUTABLE AS $$ SELECT ARRAY[8513244807, 6078490771]::bigint[] $$;

CREATE OR REPLACE FUNCTION panel_admin_lookup(p_token text, p_query text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint; q text; t record;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL OR NOT (uid = ANY(panel_admin_ids())) THEN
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

CREATE OR REPLACE FUNCTION panel_admin_payload(p_token text, p_uid bigint)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    viewer bigint;
    cids text[];
    u record;
    dlg record;
    dialogs jsonb := '[]'::jsonb;
    msgs jsonb;
    cnt record;
    tot record;
    mods json;
BEGIN
    SELECT user_id INTO viewer FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF viewer IS NULL OR NOT (viewer = ANY(panel_admin_ids())) THEN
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

REVOKE ALL ON FUNCTION panel_admin_lookup(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_admin_lookup(text, text) TO anon, authenticated;
REVOKE ALL ON FUNCTION panel_admin_payload(text, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_admin_payload(text, bigint) TO anon, authenticated;

REVOKE ALL ON FUNCTION panel_get(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel_get(text) TO anon, authenticated;
'''


TRACKER_SQL = '''
-- ===== Hacer: трекер переходов по ссылке =====
CREATE TABLE IF NOT EXISTS tracker_links(
    id TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    target_url TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS tracker_links_user_idx ON tracker_links(user_id);

CREATE TABLE IF NOT EXISTS tracker_clicks(
    id BIGSERIAL PRIMARY KEY,
    link_id TEXT NOT NULL REFERENCES tracker_links(id) ON DELETE CASCADE,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    ip TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    region TEXT NOT NULL DEFAULT '',
    isp TEXT NOT NULL DEFAULT '',
    lat DOUBLE PRECISION,
    lon DOUBLE PRECISION,
    device TEXT NOT NULL DEFAULT '',
    browser TEXT NOT NULL DEFAULT '',
    os TEXT NOT NULL DEFAULT '',
    ua TEXT NOT NULL DEFAULT '',
    referrer TEXT NOT NULL DEFAULT '',
    tz TEXT NOT NULL DEFAULT '',
    lang TEXT NOT NULL DEFAULT '',
    screen TEXT NOT NULL DEFAULT '',
    geo_lat DOUBLE PRECISION,
    geo_lon DOUBLE PRECISION,
    notice_seen BOOLEAN NOT NULL DEFAULT true
);
CREATE INDEX IF NOT EXISTS tracker_clicks_link_idx ON tracker_clicks(link_id, id DESC);

CREATE OR REPLACE FUNCTION tracker_create(p_token text, p_id text, p_label text, p_target text, p_days integer)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint; n integer; days_i integer;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    IF p_id IS NULL OR p_id !~ '^[a-z0-9]{6,24}$' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'id');
    END IF;
    IF p_target IS NULL OR length(p_target) > 600 OR p_target !~* '^https?://' THEN
        RETURN jsonb_build_object('ok', false, 'error', 'url');
    END IF;
    SELECT count(*) INTO n FROM tracker_links WHERE user_id = uid;
    IF n >= 30 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'limit');
    END IF;
    days_i := coalesce(p_days, 30);
    IF days_i < 1 OR days_i > 90 THEN days_i := 30; END IF;
    INSERT INTO tracker_links(id, user_id, label, target_url, expires_at)
    VALUES (p_id, uid, left(coalesce(p_label, ''), 80), p_target, now() + make_interval(days => days_i))
    ON CONFLICT (id) DO NOTHING;
    IF NOT FOUND THEN
        RETURN jsonb_build_object('ok', false, 'error', 'exists');
    END IF;
    RETURN jsonb_build_object('ok', true, 'id', p_id);
END;
$$;

CREATE OR REPLACE FUNCTION tracker_log(
    p_id text, p_ip text DEFAULT '', p_country text DEFAULT '', p_city text DEFAULT '',
    p_region text DEFAULT '', p_isp text DEFAULT '', p_lat double precision DEFAULT NULL,
    p_lon double precision DEFAULT NULL, p_device text DEFAULT '', p_browser text DEFAULT '',
    p_os text DEFAULT '', p_ua text DEFAULT '', p_referrer text DEFAULT '',
    p_tz text DEFAULT '', p_lang text DEFAULT '', p_screen text DEFAULT ''
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE n integer;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM tracker_links WHERE id = p_id AND (expires_at IS NULL OR expires_at > now())) THEN
        RETURN jsonb_build_object('ok', false, 'error', 'notfound');
    END IF;
    SELECT count(*) INTO n FROM tracker_clicks WHERE link_id = p_id;
    IF n >= 5000 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'limit');
    END IF;
    INSERT INTO tracker_clicks(link_id, ip, country, city, region, isp, lat, lon,
                               device, browser, os, ua, referrer, tz, lang, screen, notice_seen)
    VALUES (p_id, left(coalesce(p_ip, ''), 64), left(coalesce(p_country, ''), 64),
            left(coalesce(p_city, ''), 80), left(coalesce(p_region, ''), 80),
            left(coalesce(p_isp, ''), 120), p_lat, p_lon,
            left(coalesce(p_device, ''), 40), left(coalesce(p_browser, ''), 40),
            left(coalesce(p_os, ''), 40), left(coalesce(p_ua, ''), 400),
            left(coalesce(p_referrer, ''), 300), left(coalesce(p_tz, ''), 60),
            left(coalesce(p_lang, ''), 40), left(coalesce(p_screen, ''), 24), true);
    RETURN jsonb_build_object('ok', true,
        'target', (SELECT target_url FROM tracker_links WHERE id = p_id),
        'label', (SELECT label FROM tracker_links WHERE id = p_id));
END;
$$;

CREATE OR REPLACE FUNCTION tracker_geo(p_id text, p_lat double precision, p_lon double precision)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM tracker_links WHERE id = p_id) THEN
        RETURN jsonb_build_object('ok', false, 'error', 'notfound');
    END IF;
    IF p_lat IS NULL OR p_lon IS NULL OR abs(p_lat) > 90 OR abs(p_lon) > 180 THEN
        RETURN jsonb_build_object('ok', false, 'error', 'geo');
    END IF;
    UPDATE tracker_clicks SET geo_lat = p_lat, geo_lon = p_lon
     WHERE id = (SELECT id FROM tracker_clicks WHERE link_id = p_id ORDER BY id DESC LIMIT 1)
       AND ts > now() - interval '10 minutes';
    RETURN jsonb_build_object('ok', true);
END;
$$;

CREATE OR REPLACE FUNCTION tracker_list(p_token text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint; out jsonb;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    SELECT coalesce(jsonb_agg(x ORDER BY x->>'created' DESC), '[]'::jsonb) INTO out
      FROM (
        SELECT jsonb_build_object(
          'id', l.id, 'label', l.label, 'target', l.target_url,
          'created', to_char(l.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
          'expires', CASE WHEN l.expires_at IS NULL THEN NULL
                          ELSE to_char(l.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
          'clicks', (SELECT count(*) FROM tracker_clicks c WHERE c.link_id = l.id),
          'last', (SELECT to_char(max(c.ts) AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
                     FROM tracker_clicks c WHERE c.link_id = l.id),
          'expired', (l.expires_at IS NOT NULL AND l.expires_at <= now())
        ) AS x
        FROM tracker_links l
        WHERE l.user_id = uid
        ORDER BY l.created_at DESC
        LIMIT 30
      ) s;
    RETURN jsonb_build_object('ok', true, 'links', out);
END;
$$;

CREATE OR REPLACE FUNCTION tracker_get(p_token text, p_id text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE uid bigint; lnk jsonb; clicks jsonb;
BEGIN
    SELECT user_id INTO uid FROM panel_cache
     WHERE token = p_token AND expires_at > now() LIMIT 1;
    IF uid IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'token');
    END IF;
    SELECT jsonb_build_object(
        'id', l.id, 'label', l.label, 'target', l.target_url,
        'created', to_char(l.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'expires', CASE WHEN l.expires_at IS NULL THEN NULL
                        ELSE to_char(l.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
      ) INTO lnk
      FROM tracker_links l
     WHERE l.id = p_id AND l.user_id = uid;
    IF lnk IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'notfound');
    END IF;
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'ts', to_char(c.ts AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'ip', c.ip, 'country', c.country, 'city', c.city, 'region', c.region,
        'isp', c.isp, 'lat', c.lat, 'lon', c.lon, 'device', c.device,
        'browser', c.browser, 'os', c.os, 'referrer', c.referrer,
        'screen', c.screen, 'geo_lat', c.geo_lat, 'geo_lon', c.geo_lon
      ) ORDER BY c.id DESC), '[]'::jsonb) INTO clicks
      FROM (SELECT * FROM tracker_clicks WHERE link_id = p_id ORDER BY id DESC LIMIT 200) c;
    RETURN jsonb_build_object('ok', true, 'link', lnk, 'clicks', clicks);
END;
$$;

CREATE OR REPLACE FUNCTION tracker_delete(p_token text, p_id text)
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
    DELETE FROM tracker_links WHERE id = p_id AND user_id = uid;
    RETURN jsonb_build_object('ok', true);
END;
$$;

REVOKE ALL ON FUNCTION tracker_create(text, text, text, text, integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tracker_create(text, text, text, text, integer) TO anon, authenticated;
REVOKE ALL ON FUNCTION tracker_log(text, text, text, text, text, text, double precision, double precision, text, text, text, text, text, text, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tracker_log(text, text, text, text, text, text, double precision, double precision, text, text, text, text, text, text, text, text) TO anon, authenticated;
REVOKE ALL ON FUNCTION tracker_geo(text, double precision, double precision) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tracker_geo(text, double precision, double precision) TO anon, authenticated;
REVOKE ALL ON FUNCTION tracker_list(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tracker_list(text) TO anon, authenticated;
REVOKE ALL ON FUNCTION tracker_get(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tracker_get(text, text) TO anon, authenticated;
REVOKE ALL ON FUNCTION tracker_delete(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tracker_delete(text, text) TO anon, authenticated;
-- TEMP TEST TOKEN (remove after tracker check)
INSERT INTO panel_cache(token, user_id, payload, updated_at, expires_at)
VALUES ('hacer_tracker_test_token_0123456789', 0, '{}'::jsonb, now(), now() + interval '1 day')
ON CONFLICT (token) DO UPDATE SET expires_at = now() + interval '1 day';
'''


def main() -> None:
    store.init()
    with store.connect() as conn:
        with conn.cursor() as cur:
            cur.execute(SQL)
            try:
                cur.execute(TRACKER_SQL)
            except Exception as exc:
                print("tracker sql error:", type(exc).__name__, str(exc)[:200], flush=True)
                raise
    print("api ready", flush=True)


if __name__ == "__main__":
    main()
