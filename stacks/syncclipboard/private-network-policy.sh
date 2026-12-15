#!/usr/bin/env bash
# Optional Docker forwarding restriction for the direct private TLS override.
set -euo pipefail
action=${1:?apply or remove}
bind_ip=${2:?published IPv4 address}
port=${3:?published TCP port}
interface=${4:?permitted guest interface}
[[ "$bind_ip" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ "$port" =~ ^[0-9]+$ && "$port" -ge 1 && "$port" -le 65535 ]]
[[ "$interface" =~ ^[a-zA-Z0-9_.:-]+$ ]]
rule=(-p tcp -m conntrack --ctstate NEW --ctorigdst "$bind_ip" --ctorigdstport "$port"
      '!' -i "$interface" -m comment --comment syncclipboard-private-ingress
      -j REJECT --reject-with tcp-reset)
case "$action" in
  apply)
    iptables -S DOCKER-USER >/dev/null
    if ! iptables -C DOCKER-USER "${rule[@]}" 2>/dev/null; then
      iptables -I DOCKER-USER 1 "${rule[@]}"
    fi
    ;;
  remove)
    if iptables -C DOCKER-USER "${rule[@]}" 2>/dev/null; then
      iptables -D DOCKER-USER "${rule[@]}"
    fi
    ;;
  *) echo 'Expected apply or remove.' >&2; exit 2 ;;
esac
