#!/bin/sh
# Fail closed: missing/invalid scope never becomes a whole-database deletion.
set -eu
: "${RETENTION_WEBSITE_ID:?Set the website UUID for retention}"
printf '%s' "$RETENTION_WEBSITE_ID" | grep -Eq '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
export PGPASSWORD="$POSTGRES_PASSWORD"
export PGUSER="$POSTGRES_USER" PGDATABASE="$POSTGRES_DB"
while :; do
  psql -X --set=ON_ERROR_STOP=1 --set=website_id="$RETENTION_WEBSITE_ID" --file=/opt/retention.sql
  date +%s > /tmp/retention-ok
  sleep 86400
done
