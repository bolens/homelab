#!/bin/sh
# Called only by the successful-backup hook in the local repository override.
# This hook is the repository's only retention owner: it applies to every
# snapshot, whichever host, job or person created it.
set -eu

keep_last=${LOCAL_KEEP_LAST:-3}
keep_daily=${LOCAL_KEEP_DAILY:-7}
keep_weekly=${LOCAL_KEEP_WEEKLY:-4}
keep_monthly=${LOCAL_KEEP_MONTHLY:-3}
one_off_within=${LOCAL_ONE_OFF_KEEP_WITHIN:-30d}
scheduled_tags=${LOCAL_SCHEDULED_TAGS:-scheduled}
for count in "$keep_last" "$keep_daily" "$keep_weekly" "$keep_monthly"; do
    case "$count" in
        ''|*[!0-9]*) echo "Retention counts must be positive integers" >&2; exit 1 ;;
    esac
    if [ "$count" -lt 1 ]; then
        echo "Retention counts must be positive integers" >&2
        exit 1
    fi
done
one_off_days=${one_off_within%d}
case "$one_off_within:$one_off_days" in
    *d:*[!0-9]*|*d:|[!0-9]*:*|*[!d]:*) one_off_days=0 ;;
esac
if [ "$one_off_days" -lt 1 ]; then
    echo "LOCAL_ONE_OFF_KEEP_WITHIN must be a whole number of days of at least 1d, such as 30d" >&2
    exit 1
fi
keep_tags=
for tag in $scheduled_tags; do
    case "$tag" in
        *[!A-Za-z0-9._-]*) echo "LOCAL_SCHEDULED_TAGS entries may use only letters, digits, '.', '_' and '-'" >&2; exit 1 ;;
    esac
    keep_tags="$keep_tags --keep-tag $tag"
done
if [ -z "$keep_tags" ]; then
    echo "LOCAL_SCHEDULED_TAGS must name at least one scheduled tag" >&2
    exit 1
fi

# Pass 1: every backup identity keeps the same latest copies. An identity is the
# snapshot's host and tags, so changing source paths do not split one job into
# many groups that are each too small to thin. Use an explicit local target so
# this hook cannot prune the old S3 repository.
restic --repo /repository forget --group-by host,tags \
    --keep-last "$keep_last" --keep-daily "$keep_daily" \
    --keep-weekly "$keep_weekly" --keep-monthly "$keep_monthly"

# Pass 2: snapshots without a scheduled tag are one-off recovery points. They
# expire once they are older than the one-off window. With a single group the
# window is measured from the newest snapshot, which is the scheduled backup
# that just completed, so a one-off is not kept forever as its group's latest.
# shellcheck disable=SC2086 # keep_tags holds validated, separate flags.
restic --repo /repository forget --group-by '' \
    --keep-within "$one_off_within" $keep_tags

# Prune at most weekly, after a successful backup. A failed prune leaves the
# timestamp unchanged and will be retried after the next successful backup.
stamp=/cache/local-retention-last-prune
now=$(date +%s)
last=0
if [ -f "$stamp" ]; then
    read -r last < "$stamp" || last=0
fi
case "$last" in ''|*[!0-9]*) last=0 ;; esac
if [ "$now" -lt "$last" ] || [ "$((now - last))" -ge 604800 ]; then
    restic --repo /repository prune --max-repack-size 1G --max-unused 5%
    printf '%s\n' "$now" > "$stamp"
fi

# Report capacity pressure through the success hook's maintenance heartbeat.
# Run this after retention so a low-space warning never prevents cleanup.
free_percent=$(df -Pk /repository | awk 'NR == 2 { print int(100 * $4 / $2) }')
if [ -z "$free_percent" ] || [ "$free_percent" -lt 20 ]; then
    echo "Backup disk free space is below 20% or could not be measured" >&2
    exit 1
fi
