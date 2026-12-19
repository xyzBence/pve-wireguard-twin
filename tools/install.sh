#!/bin/bash
# AI-generated. Run in one generated node directory on the matching PVE host.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ $(id -u) == 0 ]] || { echo "PVE root shell szükséges"; exit 1; }
val() { python3 -c 'import json,sys; d=json.load(open("site.json")); k=sys.argv[1]; print(d["role"] if k=="role" else d[d["role"]][k] if k in d[d["role"]] else d["site"][k])' "$1"; }
node=$(val node)
ct=$(val ct)
addr=$(val ip)
role=$(val role)
ddns=$(val ddns)
[[ $(hostname -s) == "$node" ]] || { echo "Másik gép kell: $node"; exit 1; }
ctrun() { pct exec "$ct" -- "$@"; }
[[ $(pct status "$ct") == "status: running" ]]
ctrun ip -o -4 addr show | awk '{split($4,a,"/");print a[1]}' | grep -Fx "$addr"
for cmd in keepalived wg wg-quick ip ping iptables python3; do
  ctrun sh -c 'command -v "$1"' check "$cmd"
done
ctrun test -s /etc/wireguard/wg0.conf
if ctrun systemctl is-active --quiet keepalived; then
  echo "Már aktív Keepalived. Ne telepíts rá."; exit 1
fi
if [[ $ddns == cloudflare ]]; then
  ctrun sh -c 'command -v curl && test -s /etc/twin-cloudflare.json'
elif [[ $ddns == external ]]; then
  ctrun systemctl cat "$(val external_unit)" >/dev/null
fi
if [[ $(val mail) == True ]]; then
  test -x /usr/bin/msmtp && test -s /etc/msmtprc || { echo "msmtp hiányzik"; exit 1; }
fi
python3 -m compileall -q .
echo "Ellenőrzés kész: $node / CT $ct / $role"
[[ ${1:-} == --stage ]] || exit 0
for unit in twin-monitor.timer twin-sync.timer xyzbence-monitor.timer xyzbence-wg-sync.timer; do
  if systemctl is-active --quiet "$unit"; then echo "Aktív: $unit"; exit 1; fi
done
if [[ -e /opt/twin || -e /var/lib/twin || -e /etc/systemd/system/twin-monitor.timer ]]; then
  echo "Ütközés a hoston"; exit 1
fi
ctrun sh -ec 'for path in /etc/keepalived/keepalived.conf /etc/keepalived/twin.pending /etc/twin.json /usr/local/sbin/twin-agent /usr/local/sbin/twin-ddns /etc/systemd/system/twin-ddns.service; do
 if test -e "$path"; then echo "Ütközés: $path"; exit 1; fi
done'
install -d -m 700 /opt/twin /var/lib/twin
install -m 600 site.json monitor.py report.py sync.py /opt/twin/
install -m 644 twin-monitor.{timer,service} /etc/systemd/system/
if [[ $role == backup ]]; then install -m 644 twin-sync.{timer,service} /etc/systemd/system/; fi
systemctl daemon-reload
push() { pct push "$ct" "$1" "$2" --perms "$3" --user 0 --group 0; }
push site.json /etc/twin.json 0600
push agent.py /usr/local/sbin/twin-agent 0700
if [[ $ddns == cloudflare ]]; then
  push ddns.py /usr/local/sbin/twin-ddns 0700
  push twin-ddns.service /etc/systemd/system/twin-ddns.service 0644
  ctrun systemctl daemon-reload
fi
ctrun mkdir -p /etc/keepalived
push keepalived.conf /etc/keepalived/twin.pending 0600
ctrun keepalived -t -f /etc/keepalived/twin.pending
ctrun /usr/local/sbin/twin-agent network
ctrun /usr/local/sbin/twin-agent connectivity
echo "STAGED. A szolgáltatások indítása külön lépés."
