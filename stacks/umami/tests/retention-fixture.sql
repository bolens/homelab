-- Synthetic only. Run in an EMPTY DISPOSABLE PostgreSQL database, never live.
-- Minimal relevant columns/foreign keys from Umami 3.5.x, no client fixtures.
\set ON_ERROR_STOP on
\set website_id '00000000-0000-4000-8000-000000000001'
CREATE TABLE website (website_id uuid PRIMARY KEY);
CREATE TABLE session (session_id uuid PRIMARY KEY, website_id uuid REFERENCES website, created_at timestamptz);
CREATE TABLE website_event (event_id uuid PRIMARY KEY, website_id uuid REFERENCES website, session_id uuid REFERENCES session, created_at timestamptz);
CREATE TABLE event_data (event_data_id uuid PRIMARY KEY, website_id uuid REFERENCES website, website_event_id uuid REFERENCES website_event, created_at timestamptz);
CREATE TABLE session_data (session_data_id uuid PRIMARY KEY, website_id uuid REFERENCES website, session_id uuid REFERENCES session, created_at timestamptz);
CREATE TABLE session_link (session_id uuid, website_id uuid REFERENCES website, created_at timestamptz);
CREATE TABLE revenue (revenue_id uuid PRIMARY KEY, website_id uuid REFERENCES website, session_id uuid REFERENCES session, created_at timestamptz);
INSERT INTO website VALUES (:'website_id'), ('00000000-0000-4000-8000-000000000002');
INSERT INTO session VALUES
 ('00000000-0000-4000-8000-000000000101', :'website_id', now()-interval '100 days'),
 ('00000000-0000-4000-8000-000000000102', :'website_id', now()-interval '1 day'),
 ('00000000-0000-4000-8000-000000000103', :'website_id', now()-interval '90 days 12 hours'),
 ('00000000-0000-4000-8000-000000000201', '00000000-0000-4000-8000-000000000002', now()-interval '100 days');
INSERT INTO website_event VALUES
 ('00000000-0000-4000-8000-000000000301', :'website_id', '00000000-0000-4000-8000-000000000101', now()-interval '100 days'),
 ('00000000-0000-4000-8000-000000000302', :'website_id', '00000000-0000-4000-8000-000000000102', now()-interval '1 day'),
 ('00000000-0000-4000-8000-000000000303', :'website_id', '00000000-0000-4000-8000-000000000103', now()-interval '89 days 23 hours'),
 ('00000000-0000-4000-8000-000000000304', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000201', now()-interval '100 days');
INSERT INTO event_data VALUES ('00000000-0000-4000-8000-000000000401', :'website_id', '00000000-0000-4000-8000-000000000301', now()-interval '100 days');
INSERT INTO session_data VALUES
 ('00000000-0000-4000-8000-000000000501', :'website_id', '00000000-0000-4000-8000-000000000101', now()-interval '100 days'),
 ('00000000-0000-4000-8000-000000000502', :'website_id', '00000000-0000-4000-8000-000000000103', now()-interval '89 days 23 hours');
INSERT INTO session_link VALUES ('00000000-0000-4000-8000-000000000101', :'website_id', now()-interval '100 days');
INSERT INTO revenue VALUES
 ('00000000-0000-4000-8000-000000000601', :'website_id', '00000000-0000-4000-8000-000000000101', now()-interval '100 days'),
 ('00000000-0000-4000-8000-000000000602', :'website_id', '00000000-0000-4000-8000-000000000103', now()-interval '89 days 23 hours');
\ir ../retention.sql
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM session WHERE session_id='00000000-0000-4000-8000-000000000101') THEN RAISE EXCEPTION 'Expired target session survived'; END IF;
 IF EXISTS (SELECT 1 FROM event_data) OR EXISTS (SELECT 1 FROM session_link) THEN RAISE EXCEPTION 'Expired target properties survived'; END IF;
 IF (SELECT count(*) FROM website_event) <> 3 THEN RAISE EXCEPTION 'Current/other-site event preservation failed'; END IF;
 IF NOT EXISTS (SELECT 1 FROM session WHERE session_id='00000000-0000-4000-8000-000000000103') THEN RAISE EXCEPTION 'Old session with current dependencies was deleted'; END IF;
 IF NOT EXISTS (SELECT 1 FROM session WHERE session_id='00000000-0000-4000-8000-000000000201') THEN RAISE EXCEPTION 'Other website changed'; END IF;
END $$;
-- Once the straddling session's last dependent records expire, remove it too.
UPDATE website_event SET created_at=now()-interval '100 days' WHERE session_id='00000000-0000-4000-8000-000000000103';
UPDATE session_data SET created_at=now()-interval '100 days' WHERE session_id='00000000-0000-4000-8000-000000000103';
UPDATE revenue SET created_at=now()-interval '100 days' WHERE session_id='00000000-0000-4000-8000-000000000103';
\ir ../retention.sql
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM session WHERE session_id='00000000-0000-4000-8000-000000000103') THEN RAISE EXCEPTION 'Session survived after dependencies expired'; END IF;
 IF (SELECT count(*) FROM website_event) <> 2 THEN RAISE EXCEPTION 'Fresh/other-site event changed'; END IF;
END $$;
SELECT 'retention fixture passed: expired, current, other-site and straddling-session cases';
