#!/usr/bin/env bash
# Capture one device's traffic on an SSH-reachable router, or watch its tracked
# connections, without installing anything permanently on the router.
#
# capture: uploads a checksum-verified static tcpdump to a private temporary
#   directory, streams a filtered capture back as a local pcap until the time or
#   packet limit, then deletes the binary.
# conntrack: prints the router's tracked IPv4 connections for one source address
#   once a second. Read-only; nothing is uploaded.
# Remote commands are built locally on purpose; every value is quoted with squote.
# shellcheck disable=SC2029
set -euo pipefail
umask 077

usage() {
  cat <<'EOF'
Usage:
  router-capture.sh capture   --target USER@HOST [--port N] --binary PATH [--sha256 HEX]
                              --iface IFACE --filter EXPR [--duration SECS] [--count N] [--out FILE]
  router-capture.sh conntrack --target USER@HOST [--port N] --source IP [--duration SECS]

capture     Upload a static tcpdump built for the router's CPU, record a filtered
            capture to a local pcap, and remove the binary again. The binary must
            match --sha256 or the hex digest in PATH.sha256.
conntrack   Print the router's tracked IPv4 connections whose source is IP, once a
            second. Read-only.

Options:
  --target USER@HOST   SSH destination (host keys must already be known).
  --port N             SSH port (default 22).
  --iface IFACE        Router interface to capture on, for example a LAN bridge.
  --filter EXPR        tcpdump filter, for example 'host 192.0.2.10 and port 53'.
  --duration SECS      Stop after this many seconds, 1-600 (default 45).
  --count N            Stop after this many packets (default 2000).
  --out FILE           Local pcap path (default ./capture-YYYYmmdd-HHMMSS.pcap).
  --source IP          Source IPv4 address to follow in conntrack mode.
Environment: ROUTER_CAPTURE_TARGET, ROUTER_CAPTURE_PORT and ROUTER_CAPTURE_TCPDUMP
supply defaults for --target, --port and --binary.
EOF
}

die() { echo "router-capture: $*" >&2; exit 2; }
# Quote one argument for the router's POSIX shell.
squote() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }

mode=${1:-}
case "$mode" in
  capture|conntrack) shift ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

target=${ROUTER_CAPTURE_TARGET:-}
port=${ROUTER_CAPTURE_PORT:-22}
binary=${ROUTER_CAPTURE_TCPDUMP:-}
sha256='' iface='' filter='' source_ip='' out=''
duration=45 count=2000
while (($#)); do
  [[ $1 == -h || $1 == --help ]] && { usage; exit 0; }
  [[ $# -ge 2 ]] || die "$1 requires a value"
  case "$1" in
    --target) target=$2 ;;
    --port) port=$2 ;;
    --binary) binary=$2 ;;
    --sha256) sha256=$2 ;;
    --iface) iface=$2 ;;
    --filter) filter=$2 ;;
    --duration) duration=$2 ;;
    --count) count=$2 ;;
    --out) out=$2 ;;
    --source) source_ip=$2 ;;
    *) die "unknown option $1" ;;
  esac
  shift 2
done

[[ -n $target ]] || die '--target is required'
[[ $port =~ ^[0-9]+$ ]] || die '--port must be a number'
if [[ ! $duration =~ ^[0-9]+$ ]] || ((duration < 1 || duration > 600)); then die '--duration must be 1-600'; fi

session=$(mktemp -d "${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}/router-capture.XXXXXX")
ssh_opts=(-p "$port" -o StrictHostKeyChecking=yes -o ControlMaster=auto -o ControlPersist=60
          -o "ControlPath=$session/socket")
remote_dir=''
cleanup() {
  if [[ -n $remote_dir ]]; then
    ssh "${ssh_opts[@]}" -o BatchMode=yes "$target" \
      "rm -f $(squote "$remote_dir/tcpdump"); rmdir $(squote "$remote_dir") 2>/dev/null" \
      </dev/null >/dev/null 2>&1 || echo "router-capture: could not remove $remote_dir on $target" >&2
  fi
  ssh "${ssh_opts[@]}" -O exit "$target" </dev/null >/dev/null 2>&1 || true
  rm -rf "$session"
}
trap cleanup EXIT

if [[ $mode == conntrack ]]; then
  [[ $source_ip =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || die '--source must be an IPv4 address'
  # shellcheck disable=SC2016  # expanded by the router's shell
  remote='set -eu
ip=$1 duration=$2
if [ -r /proc/net/nf_conntrack ]; then table=/proc/net/nf_conntrack
elif [ -r /proc/net/ip_conntrack ]; then table=/proc/net/ip_conntrack
else echo "No readable conntrack table; nothing changed." >&2; exit 1; fi
i=0
while [ "$i" -lt "$duration" ]; do
  date "+%Y-%m-%dT%H:%M:%S%z"
  grep -F "src=$ip " "$table" || :
  sleep 1
  i=$((i + 1))
done'
  echo "Following connections from $source_ip for $duration seconds." >&2
  ssh "${ssh_opts[@]}" "$target" "sh -c $(squote "$remote") sh $(squote "$source_ip") $duration" </dev/null
  exit
fi

[[ -n $binary && -f $binary ]] || die '--binary must name the static tcpdump built for the router'
[[ -n $iface ]] || die '--iface is required'
[[ -n $filter ]] || die '--filter is required; capture only the traffic you need'
if [[ ! $count =~ ^[0-9]+$ ]] || ((count < 1)); then die '--count must be a positive number'; fi
if [[ -z $sha256 && -f $binary.sha256 ]]; then
  read -r sha256 _ < "$binary.sha256"
fi
[[ $sha256 =~ ^[0-9a-f]{64}$ ]] || die "give --sha256 or write the digest to $binary.sha256"
actual=$(sha256sum "$binary")
[[ ${actual%% *} == "$sha256" ]] || die "digest mismatch for $binary"
out=${out:-capture-$(date +%Y%m%d-%H%M%S).pcap}
[[ ! -e $out ]] || die "$out already exists"

remote_dir="/tmp/router-capture-${session##*.}"
ssh "${ssh_opts[@]}" "$target" "set -e; umask 077; mkdir $(squote "$remote_dir"); \
cat > $(squote "$remote_dir/tcpdump"); chmod 700 $(squote "$remote_dir/tcpdump"); \
$(squote "$remote_dir/tcpdump") --version >/dev/null" < "$binary"

# shellcheck disable=SC2016  # expanded by the router's shell
remote='set -u
dir=$1 iface=$2 duration=$3 count=$4 filter=$5
"$dir/tcpdump" -i "$iface" -p -nn -s 0 -U -c "$count" -w - "$filter" &
capture=$!
(sleep "$duration"; kill -INT "$capture" 2>/dev/null || :) &
timer=$!
trap '"'"'kill -INT "$capture" 2>/dev/null; kill "$timer" 2>/dev/null; exit 130'"'"' HUP INT TERM
wait "$capture"
status=$?
kill "$timer" 2>/dev/null || :
exit "$status"'

echo "Capturing on $iface for up to $duration seconds or $count packets: $filter" >&2
ssh "${ssh_opts[@]}" "$target" "sh -c $(squote "$remote") sh $(squote "$remote_dir") \
$(squote "$iface") $duration $count $(squote "$filter")" </dev/null > "$out"
if (($(stat -c %s "$out") <= 24)); then
  echo "router-capture: no packets matched; kept empty capture $out" >&2
  exit 1
fi
echo "Saved capture: $out" >&2
