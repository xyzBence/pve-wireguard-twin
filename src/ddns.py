#!/usr/bin/python3
"""Optional AI-generated updater. Existing DNS-only Cloudflare A record."""
import ipaddress
import json
from pathlib import Path
import re
import sys
import time
import urllib.request as web
from subprocess import check_output


def update(site, secret, write):
    for k in ("zone", "record"):
        if not re.fullmatch("[a-fA-F0-9]{32}", secret[k]):
            raise ValueError(k)
    addr = ipaddress.IPv4Address(check_output(
        ["curl", "-q", "-4fsS", "--max-time", "8", "https://api.ipify.org"],
        timeout=10).decode().strip())
    if not addr.is_global:
        raise ValueError("address")
    url = "https://api.cloudflare.com/client/v4/zones/{zone}/dns_records/{record}".format(**secret)

    class NoRedirect(web.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    def request(body=None):
        headers = {"Authorization": "Bearer " + secret["token"], "Content-Type": "application/json"}
        req = web.Request(url, headers=headers, data=body, method="PATCH" if body else "GET")
        with web.build_opener(NoRedirect).open(req, timeout=10) as result:
            res = json.load(result)
        if not res["success"]:
            raise ValueError("API")
        item = res["result"]
        if item["type"] != "A" or item["name"] != site["endpoint"] or item["proxied"]:
            raise ValueError("record")
        return item["content"]

    match = request() == str(addr)
    if not match and write:
        rows = json.loads(check_output(["ip", "-j", "-4", "addr", "show", "dev", site["interface"]]))
        if not any(i["local"] == site["vip"] for r in rows for i in r["addr_info"]):
            raise ValueError("no VIP")
        if request(json.dumps({"content": str(addr)}).encode()) != str(addr):
            raise ValueError("verification")
    print("MATCH" if match else ("UPDATED" if write else "CHANGE NEEDED"), flush=True)


if __name__ == "__main__":
    live = sys.argv[1:] == ["--live"]
    while True:
        try:
            update(json.loads(Path("/etc/twin.json").read_text())["site"],
                   json.loads(Path("/etc/twin-cloudflare.json").read_text()), live)
        except Exception as exc:
            print("DDNS failed:", type(exc).__name__, flush=True)
            sys.exit(1)
        if not live:
            break
        time.sleep(120)
