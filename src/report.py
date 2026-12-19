"""AI-generated responsive HTML / plain-text incident mail."""
from datetime import datetime
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import format_datetime, make_msgid
from html import escape
import subprocess
from zoneinfo import ZoneInfo

LABELS = {
    "OK": "Normál működés", "FAILOVER": "A tartalék átvette a VPN-t",
    "BACKUP": "A tartalék nem áll készen", "UNKNOWN": "Hiányos állapotinformáció",
    "SPLIT": "Mindkét gépen látszik a virtuális IP", "DOWN": "Nem látható aktív virtuális IP",
    "WG": "A VPN ellenőrzése hibát jelez", "DDNS": "A DNS-frissítő szolgáltatás áll",
    "SYNC": "A profilszinkron hibás vagy késik", "SYNC_OK": "A profilszinkron helyreállt",
    "TEST": "Tesztértesítés"
}
ACTIONS = {
    "SPLIT": "Ellenőrizd a két gépen az IP-címeket és a VRRP-forgalmat. Ne indíts új példányt.",
    "FAILOVER": "Vizsgáld meg az elsődleges gépet. Mobilhálózatról teszteld a belső elérést.",
    "BACKUP": "A következő kiesés előtt állítsd helyre a tartalék gépet.",
    "UNKNOWN": "Ellenőrizd a hálózatot és a gépek közötti SSH-kapcsolatot.",
    "SYNC": "Ellenőrizd a twin-sync naplóját. Visszavonás után ellenőrizd mindkét peerlistát.",
    "DDNS": "Ellenőrizd az A rekordot és a frissítő szolgáltatás naplóját.",
    "WG": "Vizsgáld meg a wg0 interfészt, az átjárót és a szolgáltatások állapotát.",
    "DOWN": "Helyi konzolról ellenőrizd a Keepalived és a hálózat állapotát."
}


def build(s, item):
    code = item["code"]
    title = LABELS[code]
    color = ("#057452" if code in ("OK", "SYNC_OK") else "#b42318" if code in
             ("SPLIT", "DOWN", "WG") else "#225dc1" if code == "TEST" else "#a84a09")
    zone = ZoneInfo(s["timezone"])
    def stamp(n):
        return datetime.fromtimestamp(n, zone).strftime("%Y.%m.%d. %H:%M:%S %Z")
    info = {"Észlelés": stamp(item["start"]), "Megerősítés": stamp(item["at"]),
            "Küldő": item["node"], "Azonosító": item["id"],
            "Végpont": f'{s["endpoint"]}:{s["port"]}', "Virtuális IP": s["vip"]}
    if "elapsed" in item:
        h, rest = divmod(item["elapsed"], 3600)
        info["Észlelt esemény hossza"] = f"{h} óra {rest//60} perc {rest%60} mp"
    sections = {"Esemény": info}
    for key, label in (("primary", "Elsődleges"), ("backup", "Tartalék")):
        row = item["data"][key]
        sections[label] = {k: row.get(v, "–") for k, v in [
            ("Gép", "name"), ("Konténer", "ct"), ("Állapot", "state"),
            ("Keepalived", "keepalived"), ("WireGuard", "wg"), ("DDNS", "ddns"),
            ("Virtuális IP", "vip"), ("LAN elérhető", "connectivity"),
            ("WG ellenőrzés", "healthy"), ("Terhelés · 1 perc", "load"),
            ("Memória", "memory"), ("Üzemidő", "uptime")]}
    text = [title]
    cards = []
    for label, rows in sections.items():
        text.append(label)
        lines = []
        for name, val in rows.items():
            val = {True: "igen", False: "nem", None: "–"}.get(val, str(val))
            text.append(f"{name}: {val}")
            lines.append(f'<tr><td style="padding:7px 0;color:#52637b">{escape(name)}</td>'
                         f'<td align="right" style="overflow-wrap:anywhere">{escape(val)}</td></tr>')
        cards.append(f'<h3 style="color:{color}">{label}</h3><table width="100%" '
                     f'style="font-size:14px;border-bottom:1px solid #d0dbe4">{"".join(lines)}</table>')
    action = ACTIONS.get(code, "Nincs szükség azonnali beavatkozásra.")
    body = f"""<!doctype html><html lang="hu"><meta charset="utf-8">
<body style="margin:0;background:#eef3f8;font:16px Arial;color:#132641">
<div style="max-width:620px;margin:auto;background:white">
<div style="background:#10243e;color:#73e0c3;padding:22px;letter-spacing:2px">TWIN / WIREGUARD</div>
<div style="border-top:5px solid {color};padding:22px">
<h2 style="margin:0">{title}</h2>{''.join(cards)}
<p style="padding:14px;background:#eff6fc;line-height:1.55">{action}</p>
<small>Automatikus jelentés · {escape(item["id"])}</small></div></div></body></html>"""
    msg = EmailMessage(policy=SMTP)
    msg["From"] = "WireGuard Twin <" + s["sender"] + ">"
    msg["To"] = s["recipient"]
    msg["Subject"] = f'[Twin] {title} · {item["id"]}'
    msg["Date"] = format_datetime(datetime.now(zone))
    msg["Message-ID"] = item["mid"]
    msg.set_content("\n".join(text + [action]))
    msg.add_alternative(body, subtype="html")
    return msg


def send(s, item):
    if not s["mail"]:
        raise ValueError("mail disabled")
    subprocess.run(["/usr/bin/msmtp", "-a", "default", "--", s["recipient"]],
                   input=build(s, item).as_bytes(), check=True, timeout=30, capture_output=True)
