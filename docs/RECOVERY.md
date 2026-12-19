# Mentés és szervercsere

## A. A jelenleg működő rendszer megőrzése

A korábbi telepítésben az `/opt/xyzbence-monitor` és a `/var/lib/xyzbence-monitor` könyvtárak, a `xyzbence-*.timer` egységek, valamint a vendégekben a `wg-ha-*.sh` és a `wg-validate.sh` fájlok szerepeltek. A csomag új programot és eltérő elérési utakat használ. Az eredeti állapot megőrzéséhez először a ténylegesen működő gépeket mentsd. A két rendszert ne futtasd egymás mellett.

| Szerep | Régi telepítés | Jelen repó |
|---|---|---|
| Gazdagép moduljai | `/opt/xyzbence-monitor/*.py` | `/opt/twin/*.py` |
| Tartós eseményadatok | `/var/lib/xyzbence-monitor` | `/var/lib/twin` |
| Keepalived | `/etc/keepalived/keepalived.conf` | Azonos hely, új tartalom |
| Szerepváltás | `wg-ha-role.sh` | `twin-agent role` |
| Hálózat, WG, várakozás | `wg-ha-network.sh`, `wg-ha-service.sh`, `wg-ha-check.sh` | `twin-agent network / wireguard / service` |
| LAN-próba | `wg-ha-connectivity.sh` | `twin-agent connectivity` |
| Fogadó oldali ellenőrzés | `wg-validate.sh` | `twin-agent apply` |
| Szinkron | `wg-sync.py` | `/opt/twin/sync.py` |
| DDNS | Helyi egyedi program | `external` módban az eredeti is használható |

### Hostok

1. A repót külön kicsomagolt mappából használd. A privát mentési szkriptet olvasd át. GnuPG és terminál kell, a jelszót ne add argumentumként.
2. Futtasd a `bash tools/private-backup.sh SAJÁT_CT_AZONOSÍTÓ` parancsot külön-külön mindkét hoston, a helyi CT számával. A szkript kizárólag az ott létező ismert útvonalakat gyűjti. A saját egyedi cronokat, SSH-hozzáférést, külső környezeti fájlokat, routert, host hálózati beállításokat, tárolókat és teljes klaszter-adatbázist nem archiválja.
3. Ha a tar szerint egy állomány olvasás közben megváltozott, próbáld újra nyugodt időszakban. A szkript csak sikeres visszaolvasás után nevezi el a kész eredményt.
4. A két titkosított fájlt másold át egy külön tárolóra. Őrizd meg a hozzáférést a szerverektől függetlenül. Jelszó nélkül a mentés nem használható.

### Konténerek

Mindkét Proxmox hoston nézd meg a `pvesm status --content backup` kimenetet és a helyet. A példa csak olyan `local` tárra vonatkozik, amely elérhető, elegendő szabad hellyel és backup tartalomtípussal rendelkezik. Ha külön titkosított backupcélt használsz, annak saját azonosítóját válaszd. A Proxmox-felületen ugyanígy használható a CT → Backup → Backup now.

```bash
# A hoston. A megfelelő CT száma kell.
vzdump 201 --mode snapshot --storage local --compress zstd --remove 0
```

```bash
# B hoston, külön körben
vzdump 203 --mode snapshot --storage local --compress zstd --remove 0
```

A snapshot támogatása tárolófüggő. Ha nincs ilyen támogatás, használj előre megtervezett karbantartási ablakot. A naplóban ellenőrizd a kihagyott mountpontokat. Bind mount vagy külső szolgáltatás adatait külön mentsd. Az egyszerű tar.zst tömörítés nem titkosítás. Ezekben az archívumokban VPN-kulcsok, hitelesítők és kliensprofilok lehetnek.

**Ellenőrzés fájlalapú zstd mentésnél**, a naplóban megadott pontos útvonallal

```bash
f='/var/lib/vz/dump/A-PONTOS-FAJLNEV.tar.zst'
zstd -t "$f" && sha256sum "$f"
```

Privát, titkosított tárolón őrizd a két CT-mentést és az ellenőrzőösszegeket. Másolat után céloldalon is számold ki a kivonatot. Ha a tár nincs titkosítva, export előtt titkosíts egy külön fájlba, majd próbaolvasással ellenőrizd. Ne adj fel semmit a GitHubra vagy nyilvános letöltőoldalra. A régi, visszavont profilokat tartalmazó mentést kezeld különösen érzékenyen.

### A gépeken kívül

