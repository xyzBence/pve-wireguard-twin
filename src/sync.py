#!/usr/bin/python3
"""One-way pull. No keys in arguments, log output or persistent host files."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

CONF = "/etc/wireguard/wg0.conf"
NEW = "/etc/wireguard/twin-new.conf"


def read(*cmd):
    return sp.run(cmd, capture_output=True, check=True, timeout=35).stdout


def sync(d, apply=False):
    if d["role"] != "backup":
        raise ValueError("backup only")
    ct = str(d["backup"]["ct"])
    local = ["pct", "exec", ct, "--"]
    source = ["ssh", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oConnectTimeout=4",
              "root@" + d["primary"]["host"], "pct", "exec", str(d["primary"]["ct"]), "--"]
    with open("/run/twin-sync.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        a = read(*source, "sha256sum", CONF).split()[0]
        b = read(*local, "sha256sum", CONF).split()[0]
        if a == b:
            print("IDENTICAL")
            return
        if not apply:
            print("DIFFERENT")
            return
        data = read(*source, "cat", CONF)
        if not data or hashlib.sha256(data).hexdigest().encode() != a:
            raise ValueError("source changed")
        with tempfile.NamedTemporaryFile(dir="/run") as temp:
            temp.write(data)
            temp.flush()
            try:
                read("pct", "push", ct, temp.name, NEW, "--perms", "0600", "--user", "0", "--group", "0")
                if (read(*local, "sha256sum", NEW).split()[0] != a
                        or read(*source, "sha256sum", CONF).split()[0] != a
                        or read(*local, "sha256sum", CONF).split()[0] != b):
                    raise ValueError("concurrent change")
                read(*local, "/usr/local/sbin/twin-agent", "apply")
                print("UPDATED")
            finally:
                read(*local, "rm", "-f", NEW)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        sync(json.loads(Path("/opt/twin/site.json").read_text()), sys.argv[1:] == ["--apply"])
    except Exception as exc:
        print("SYNC FAILED OR DEFERRED:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
