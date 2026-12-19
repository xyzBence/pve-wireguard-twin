"""Offline checks with synthetic data. Never touches Proxmox or the network."""
import copy
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch, Mock

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"src")]
import agent
import monitor
import render
import report
import sync
import ddns

SITE = tomllib.loads((BASE/"examples/site.toml").read_text())
OK = dict(name="alpha", ct="201", state="MASTER", vip=True, healthy=True,
          network=True, connectivity=True, keepalived="active", wg="active", ddns="off")
READY = dict(OK, name="beta", ct="203", state="STANDBY", vip=False, healthy=None, wg="inactive")
N = dict(primary=OK, backup=READY)
F = dict(primary=dict(READY, state="FAULT"), backup=OK)


class Twin(unittest.TestCase):
    def test_build(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)/"pair"
            render.render(SITE, out)
            for role in monitor.OTHER:
                c = (out/role/"keepalived.conf").read_text()
                self.assertIn("unicast_src_ip " + SITE[role]["ip"], c)
                self.assertIn(SITE[monitor.OTHER[role]]["ip"], c)
                self.assertEqual(c.count("notify_"), 4)
                self.assertEqual(c.count("WG_CONNECTIVITY"), 2)
                self.assertEqual(json.loads((out/role/"site.json").read_text())["role"], role)
            with self.assertRaises(FileExistsError):
                render.render(SITE, out)

    def test_invalid_sites(self):
        for key, value in [("vip", "10.44.8.10"), ("interface", "eth0; date"),
                           ("network", "10.0.0.0/8"), ("port", 0), ("external_unit", "../x")]:
            d = copy.deepcopy(SITE)
            d["site"][key] = value
            with self.assertRaises(ValueError):
                render.check(d)

    def test_classifier(self):
        self.assertEqual(monitor.classify(N), "OK")
        self.assertEqual(monitor.classify(F), "FAILOVER")
        self.assertEqual(monitor.classify(dict(primary=OK, backup=OK)), "SPLIT")
        self.assertEqual(monitor.classify(dict(primary=READY, backup=READY)), "DOWN")
        for field, value, code in [("healthy", False, "WG"), ("ddns", "failed", "DDNS")]:
            self.assertEqual(monitor.classify(dict(N, primary=dict(OK, **{field:value}))), code)

    def test_ownership_and_recovery(self):
        for role in monitor.OTHER:
            st = {}
            for now, data in [(0,F),(30,N),(60,F),(90,F),(120,F),(360,N),(390,N)]:
                monitor.transition(st, "vpn", monitor.classify(data), now, role, data)
            self.assertEqual(len(st["history"]), 2)
            self.assertEqual(st["history"][1]["elapsed"], 300)
            self.assertEqual(st["history"][0]["id"], st["history"][1]["id"])
            self.assertEqual(len(st.get("queue", [])), 2 if role=="backup" else 0)

    def test_isolated_no_duplicates(self):
        st = {}
        for sec in range(0, 181, 30):
            monitor.evaluate(st, "primary", dict(primary=dict(READY, connectivity=False),
                                                  backup={"state":"UNKNOWN"}), sec)
        self.assertFalse(st.get("queue"))

    def test_sync_error(self):
        st = {}
        with patch("monitor.sync_ok", side_effect=[False]*4+[True]*2):
            for i in range(6):
                monitor.evaluate(st, "backup", N, i*30)
        self.assertEqual([x["code"] for x in st["queue"]], ["SYNC", "SYNC_OK"])

    def test_state_file(self):
        with tempfile.TemporaryDirectory() as t, patch("monitor.STATE", Path(t)/"state"):
            monitor.save({"key":"value"})
            self.assertEqual(json.loads(monitor.STATE.read_text()), {"key":"value"})

    def test_mail(self):
        item = dict(code="TEST", start=10, at=20, node="alpha", id="TEST", mid="<test@example.org>",
                    data=dict(N, primary=dict(OK,name="<tag>")))
        msg = report.build(SITE["site"],item)
        self.assertTrue(msg.is_multipart())
        self.assertIn("&lt;tag&gt;",msg.get_body("html").get_content())
        with self.assertRaises(ValueError):
            report.send(SITE["site"],item)

    def test_peer_changes(self):
        c = (BASE/"examples/wg0.conf.example").read_bytes()
        new = c+b"\n[Peer]\nPublicKey = synthetic\nAllowedIPs = 10.77.9.4/32\n"
        self.assertEqual(agent.verify(c,new), 2)
        self.assertEqual(agent.verify(new,c), 1)
        for bad in [new+b"PostUp = bad\n", new.replace(b"51820", b"51821"),
                    new.replace(b".4/32",b".2/32"),new.split(b"[Peer]")[0]]:
            with self.assertRaises(ValueError):
                agent.verify(c,bad)

    def test_cooldown(self):
        with tempfile.TemporaryDirectory() as t, patch("agent.MARK",Path(t)/"f"), patch("agent.BLOCK",Path(t)/"b"), patch("agent.S",SITE["site"],create=True), patch("agent.IF","eth0",create=True), patch("agent.addresses",return_value={SITE["site"]["vip"]}), patch("agent.wireguard",return_value=False), patch("agent.ok"), patch("agent.time.monotonic",side_effect=[0,5,10,20,311]):
            self.assertEqual([agent.service() for _ in range(5)], [True,True,False,False,True])

    def test_dns_read_only(self):
        record = {"success":True,"result":{"name":"vpn.example.org","type":"A","content":"1.1.1.1","proxied":False}}
        opener = Mock()
        from io import BytesIO
        opener.open.return_value = BytesIO(json.dumps(record).encode())
        with patch("ddns.check_output",return_value=b"1.1.1.1"), patch("ddns.web.build_opener",return_value=opener):
            ddns.update(SITE["site"],dict(zone="a"*32,record="b"*32,token="test"),False)
        self.assertEqual(opener.open.call_count,1)

    def test_noop_sync(self):
        with tempfile.TemporaryFile() as lock, patch("sync.open",return_value=lock), patch("sync.read",return_value=b"a"*64) as read:
            sync.sync(dict(SITE,role="backup"),True)
            self.assertEqual(read.call_count,2)

    def test_wrong_direction(self):
        with self.assertRaises(ValueError):
            sync.sync(dict(SITE,role="primary"),True)


if __name__ == "__main__":
    unittest.main()
