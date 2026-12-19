#!/usr/bin/env python3
"""PVE WireGuard Twin • AI-generated, offline configuration builder."""
import argparse
import ipaddress as ip
import json
from pathlib import Path
import re
import shutil
import tomllib
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
ROLES = ("primary", "backup")


def check(d):
    def require(ok, label):
        if not ok:
            raise ValueError("Érvénytelen beállítás: " + label)
    s = d["site"]
    a, b = [d[k] for k in ROLES]
    lan = ip.IPv4Network(s["network"])
    tun = ip.IPv4Interface(s["vpn"])
    require(not lan.overlaps(tun.network), "VPN/LAN átfedés")
    require(tun.ip not in (tun.network.network_address, tun.network.broadcast_address), "vpn")
    addresses = [s[k] for k in ("vip", "gateway", "switch")]
    for r in (a, b):
        addresses.extend((r["ip"], r["host"]))
        require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,62}", r["node"]), "node")
        require(type(r["ct"]) is int and 100 <= r["ct"] < 1000000000, "ct")
        require(type(r["priority"]) is int, "priority")
    require(len(set(addresses)) == 7, "azonos címek")
    for addr in addresses:
        require(ip.IPv4Address(addr) in lan and ip.IPv4Address(addr) not in
                (lan.network_address, lan.broadcast_address), addr)
    require(a["node"] != b["node"] and a["ct"] != b["ct"], "node/ct")
    require(1 <= b["priority"] < a["priority"] <= 254, "priority")
    for k, limit in (("vrid", 255), ("port", 65535)):
        require(type(s[k]) is int and 1 <= s[k] <= limit, k)
    require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.-]{0,14}", s["interface"]), "interface")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]+", s["endpoint"]), "endpoint")
    require(s["ddns"] in ("off", "external", "cloudflare"), "ddns")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.@-]*\.service", s["external_unit"]), "external_unit")
    require(type(s["mail"]) is bool, "mail")
    for k in ("sender", "recipient"):
        require(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_+.-]*@[a-zA-Z0-9.-]+", s[k]), k)
    ZoneInfo(s["timezone"])


def keepalived(d, role):
    s = d["site"]
    me = d[role]
    other = d["backup" if role == "primary" else "primary"]
    result = f"""global_defs {{
    router_id TWIN_{role.upper()}
    script_user root
    enable_script_security
}}
"""
    checks = [("network", 3, 2, 3, 2), ("connectivity", 3, 2, 2, 3),
              ("service", 5, 4, 1, 2)]
    for name, interval, timeout, fall, rise in checks:
        result += f"""
vrrp_script WG_{name.upper()} {{
    script "/usr/local/sbin/twin-agent {name}"
    interval {interval}
    timeout {timeout}
    fall {fall}
    rise {rise}
    weight 0
    init_fail
}}
"""
    result += f"""
vrrp_instance WG_VPN {{
    state BACKUP
    interface {s['interface']}
    virtual_router_id {s['vrid']}
    priority {me['priority']}
    advert_int 1
    unicast_src_ip {me['ip']}
    unicast_peer {{
        {other['ip']}
    }}
    track_script {{
        WG_NETWORK
        WG_CONNECTIVITY
        WG_SERVICE
    }}
    virtual_ipaddress {{
        {s['vip']}/32 dev {s['interface']}
    }}
"""
    for mode in ("master", "backup", "fault", "stop"):
        result += f'    notify_{mode} "/usr/local/sbin/twin-agent role {mode.upper()}"\n'
    return result + "}\n"


def render(d, output):
    check(d)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for role in ROLES:
        folder = output / role
        folder.mkdir(mode=0o700)
        (folder / "site.json").write_text(json.dumps(dict(d, role=role), indent=2) + "\n")
        (folder / "keepalived.conf").write_text(keepalived(d, role))
        for f in (ROOT / "src").iterdir():
            if f.is_file() and not f.name.startswith("."):
                shutil.copy2(f, folder / f.name)
        shutil.copy2(ROOT / "tools" / "install.sh", folder / "install.sh")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("site", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    render(tomllib.loads(args.site.read_text()), args.out)
    print("Elkészült:", args.out, "• nincs élesítés")
