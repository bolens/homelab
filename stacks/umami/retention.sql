-- Umami 3.5.x PostgreSQL; website-scoped daily expiry, no schema changes.
-- psql quotes the variable as a literal; UUID cast rejects invalid values.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';
CREATE TEMP TABLE analytics_expired_events ON COMMIT DROP AS
  SELECT event_id FROM website_event
  WHERE website_id = :'website_id'::uuid
    AND created_at < CURRENT_TIMESTAMP - INTERVAL '90 days';
DELETE FROM event_data WHERE website_id = :'website_id'::uuid
  AND (created_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
    OR website_event_id IN (SELECT event_id FROM analytics_expired_events));
DELETE FROM revenue WHERE website_id = :'website_id'::uuid
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '90 days';
DELETE FROM website_event WHERE website_id = :'website_id'::uuid
  AND event_id IN (SELECT event_id FROM analytics_expired_events);
DELETE FROM session_data WHERE website_id = :'website_id'::uuid
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '90 days';
DELETE FROM session_link WHERE website_id = :'website_id'::uuid
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '90 days';
DELETE FROM session s WHERE website_id = :'website_id'::uuid
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
  AND NOT EXISTS (SELECT 1 FROM website_event e WHERE e.session_id = s.session_id)
  AND NOT EXISTS (SELECT 1 FROM session_data d WHERE d.session_id = s.session_id)
  AND NOT EXISTS (SELECT 1 FROM revenue r WHERE r.session_id = s.session_id);
COMMIT;
