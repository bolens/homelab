#!/bin/sh
# Native Scrutiny script notifier. Credentials stay in a private curl config.
set -eu
config=/opt/scrutiny/config/gotify-curl.conf
test -r "$config"
message=$(printf '%s\n' \
  "${SCRUTINY_MESSAGE:-Scrutiny reported a disk-health event. Review the dashboard.}" \
  "Device: ${SCRUTINY_DEVICE_NAME:-unknown} (${SCRUTINY_DEVICE_TYPE:-unknown})" \
  "Host: ${SCRUTINY_HOST_ID:-local}" \
  "Failure type: ${SCRUTINY_FAILURE_TYPE:-unknown}" \
  "Date: ${SCRUTINY_DATE:-unknown}")
exec curl --config "$config" --fail --silent --show-error \
  --connect-timeout 5 --max-time 15 \
  --data-urlencode "title=${SCRUTINY_SUBJECT:-Scrutiny disk health}" \
  --data-urlencode "message=$message" \
  --data-urlencode "priority=5" --output /dev/null
