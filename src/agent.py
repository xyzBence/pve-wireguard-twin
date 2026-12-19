#!/usr/bin/python3
"""AI-generated • container-side role changes, probes and guarded updates."""
import concurrent.futures
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import time

CONF = Path("/etc/wireguard/wg0.conf")
STAGE = Path("/etc/wireguard/twin-new.conf")
WG = "wg-quick@wg0.service"
MARK = Path("/run/twin-failure")
BLOCK = Path("/run/twin-block")
LOCK = "/run/twin-role.lock"


def run(*cmd, timeout=3, strict=True):
    return sp.run(cmd, text=True, stdout=sp.PIPE, stderr=sp.DEVNULL,
                  check=strict, timeout=timeout)


def ok(*cmd):
    try:
        return run(*cmd, timeout=1.5, strict=False).returncode == 0
    except (OSError, sp.TimeoutExpired):
        return False


def addresses(device):
    return {i["local"] for row in json.loads(run("ip", "-j", "-4", "addr", "show",
            "dev", device).stdout) for i in row.get("addr_info", [])}


def network():
    subnet = str(ipaddress.ip_interface(S["vpn"]).network)
    return (ME["ip"] in addresses(IF) and
            Path("/proc/sys/net/ipv4/ip_forward").read_text().strip() == "1" and
            Path("/sys/class/net", IF, "carrier").read_text().strip() == "1" and
            CONF.is_file() and
            ok("iptables", "-w", "1", "-t", "nat", "-C", "POSTROUTING",
               "-s", subnet, "-o", IF, "-m", "comment", "--comment",
               "wireguard-nat-rule", "-j", "MASQUERADE"))


def connectivity():
    def probe(host):
        return ok("ping", "-I", IF, "-c", "1", "-W", "1", host)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        return any(pool.map(probe, [S["gateway"], S["switch"]]))


def wireguard():
    return (ok("systemctl", "is-active", "--quiet", WG)
            and run("wg", "show", "wg0", "listen-port").stdout.strip() == str(S["port"])
            and S["vpn"].split("/")[0] in addresses("wg0")
            and bool(run("wg", "show", "wg0", "peers").stdout.strip()))


def service():
    now = int(time.monotonic())
    if BLOCK.exists():
        if now < int(BLOCK.read_text()):
            return False
        BLOCK.unlink(missing_ok=True)
    if S["vip"] not in addresses(IF) or wireguard():
        MARK.unlink(missing_ok=True)
        return True
    count = int(MARK.read_text()) + 1 if MARK.exists() else 1
    if count < 3:
        MARK.write_text(str(count))
        return True
    BLOCK.write_text(str(now + 300))
    MARK.unlink(missing_ok=True)
    ok("logger", "-t", "twin", "WG hibás, 300 s várakozás")
    return False


def role(mode):
    if mode not in ("MASTER", "BACKUP", "FAULT", "STOP"):
        return False
    with open(LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ok("logger", "-t", "twin", mode)
        if mode == "MASTER":
            if S["vip"] not in addresses(IF):
                return False
            run("systemctl", "start", WG, timeout=30)
            if DDNS:
                run("systemctl", "start", DDNS, timeout=30)
        else:
            run("systemctl", "stop", WG, *([DDNS] if DDNS else []), timeout=40)
    return True


def status():
    vip = S["vip"] in addresses(IF)
    names = ["keepalived", WG] + ([DDNS] if DDNS else [])
    states = run("systemctl", "is-active", *names, strict=False).stdout.split()
    if len(states) != len(names):
        raise ValueError("state")
    data = dict(vip=vip, keepalived=states[0], wg=states[1],
                ddns=states[2] if DDNS else "off", network=network(),
                connectivity=connectivity(), healthy=wireguard() if vip else None,
                blocked=BLOCK.exists())
    print(json.dumps(data))
    return True


def peer_policy(text):
    """Only allow peer data (never new executable directives)."""
    fields = {"PublicKey", "PresharedKey", "AllowedIPs", "PersistentKeepalive", "Endpoint"}
    header, groups = [], []
    for line in text.splitlines():
        # Reject physical lines that Python splitlines and wg-quick could parse differently.
        part = line.split("#", 1)[0].strip()
        if not part:
            continue
        if part == "[Peer]":
            groups.append({})
        elif not groups:
            header.append(part)
        else:
            key, sep, value = part.partition("=")
            key = key.strip()
            if key not in fields or not sep or not value.strip() or key in groups[-1]:
                raise ValueError("peer")
            groups[-1][key] = value.strip()
    if not groups or not header or header[0] != "[Interface]":
        raise ValueError("sections")
    pub = set()
    routes = set()
    for g in groups:
        if g["PublicKey"] in pub:
            raise ValueError("duplicate key")
        pub.add(g["PublicKey"])
        for r in g["AllowedIPs"].split(","):
            route = ipaddress.ip_network(r.strip(), strict=True)
            if route.prefixlen != route.max_prefixlen or route in routes:
                raise ValueError("road-warrior routes only")
            routes.add(route)
    return header, len(groups)


def verify(old, new):
    # Compare raw interface directives as wg-quick reads them, preserving local hooks.
    def parse(data):
        if any(c < 32 and c not in (9, 10) for c in data):
            raise ValueError("control")
        text = data.decode()
        if any(c in text for c in "\u0085\u2028\u2029"):
            raise ValueError("line separator")
        return peer_policy(text)
    before, _ = parse(old)
    after, count = parse(new)
    if before != after or any(re.match("(?i)saveconfig\\s*=", x) for x in after):
        raise ValueError("header")
    return count


def apply():
    if D["role"] != "backup":
        return False
    with open(LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old, new = CONF.read_bytes(), STAGE.read_bytes()
        count = verify(old, new)
        if S["vip"] in addresses(IF) or Path("/sys/class/net/wg0").exists():
            print("DEFERRED")
            return False
        stripped = run("wg-quick", "strip", str(STAGE)).stdout
        stripped = "\n".join(x for x in stripped.splitlines()
                             if not re.match(r"(?i)^\s*listenport\s*=", x)) + "\n"
        run("ip", "link", "add", "twin-check", "type", "wireguard")
        try:
            sp.run(["wg", "setconf", "twin-check", "/dev/stdin"], text=True,
                   input=stripped, check=True, stderr=sp.DEVNULL, timeout=5)
            if len(run("wg", "show", "twin-check", "peers").stdout.split()) != count:
                return False
        finally:
            run("ip", "link", "del", "twin-check")
        if CONF.read_bytes() != old or STAGE.read_bytes() != new or S["vip"] in addresses(IF):
            return False
        previous = CONF.with_name(".twin-previous.tmp")
        previous.write_bytes(old)
        previous.chmod(0o600)
        previous.replace(CONF.with_name("wg0.conf.previous"))
        STAGE.chmod(0o600)
        STAGE.replace(CONF)
        print("UPDATED", count)
        return True


if __name__ == "__main__":
    os.umask(0o077)
    D = json.loads(Path("/etc/twin.json").read_text())
    S, ME = D["site"], D[D["role"]]
    IF = S["interface"]
    DDNS = {"external": S["external_unit"], "off": None,
            "cloudflare": "twin-ddns.service"}[S["ddns"]]
    try:
        actions = dict(network=network, connectivity=connectivity, service=service,
                       role=role, status=status, apply=apply, wireguard=wireguard)
        sys.exit(0 if actions[sys.argv[1]](*sys.argv[2:]) else 1)
    except Exception as exc:
        print("twin-agent:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
