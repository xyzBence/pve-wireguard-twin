# Ellenőrzési jegyzőkönyv · v0.1.0

## Mit próbált ki a rendszer gazdája?

A korábbi, két fizikai Proxmox-gépen üzemelő saját megoldásban az elsődleges szolgáltatás leállítása után a tartalék megkapta a virtuális címet, elindította a VPN-t és a DNS-frissítőt. A naplóban a WireGuard-hibát követő 300 másodperces zárolás után visszaváltás látszott. A felhasználó kábelbontáskor is elérte a belső routert. Először az elszigetelt gép késve is küldött egy plusz levélpárt. A módosítást követő újabb próbán a felhasználó szerint ez megszűnt.

A beszélgetésben egyes forrásfájlok csak részletekben szerepeltek. A kiadás saját implementációt tartalmaz. A korábbi mérésekből erre a verzióra nem következik kiesési idő vagy kézbesítési garancia.

## Mit ellenőriztünk a kiadás készítésekor?

Python 3.12 alatt 13 automatikus teszt sikeresen lefutott. A tesztkészlet az alábbi területeket vizsgálja.

| Terület | Ellenőrzés |
|---|---|
| Generálás | Két szerepkör előállítása és hibás bemenetek elutasítása |
| Monitor | Eseménybesorolás, értesítő gép, helyreállás, izoláció és állapotfájl |
| Szinkron | Hiba és helyreállás, azonos fájlok, hibás irány, engedélyezett peer-módosítás |
| Kiegészítők | Levél összeállítása, várakozási idő és DNS-próba szimulált adatokkal |

Az ellenőrzéshez a kicsomagolt projekt gyökerében futtasd a következőket. A kimeneti könyvtárnak újnak kell lennie.

```bash
sha256sum -c SHA256SUMS
python3 -m unittest discover -s tests -v
python3 render.py examples/site.toml out-test
bash -n tools/install.sh
bash -n tools/private-backup.sh
systemd-analyze verify src/twin-*
```

A tesztek után az OK sor a döntő. Az ISOLATED és EVENT sorok szimulált állapotokat jelölnek. A systemd-ellenőrzés az egységek statikus vizsgálata. A tesztek nem telepítenek Proxmoxot, nem módosítanak DNS-rekordot és nem küldenek valódi levelet.

## Az új kiadás élesítésének feltételei

Külön laborban ellenőrizd a jogosultságokat, az SSH-t, a Keepalived saját konfigurációtesztjét, a tűzfalat és a kétirányú VRRP-forgalmat. Teszteld a mobilnetes elérést, a tényleges SMTP-kézbesítést, a DNS-változást, a szinkron hibáját és helyreállását. Külön próba a két host újraindítása és a visszaállítás másik hardveren. A [munkalap](WORKSHEET.md) tartalmazza a mérési mezőket. Ezek az éles próbák a csomag készítésekor nem futottak le.