- A routeren a DHCP-kiosztás, a foglalások, a WAN- és az UDP-továbbítási szabályok.
- DNS-zóna, rekord neve és típusa, frissítő szolgáltatás neve. A tokent külön titokkezelőben őrizd.
- A CT- és hostcímek, netmaszk, VLAN, bridge és tárolónevek. A régi MAC-címhez kötött szabályokat jegyezd fel.
- A kliensprofilok titkosított másolata. Ha kliensoldalon keletkeztek, a szerver mentése nem tartalmazza a kliens privát kulcsát.
- Az aktuálisan érvényes és visszavont peerek külön, dátumozott jegyzéke. Csak azonosítók kellenek.
- A levelezés helyreállító kódjai, a mentési tároló hozzáférése, a GPG-jelszó és az adminisztrátori helyreállítás eszközei.

## B. Visszaállítás új hardverre

**Elsőként állítsd helyre az adminisztrációs hozzáférést és a hálózatot.** Az eredeti két gép maradjon lekapcsolva vagy külön VLAN-ban. A próba első fázisában az új rendszernek ne legyen útja az éles VIP-re, a valódi DDNS-frissítőhöz vagy a levelezéshez. Ugyanaz a WireGuard szerverazonosság két eltérő helyen egyidejűleg hibás és veszélyes működést okozhat.

1. Telepíts Proxmoxot az új gépekre. A régi `/etc/pve` teljes tartalmát ne másold rá a működő új klaszterre. Az új tárolók, bridge-ek és node-nevek szerint rendezd a környezetet.
2. Állítsd helyre a két LXC-t külön gépekre. A Proxmox Restore párbeszédében válassz szabad ID-t, megfelelő tárolót és ellenőrizd a privilegizáltságot. Kapcsold ki az automatikus indítást a felülvizsgálatig. Tilos élő CT-t felülírni ellenőrizetlenül.
3. Indítás előtt ellenőrizd az IP-, gateway-, MAC-, VLAN- és bridge-mezőket. Az első indítás izolált hálózaton történjen. Ha a régi ID vagy node-név eltér, a monitorban lévő hivatkozásokat is át kell vezetni. Az új csomaghoz generálj új TOML-ból.
4. A titkosított hostarchívumot kizárólag ideiglenes, root által olvasható könyvtárba bontsd. Csak a saját, megbízható archívumoddal dolgozz.

```bash
umask 077
stage=$(mktemp -d /root/twin-restore.XXXXXXXX)
archive='/root/A-PONTOS-MENTES.tar.gpg'
gpg --decrypt "$archive" | tar -tf -
```

Ha a tartalom helyes, ugyanabban a shellben

```bash
set -o pipefail
gpg --decrypt "$archive" | tar -xf - -C "$stage" --no-same-owner
printf '%s\n' "$stage"
```

5. Válassz **eredeti visszaállítást** vagy **újratelepítést**. Eredeti változatnál a mentett monitor és egységek, a visszaállított CT-k és a régi helyi DDNS tartoznak össze. Új változatnál a CT-ket először állítsd önálló, ellenőrzött VPN-állapotba, a régi szerepkezelést állítsd le és privát helyen archiváld. Az új telepítőt csak az ütközések tisztázása után használd. A régi monitorállapot JSON-fájlját ne importáld másik sémába.
6. Az SSH-kulcsokat mindkét irányban hitelesen ellenőrizd. Új gépre a hostkulcs változása normális lehet, de mindig hasonlítsd össze helyi konzollal. Ne válaszd az összes ismert host törlését.
7. Ellenőrizd, hogy a kliensvisszavonások naprakészek. Használj friss, ismert tesztprofilt. A régi üzenetsor, időzítők és elavult e-mail-riasztások ne induljanak el ellenőrizetlenül.
8. Az elsődleges oldalt aktiváld, utána a tartalékot. Ellenőrizd a VIP-t és az útvonalakat. Csak a régi környezet biztos leválasztása után csatlakozz az éles LAN-ra.
9. Ellenőrizd a DNS-t és a routert. Végezz valódi mobilhálózati próbát. Csak ekkor engedélyezd a levelezést és az egyirányú szinkront a hiteles, ellenőrzött forrásból.
10. Jegyezd fel a próba időpontját, a mentés verzióját, az új címtervet, az átállási időt és az elfogadási eredményeket. Készíts új mentést.

**Késznek akkor tekintsd**, ha egy korábbi engedélyezett kliens új profil nélkül csatlakozik, a visszavont kliens nem csatlakozik, pontosan egy gép viszi a VIP-t, és az átváltás mindkét irányban működik. Ha szerverkulcsot kellett cserélni, a kliensoldali nyilvános kulcsot is frissíteni kell.

