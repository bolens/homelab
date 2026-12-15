#!/bin/sh
set -eu
for key in SYNCCLIPBOARD_USERNAME SYNCCLIPBOARD_PASSWORD; do
  case "$key" in
    SYNCCLIPBOARD_USERNAME) value=${SYNCCLIPBOARD_USERNAME:-} ;;
    SYNCCLIPBOARD_PASSWORD) value=${SYNCCLIPBOARD_PASSWORD:-} ;;
  esac
  case "$value" in
    ""|REPLACE_*|CHANGE_ME*) printf '%s must contain a unique credential.\n' "$key" >&2; exit 1 ;;
  esac
done
exec dotnet /app/SyncClipboard.Server.dll --contentRoot /app/data
