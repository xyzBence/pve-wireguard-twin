#!/usr/bin/python3
"""AI-generated two-node collector. Local mode never contacts the other host."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from email.utils import make_msgid
import fcntl
import json
import os
from pathlib import Path
import subprocess as sp
import time
import uuid

from report import send

STATE = Path("/var/lib/twin/state.json")
OTHER = {"primary": "backup", "backup": "primary"}


def cmd(*args, timeout=10):
    return sp.run(args, check=True, capture_output=True, timeout=timeout, text=True).stdout.strip()


def collect(d, role):
    node = d[role]
    result = dict(name=node["node"], ct=str(node["ct"]), state="UNKNOWN")
    try:
        if role != d["role"]:
            raw = cmd("ssh", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oConnectTimeout=4",
                      "root@" + node["host"], "/usr/bin/python3 /opt/twin/monitor.py --local", timeout=22)
            peer = json.loads(raw)
            if peer["name"] == node["node"] and peer["ct"] == result["ct"]:
                return peer
            return result
        if os.uname().nodename.split(".")[0] != node["node"]:
            raise ValueError("node")
        mem = {r.split(":")[0]: int(r.split()[1]) for r in Path("/proc/meminfo").read_text().splitlines()}
        result.update(load=str(round(os.getloadavg()[0], 2)),
                      memory=f'{100*(1-mem["MemAvailable"]/mem["MemTotal"]):.1f} %',
                      uptime=f'{int(float(Path("/proc/uptime").read_text().split()[0]))//60} perc')
        if cmd("pct", "status", result["ct"]) == "status: stopped":
            result.update(state="OFFLINE", vip=False)
        else:
            row = json.loads(cmd("pct", "exec", result["ct"], "--", "/usr/local/sbin/twin-agent", "status",
                                 timeout=12))
            ready = row["keepalived"] == "active" and row["network"] and row["connectivity"]
            standby = (ready and row["wg"] == "inactive" and
                       row["ddns"] in ("off", "inactive") and not row["blocked"])
            row["state"] = "MASTER" if row["vip"] else ("STANDBY" if standby else "FAULT")
            result.update(row)
    except (OSError, sp.SubprocessError, KeyError, ValueError, TypeError):
        pass
    return result


def classify(data):
    active = [k for k in OTHER if data[k].get("vip")]
    if len(active) > 1:
        return "SPLIT"
    if not active:
        return "UNKNOWN" if any(v["state"] == "UNKNOWN" for v in data.values()) else "DOWN"
    key = active[0]
    row = data[key]
    if not (row["healthy"] and row["network"] and row["connectivity"] and row["keepalived"] == "active"):
        return "WG"
    if row["ddns"] not in ("active", "off"):
        return "DDNS"
    if key == "backup":
        return "FAILOVER"
    if data["backup"]["state"] == "UNKNOWN":
        return "UNKNOWN"
    return "OK" if data["backup"]["state"] == "STANDBY" else "BACKUP"


def transition(state, channel, code, now, role, data, needed=2):
    normal = "SYNC_OK" if channel == "sync" else "OK"
    part = state.setdefault(channel, {"code": normal})
    if code == part["code"]:
        part.pop("candidate", None)
        return
    if part.get("candidate") != code or not 0 <= now-part.get("last", 0) <= 120:
        part.update(candidate=code, count=0, start=now)
    part.update(last=now, count=part["count"]+1)
    if part["count"] < needed:
        return
    if part["code"] == normal:
        part.update(since=part["start"], id="WG-" + uuid.uuid4().hex[:10].upper())
    if code != normal:
        owner = "backup" if channel == "sync" or code == "FAILOVER" else "primary"
        if data[OTHER[role]]["state"] == "UNKNOWN":
            owner = role
        part["owner"] = owner
    item = dict(code=code, start=part["start"], at=now, id=part["id"],
                node=data[role]["name"], mid=make_msgid(domain="twin.invalid"))
    if code == normal:
        item["elapsed"] = max(0, item["start"] - part["since"])
    part["code"] = code
    part.pop("candidate", None)
    state["history"] = (state.get("history", []) + [item])[-100:]
    if role == part["owner"]:
        state.setdefault("queue", []).append(dict(item, data=data))
    print("EVENT", channel, code, part["id"], "owner", part["owner"])


def sync_ok():
    try:
        props = cmd("systemctl", "show", "twin-sync.service", "-p", "Result",
                    "-p", "ExecMainStartTimestampMonotonic", "-p", "ActiveState")
        p = dict(line.split("=", 1) for line in props.splitlines())
        if p["ActiveState"] == "activating":
            return None
        stamp = int(p["ExecMainStartTimestampMonotonic"])
        return (cmd("systemctl", "is-active", "twin-sync.timer") == "active" and
                p["Result"] == "success" and stamp > 0 and 0 <= time.monotonic()-stamp/1e6 < 240)
    except (OSError, KeyError, ValueError, sp.SubprocessError):
        return False


def save(state):
    tmp = STATE.with_suffix(".tmp")
    with tmp.open("w") as out:
        json.dump(state, out)
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(STATE)


def evaluate(st, role, data, now):
    event = classify(data)
    local = data[role]
    if local.get("connectivity") is False and data[OTHER[role]]["state"] == "UNKNOWN":
        st.get("vpn", {}).pop("candidate", None)
        print("ISOLATED: suppressed")
        return
    transition(st, "vpn", event, now, role, data, 3 if event == "UNKNOWN" else 2)
    if role == "backup" and event == "OK":
        status = sync_ok()
        if status is not None:
            transition(st, "sync", "SYNC_OK" if status else "SYNC", now, role, data, 2 if status else 3)
    else:
        st.get("sync", {}).pop("candidate", None)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    for flag in ("local", "live", "test-mail"):
        group.add_argument("--"+flag, action="store_true")
    args = parser.parse_args()
    d = json.loads(Path("/opt/twin/site.json").read_text())
    role, site = d["role"], d["site"]
    if args.local:
        print(json.dumps(collect(d, role)))
        return
    with open("/run/twin-monitor.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with ThreadPoolExecutor(2) as pool:
            jobs = {k: pool.submit(collect, d, k) for k in OTHER}
            data = {k: v.result() for k, v in jobs.items()}
        now = int(time.time())
        print(classify(data), json.dumps(data))
        if args.test_mail:
            send(site, dict(code="TEST", node=d[role]["node"], data=data, id="TEST",
                            at=now, start=now, mid=make_msgid(domain="twin.invalid")))
            return
        if not args.live:
            return
        st = json.loads(STATE.read_text()) if STATE.exists() else {}
        evaluate(st, role, data, now)
        if not site["mail"]:
            st["queue"] = []
        save(st)
        if st.get("queue"):
            item = st["queue"][0]
            if now >= item.get("retry", 0):
                try:
                    send(site, item)
                except (OSError, ValueError, sp.SubprocessError) as err:
                    item["tries"] = item.get("tries", 0)+1
                    item["retry"] = now+min(3600, 60*2**min(6, item["tries"]-1))
                    print("MAIL ERROR", type(err).__name__)
                else:
                    print("EMAIL SENT", item["id"])
                    st["queue"].pop(0)
                save(st)


if __name__ == "__main__":
    os.umask(0o077)
    main()
