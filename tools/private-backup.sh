#!/bin/bash
# Local PVE host only. No uploading. Pair with a separate stopped/snapshot LXC backup.
set -euo pipefail
umask 077
[[ $(id -u) == 0 && $# == 1 && $1 =~ ^[0-9]+$ ]] || { echo "root: bash private-backup.sh CTID"; exit 2; }
command -v gpg >/dev/null
pct config "$1" >/dev/null
dest="/root/twin-$(hostname -s)-CT$1-$(date +%Y%m%d-%H%M%S).tar.gpg"
paths=()
cd /
for f in opt/twin opt/xyzbence-monitor var/lib/twin var/lib/xyzbence-monitor etc/msmtprc root/twin.toml etc/pve/lxc/"$1".conf etc/systemd/system/{twin-,xyzbence-}*.{timer,service}; do
  [[ ! -e /$f ]] || paths+=("$f")
done
(("${#paths[@]}" > 0))
export GPG_TTY=$(tty)
tmp=$(mktemp -d /root/.twin-XXXXXXXX)
trap 'rm -f "$tmp/archive"; rmdir "$tmp"' EXIT
tar -C / -cf - "${paths[@]}" | gpg --symmetric --output "$tmp/archive"
gpg --decrypt "$tmp/archive" | tar -tf - >/dev/null
ln "$tmp/archive" "$dest"
echo "$dest"
echo "Csak a host kiegészítései! Külön LXC-mentés is kell."
