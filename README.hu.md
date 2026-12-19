# PVE WireGuard Twin

**Egy VPN-cím, két Proxmox-gép.** Ha az elsődleges gép kiesik, egy másik gépen futó Debian LXC átveheti ugyanazt a virtuális IP-címet. A telefon és a laptop profiljában ugyanaz a szervernév, UDP-port és szerver-nyilvánoskulcs marad.

**Verzió** 0.1.0 · **Nyelv** magyar · **Környezet** Proxmox VE, Debian LXC, Python 3.11+, systemd · **Állapot** laborban ellenőrizendő kiadás

> **AI által létrehozott kód és dokumentáció.** A csomagot OpenAI ChatGPT / Codex készítette egy kétgépes otthoni rendszer építése során összegyűlt leírásokból és teszteredményekből. Az eredeti telepítésen igazolt viselkedés és a jelenlegi programkód ellenőrzése külön szerepel a [tesztjegyzőkönyvben](docs/TESTS.md). A kiadás általánosított újraépítés. A saját eszközeiden elsőként elkülönített próbát végezz.

[Indulás](#start) · [Topológia](#topo) · [Gépbeállítások](#site) · [Telepítés](#install) · [Átváltás](#switch) · [E-mail](#mail) · [Mentés](#backup) · [Hibakeresés](#debug) · [AI-nak átadható utasítás](AGENTS.md)

## Mit kapsz?

| Funkció | Mit végez a program? | Hogyan bizonyítható? |
|---|---|---|
| Virtuális IP, VIP | A Keepalived egy címet mozgat két már futó konténer között | A cím csak az egyik `eth0` interfészen látható |
| VPN | A MASTER elindítja a `wg-quick@wg0` egységet | Friss kézfogás és egy belső weboldal elérése mobilhálózatról |
| Szolgáltatáshiba | A tartós helyi hibára a gép ideiglenesen visszalép | A másik gép átveszi a VIP-t, a hibás gép naplójában 300 s jelenik meg |
| Kapcsolatvesztés | Külön vizsgálja az átjárót és egy másik stabil LAN-eszközt | A két cél közül legalább egy válaszol |
| DDNS | Saját meglévő szolgáltatás, mellékelt Cloudflare-frissítő vagy kikapcsolt mód | Az A rekord egyezik az aktuális nyilvános IPv4-címmel |
| Szinkron | A tartalék összeveti a két `wg0.conf` fájlt, eltérésnél ellenőrzött másolatot készít | `IDENTICAL` vagy `UPDATED`, külön hibajelzés késésnél |
| Értesítés | Magyar időbélyeg, szerepkör, hibák, helyreállás, üzemidő, egyszerű szöveg és HTML | Ellenőrzött próbaüzenet, majd egy valódi átváltás és visszaállás |
| Költözés | Paraméterfájl, generátor, helyi mentőszkript és visszaállítási sorrend | Elkülönített visszaállítási próba az eredeti gépek nélkül |

A projekt a VPN-belépési pontot védi. Ha a játékszerver csak az elsődleges gépen fut és az a gép leáll, a VPN-en továbbra is elérhető lehet a router, a játékszerver viszont leáll. Teszteléskor ezért olyan belső célt válassz, amely a kieső géptől független.

<a id="start"></a>
## 1. Válassz útvonalat

**Működő rendszert szeretnél későbbre elmenteni?** Menj közvetlenül a [mentési részhez](#backup). A korábban kézzel készült telepítésre ne futtasd rá vakon az új telepítőt. A csomag nem tudja kitalálni a meglévő szerver titkos kulcsát vagy a DDNS-tokenedet. A letöltött ZIP önmagában csak az újraépítéshez szükséges programot és tudást őrzi meg.

**Két előkészített konténered van?** Nézd meg az alábbi gyors utat. A címeket a saját hálózatodra kell átírni. A telepítő két üzemmódja az ellenőrzés és az előkészítés. A szolgáltatások elindítása külön művelet, így nem indulhat véletlenül második VPN egy fájl másolásától.

**Nulláról indulsz?** Először készíts egy önálló, kívülről is működő WireGuard-kiszolgálót. A [kezdő útmutató](docs/BASELINE.md) mutatja a csomagok, címek, NAT és kulcsok sorrendjét. Utána térj vissza ide.

**AI-val telepítesz?** Add át a teljes forrásmappát, a [segédutasítást](AGENTS.md) és a [kitöltött munkalap titokmentes másolatát](docs/WORKSHEET.md). A segítő egyszerre egy ellenőrzött lépést adjon. A legtöbb bajt az okozza, hogy a helyes parancsot a másik gépen vagy a konténerben futtatják.

### Gyors próba élő szerver nélkül

Egy Linux-gépen csomagold ki a ZIP-et, és nyiss terminált a `render.py` mellett. A bemutató kizárólag mintafájlokat használ. Python 3.11 vagy újabb és a Europe/Budapest időzóna adatai szükségesek. A program nem kér pip-csomagokat.

```bash
python3 --version
python3 -m unittest discover -s tests -v
python3 render.py examples/site.toml out
diff -u out/primary/keepalived.conf out/backup/keepalived.conf
```

A tesztek végén `OK`, a generátor után két könyvtár várható. A `diff` 1-es visszatérési kódja itt normális, a forráscímek, a partnerek, a prioritások és a routerazonosítók eltérnek. Az `out` új könyvtár legyen. Meglévő cél esetén válassz új nevet, például `out-02`.

### Gyors áttekintés előkészített rendszerhez

1. Készíts külön mentést, és lépj be közvetlenül mindkét Proxmox-gép konzoljára.
2. Válassz két külön CT-címet és egy közös címet. Ellenőrizd az ütközéseket és a DHCP-t.
3. Ellenőrizd a VPN-t az elsődlegesen, a tartalékon állítsd le az önálló WG-t. Azonos legyen a szerverazonosság és a peerlista.
4. Állítsd be a kétirányú, ellenőrzött host SSH-kapcsolatot. Másold az `examples/site.toml` fájlt a repón kívülre, és írd át.
5. Generálj egyszer. A primary mappát csak az elsődleges, a backup mappát csak a tartalék hoston futtasd.
6. Mindkét gépen ellenőrzés, majd `--stage`. Az elsődleges kapja meg először a működő Keepalived konfigurációt.
7. Ha a VIP egyetlen gépen van, indulhat a tartalék. Ellenőrzés után állítsd át a router belső célcímét.
8. Állítsd be a monitort, a szinkront és az automatikus indulást. Végezz szabályozott tesztet, végül új mentést.

<a id="topo"></a>
## 2. Hogyan jut el egy csomag a telefonról a LAN-ig?

```mermaid
flowchart TD
    C["Telefon vagy laptop"] -->|"vpn.example.org UDP 51820"| R["Router"]
    D["DNS A rekord"] -.-> C
    R -->|"porttovábbítás"| V["VIP · 10.44.8.22"]
    V -->|"normál eset"| A["alpha · CT 201 · .20"]
    V -.->|"átvételkor"| B["beta · CT 203 · .21"]
    A <-->|"VRRP · IP 112"| B
    A --> L["Helyi hálózat"]
    B --> L
    H["beta host"] -->|"SSH pull"| P["alpha host"]
    H -->|"pct"| B
    P -->|"pct"| A
```

A router egyszer továbbítja a nyilvános UDP-portot a VIP-re. A VIP olyan cím, amelyet az aktív konténer vesz fel a saját LAN-címe mellé. Amikor a másik konténer kapja meg a VIP-t, a routerbeállítás változatlan marad. A kliens az állandó DNS-nevet használja. A tartalék szervernek ugyanazzal a WireGuard-kulccsal kell bizonyítania a szerverazonosságot.

A két gép nem másolja át az aktív WireGuard-munkameneteket, NAT-kapcsolatokat vagy TCP-állapotot. Új kézfogásra lehet szükség. Előfordulhat, hogy a böngészőben nem érzel kiesést, egy hosszú fájlátvitel mégis megszakad. A garantált nulla másodperces átállás nem cél.

### A négy eltérő címfajta

| Cím | Példa | Hol állítod be? |
|---|---|---|
| Proxmox kezelőcímek | `10.44.8.10` és `10.44.8.11` | Fizikai hostok hálózata |
| CT saját címei | `10.44.8.20/24` és `10.44.8.21/24` | Proxmox → CT → Network → eth0 |
| Lebegő cím | `10.44.8.22/32` | Keepalived. Ne vedd fel egyik CT állandó címeként sem |
| VPN belső címe | `10.77.9.1/24` | Mindkét CT-ben a `wg0.conf` Interface szakasza |

A publikus cím egy ötödik, külső adat. Nem azonos egyik magáncímmel sem. A külső eléréshez nyilvánosan elérhető IPv4, a megfelelő NAT-szabály és az útvonalon engedélyezett UDP kell. Szolgáltatói CGNAT esetén a DDNS önmagában nem biztosít kívülről kezdeményezhető kapcsolatot.

## 3. Milyen környezet kell?

- Két, külön fizikai gépen futó Proxmox VE host, mindkettőn helyi, indulásra kész Debian LXC. A szerepek egyértelműek, a hostnevek különböznek. A kézikönyv a mintában `alpha` és `beta` neveket használja.
- Ugyanaz a LAN vagy VLAN, közvetlen unicast VRRP a két CT-cím között. Az IP-protokoll száma **112**. Ez nem TCP vagy UDP portszám. A WAN felől nincs szükség VRRP-re.
- A CT-kben `systemd`, elérhető WireGuard kernelmodul, hálózatkezelési és csomagküldési jogosultság. A saját hálózati névtérben kell működnie az IP-cím hozzáadásának, a pingnek és a WG interfész létrehozásának.
- A minta egy IPv4-es, kliensenként külön hostútvonalat használó otthoni VPN. IPv6 /128 peerbejegyzések megmaradhatnak, de az ellenőrzés, a lebegő cím és a DDNS IPv4-re készült. Telephelyek közötti hálózati prefixekhez külön útvonal- és validációs terv kell.
- Két helyi célpont, amely rendszeresen válaszol ICMP-re. Javasolt az átjáró és egy menedzselhető switch. Egy ritkán bekapcsolt laptop rossz választás.
- A felügyelethez mindkét hostról jelszómentes, ellenőrzött SSH a másikra. A mellékelt megoldás két kölcsönösen megbízható adminisztrációs gépet feltételez. Az egyik root kompromittálása a másikra is hatással lehet.
- A VPN-hez külön gépenkénti kliensprofil. Azonos privát klienskulcs egyidejű használata több eszközön nem része ennek a felállásnak.

### Quorum és hidegindítás

A VPN szerepköréről a két konténerben futó Keepalived dönt. A Proxmox-klaszter szavazási szabályait ettől függetlenül a Corosync kezeli. Két egyenlő szavazatú gépnél, külső szavazó nélkül az egyik gép kiesésével a másik elveszítheti a quorumot. A már futó CT átveheti a szolgáltatást, de az egyedül induló hoston az új CT-indítás elakadhat. A `pct set … --onboot 1` ezt nem írja felül.

A csomag nem módosít szavazatszámot, nem hoz létre automatikus quorum-kényszerítést, és nem konfigurál Proxmox HA-erőforrást. Ha mindkét gép egyszerre indul áramkimaradás után, ellenőrizd külön a quorumot, a két CT állapotát és a VIP-t. Ha az egyik host kiesése mellett is garantált hidegindítás kell, külön tervezz független szavazót és megfelelő leválasztást.

### Hálózati szakadás és kettős MASTER

Az átjáró és a switch pingelése sok egyszerű kábelszakadást felismer. Ha csak a két CT közötti VRRP tiltott, miközben mindkettő látja az átjárót, mindkettő elsődlegessé válhat. A mérés ezt észlelheti, de a cím ütközését fizikailag nem akadályozza meg. A VRRP-forgalmat csak a kijelölt két cím között engedélyezd, megbízható LAN-on. A helyreállítási eljárás a 15. részben található.

<a id="site"></a>
## 4. A saját telepítési adatlapod

A mintában a teljes LAN `10.44.8.0/24`, a DHCP-tartomány például `.100–.199`. A gépek és a VIP ezen kívül vannak. Ha a routered tartománya ettől eltér, először a helyi címtervet rendezd. A VIP-t ne kösd fixen az egyik MAC-címhez.

**Elsődleges host, root shell, a kicsomagolt repóban**

```bash
umask 077
cp -n examples/site.toml /root/twin.toml
nano /root/twin.toml
```

| Mező | Mit írj ide? | Hibás döntés jele |
|---|---|---|
| `network` | A LAN hálózati címe és maszkja | A címek kívül esnek a hálózaton |
| `vip` | Egy szabad, DHCP-ből kizárt IPv4 | Felváltva több MAC válaszol |
| `gateway` és `switch` | Két külön, mindkét CT felől pingelhető cím | Mindkét CT FAULT állapotban marad |
| `vrid` | Ezen a szegmensen más VRRP-csoport által nem használt szám | Idegen hirdetések a naplóban |
| `interface` | A CT-n belüli LAN-interfész, rendszerint `eth0` | `vmbr0` vagy `eth0@if…` került bele |
| `vpn` | A szerver WG-címe prefixszel | A hálózati címet írtad be a szervercím helyett |
| `port` | A WG listen port és ebben a mintában a külső port | A két CT-ben eltérő portok |
| `endpoint` | Csupasz DNS-név, port és protokoll nélkül | `https://` vagy `:51820` szerepel benne |
| `timezone` | A levélben kért zóna, például `Europe/Budapest` | A gépen nincs telepítve a tzdata |
| `ddns` | `off`, `external` vagy `cloudflare` | Két külön időzítő egyszerre frissíti a rekordot |
| `external_unit` | A már létező és tartósan futó systemd szolgáltatás teljes neve | Rövid oneshot egység azonnal inaktív lesz |
| `mail` | `false` az első próbán, `true` működő msmtp esetén | Kikapcsolt módban csak helyi napló készül |
| `sender` és `recipient` | Valódi címek csak a privát fájlban | A két host eltérő címzettnek küld |
| `node` | `hostname -s` eredménye az adott hoston | CT-hostnév került a host neve helyére |
| `host` | Proxmox kezelőcím | Az SSH véletlenül a vendégre megy |
| `ct` | Helyi LXC azonosító | Másik node-hoz tartozó CT-t keres |
| `ip` | A CT saját LAN-címe, maszk nélkül | A közös címet írtad mindkét géphez |
| `priority` | Az elsődlegesé legyen nagyobb | A Micro veszi át a szolgáltatást normál esetben |

A generátor ellenőrzi a címek ütközését, az IPv4-hálózatok átfedését, az azonosítókat, a prioritást és több bemeneti formátumot. Az offline ellenőrzés nem látja a router DHCP-tábláját vagy a valódi MAC-címeket.

## 5. Konzolok és előzetes ellenőrzés

**A** az elsődleges Proxmox host. **B** a tartalék Proxmox host. **CT-A** az A gép Debian konténere. **CT-B** a B gép Debian konténere. A `pct` parancsot a fizikai Proxmox hoston futtasd. A példákban `201` és `203` cserélendő. A terminál elején látható `root@…#` részt soha ne másold be.

**Mindkét hoston külön**

```bash
hostname -s
pct list
ip -br -4 addr
python3 --version
systemctl list-timers --all | grep -Ei 'twin|wireguard|monitor' || true
crontab -l 2>/dev/null | grep -Ei 'failover|wireguard|keepalived' || true
```

Ha klaszterben vagy, még `pvecm status` és `ha-manager status`. Az előző, CT-ket kézzel elindító vagy leállító cronfeladatot dokumentáld és tiltsd le a költözés előtt. Ne futtass két azonos felelősségű váltóprogramot.

**A hoston** `pct config 201`, **B hoston** `pct config 203`. Külön MAC-cím, külön fix IPv4, helyes átjáró és bridge kell. Ha ugyanabból a mentésből klónoztál, az első tartalékindítás előtt különítsd el a hálózatot, vagy állítsd át az IP-t, és tiltsd le a klónozott WG- és DDNS-automatikát. Ellenőrizd a gépazonosítót és az SSH hostkulcsokat is. A két CT WireGuard-szerverazonossága szándékosan azonos, az SSH hostkulcsaik legyenek különbözők.

**VIP ellenőrzése még a Keepalived indítása előtt, B hoston**

```bash
pct exec 203 -- arping -D -I eth0 -c 5 10.44.8.22
pct exec 203 -- ping -c 3 -W 1 10.44.8.20
pct exec 203 -- ping -c 3 -W 1 10.44.8.1
pct exec 203 -- ping -c 3 -W 1 10.44.8.2
```

A VIP-re nulla válasz várható. A három pinghez élő cél kell. Ismételd meg a másik irányból is. A nulla ARP-válasz csak a vizsgálat idejére szól, egy kikapcsolt eszközt nem zár ki.

## 6. SSH, jogosultságok és csomagok

A hostoknak `openssh-client`, `python3` és `tzdata` kell. Levélküldéshez `msmtp` és `ca-certificates` is. A telepítés előtt nézd meg az APT összefoglalóját. Ha PVE-csomag eltávolítását ajánlja fel, állj meg.

**Mindkét Debian CT-ben**, például A-ról `pct enter 201` után

```bash
apt-get update
apt-get install --no-install-recommends keepalived wireguard-tools iproute2 iputils-ping iputils-arping iptables python3 ca-certificates curl
```

Friss, eddig nem használt CT-ben ellenőrizd, hogy nincs aktív Keepalived vagy minta alapján elinduló egyéb VPN. A működő, korábbi rendszert először a [költözési leírás](docs/RECOVERY.md) szerint mentsd. A konténer shelljéből `exit` paranccsal lépsz vissza a hostra.

**A fogadó host saját konzolján** ellenőrizd az ED25519 ujjlenyomatot.

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

**A-ról B felé** az első kapcsolatnál csak akkor fogadd el az ujjlenyomatot, ha egyezik a B saját konzolján látottal. A példában a B host címe `10.44.8.11`. Ismételd meg B-ről A-ra a `10.44.8.10` címmel. Használj már beállított vagy elkülönített, adminisztrátori felügyelet alatt álló SSH-kulcsot. A távoli címhez tartozó hostkulcs ellenőrzése maradjon bekapcsolva.

```bash
ssh -o HostKeyAlgorithms=ssh-ed25519 root@10.44.8.11 hostname
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=4 root@10.44.8.11 'hostname -s; pct status 203'
```

Az első parancs csak bizalmi ellenőrzés. Ha a második jelszót igényelne, hibával leáll. Ilyenkor előbb a hostok közötti adminisztrátori SSH-hitelesítést rendezd. Ne másolj privát kulcsot az egyik gépről a másikra. Egy új rendszerben külön, szűkített jogosultságú átjáró tervezése ajánlott. A mellékelt referencia közvetlen root SSH-t használ, a hozzáférést tűzfallal menedzsmenthálózatra korlátozd.


<a id="install"></a>
## 7. A fájlok előállítása és telepítése

A következő sorrend működő, helyileg már kipróbált WireGuard-párból indul ki. A teljes `wg0.conf` legyen azonos, legalább egy aktív klienssel. Az elsődleges lehet működő önálló VPN, a tartalékon a WG és a DNS-frissítő maradjon állva. Ha nincs ilyen alapod, használd a [BASELINE](docs/BASELINE.md) útmutatót.

### 7.1 Generálás egy helyen

**A hoston**, a kicsomagolt mappában, a saját címek behelyettesítése után

```bash
umask 077
python3 -m unittest discover -s tests -v
python3 render.py /root/twin.toml /root/twin-build
ls -l /root/twin-build/{primary,backup}/keepalived.conf
diff -u /root/twin-build/{primary,backup}/keepalived.conf
```

A két fájlban azonos legyen a `virtual_router_id`, a VIP, a szkriptek és a három állapotvizsgálat. Mindegyik a másik saját címére küldjön. Mindkét `state BACKUP` szándékos. Az elsődlegest a magasabb prioritás választja ki.

**A hostról** a B hostra csak a tartalék mappát küldd. A parancs szándékosan megáll, ha már létezik a célmappa. Ha az scp átvitel megszakad, újrapróbálás előtt nézd meg a cél tartalmát.

```bash
ssh -o StrictHostKeyChecking=yes root@10.44.8.11 'mkdir -m 700 /root/twin-backup' &&
scp -o StrictHostKeyChecking=yes /root/twin-build/backup/* root@10.44.8.11:/root/twin-backup/
```

A kimeneti mappában vannak belső címek és esetleg e-mail-címek. Tartsd a repón kívül. A `site.json` titkos kulcsot nem tartalmaz. A titkok a saját gépeken, az arra kijelölt fájlokba kerüljenek.

### 7.2 Indítás nélküli előellenőrzés

**B host**

```bash
cd /root/twin-backup
bash install.sh
```

**A host**

```bash
cd /root/twin-build/primary
bash install.sh
```

Ha a kimenet nem jut el az „Ellenőrzés kész” sorig, az utolsó sikeres lépés környékét vizsgáld. Ellenőrizd a host nevét, a CT azonosítóját, az IP-t, a csomagokat, a `wg0.conf` meglétét, az opcionális DDNS és SMTP feltételeit. A `bash -x install.sh` kiírhat helyi metaadatokat, ezért a kimenetét megosztás előtt nézd át.

### 7.3 Telepítés előkészített állapotba

**B host, majd külön az A host**, mindkettőn a saját előző mappában

```bash
bash install.sh --stage
```

Az elvárt utolsó sor `STAGED`. A telepítő a hoston az `/opt/twin` alá másolja a programokat, a CT-be pedig az `/etc/twin.json` fájlt és az ügynököt. A Keepalived-beállítás **twin.pending** néven kerül a helyére. A telepítő ellenőrzi a konfiguráció feldolgozhatóságát, a hálózati feltételeket, valamint a két helyi cél elérhetőségét. Nem kapcsolja át a routert és nem indítja el a felügyeleti időzítőket.

Az előkészítés meglévő telepítésre nem frissítőparancs. Ütközésnél megáll. Részleges hiba esetén nem végez automatikus visszavonást. Ha például már ott van a `twin.pending` és a NAT-próba hibázott, javítsd a NAT-ot, és a következő ellenőrzéseket ismételd meg a megfelelő CT-n. Már telepített állományt ne törölj addig, amíg nem azonosítottad, melyik lépés hozta létre.

```bash
pct exec 203 -- keepalived -t -f /etc/keepalived/twin.pending
pct exec 203 -- /usr/local/sbin/twin-agent network && echo NETWORK_OK
pct exec 203 -- /usr/local/sbin/twin-agent connectivity && echo LAN_OK
```

A B oldali fenti minta után az A oldalon `201` kell. A Keepalived ellenőrzés siker esetén csendes is lehet. Ha az ellenőrzés a `script_security` hibáját jelzi, a fájlokat és a szülőkönyvtárakat vizsgáld meg. A példányokat root birtokolja, csoport vagy más felhasználó ne írhassa az ügynök útvonalát.

### 7.4 Első éles indítás

**Szükséges egy független adminisztrációs út.** A kezdeti BACKUP állapot leállíthatja a VPN-t. Ne azon a VPN-kapcsolaton dolgozz, amelyet most állítasz át. A tartalék még ne fusson Keepalivedként. Ha külső DDNS-t használsz, a saját szolgáltatás automatikus önálló indítását és a régi időzítőjét mindkét oldalon kapcsold ki, a fájlját tartsd meg.

**A host**

```bash
pct exec 201 -- bash -ec '
systemctl disable wg-quick@wg0.service
cd /etc/keepalived
test ! -e keepalived.conf
keepalived -t -f "$PWD/twin.pending"
mv twin.pending keepalived.conf
systemctl enable --now keepalived
'
sleep 15
pct exec 201 -- /usr/local/sbin/twin-agent status
pct exec 201 -- ip -4 -br addr
pct exec 201 -- journalctl -b -u keepalived -n 25 --no-pager
```

Elvárt jelek az A oldalon

- A CT-nek a saját címe mellett ott van a `.22/32` is.
- A `wg0` megjelent a várt VPN-címmel. A `vip`, `healthy`, `network` és `connectivity` értéke `true`.
- A `keepalived` és a `wg` aktív. Kikapcsolt DDNS-nél az `off` helyes.
- A naplóban a MASTER átmenet látszik, és nem ismétlődnek gyors szerepváltások.

Ha ezek nem teljesülnek, ne indítsd a másik oldalt. A hálózati ellenőrzés induláskor több mérést igényelhet. Indokolt esetben várj még 15 másodpercet, utána a hibakeresési fejezet szerint haladj.

**B host**, ha ott elérhető a tcpdump és az nsenter

```bash
timeout 10 nsenter -t "$(lxc-info -n 203 -pH)" -n tcpdump -ni eth0 -c 5 'ip proto 112 and src host 10.44.8.20'
```

A hirdetések forrása a másik CT saját IP-je, nem a VIP. A minta 51-es VRID-t és 150-es prioritást használ. Ha az interfészig sem jutnak el a hirdetések, ellenőrizd a bridge-et, VLAN-t és az IP 112 szűrését. A sikeres ping nem bizonyítja a VRRP átjutását.

**B host, csak az elsődleges ellenőrzése után**

```bash
pct exec 203 -- bash -ec '
systemctl disable --now wg-quick@wg0.service
cd /etc/keepalived
test ! -e keepalived.conf
keepalived -t -f "$PWD/twin.pending"
mv twin.pending keepalived.conf
systemctl enable --now keepalived
'
sleep 15
pct exec 203 -- /usr/local/sbin/twin-agent status
pct exec 203 -- ip -4 -br addr
```

B-n `vip=false`, `keepalived=active`, `wg=inactive`, `healthy=null` és csak a saját LAN-cím várható. A null itt azt jelenti, hogy az inaktív VPN-t nem próbáltuk aktívként értékelni. Ha B is felvette a VIP-t, B-n állítsd le a Keepalivedet és vizsgáld ki az okot. Ne állítsd át a routert.

**Automatikus CT-indítás** a két külön hoston

```bash
# A hoston
pct set 201 --onboot 1
```

```bash
# B hoston
pct set 203 --onboot 1
```

A CT-kben a Keepalived automatikusan indul. A `wg-quick@wg0` egység `disabled` lehet aktív állapot mellett, mert a szerepváltó indítja. Ez helyes.

<a id="switch"></a>
## 8. Router, kliens és első valódi kapcsolat

Mentsd el az eredeti porttovábbítás képernyőképét vagy exportját egy privát mappába. A szabályt lehetőleg szerkeszd helyben. Ugyanarra a külső portra ne hagyj két aktív célt.

| Mező | A példa értéke |
|---|---|
| Protokoll | UDP |
| Külső port | 51820 |
| Belső cél | 10.44.8.22 |
| Belső port | 51820 |
| Forrás | Az ügyfeleknek szükséges források a saját tűzfalszabályaid szerint |

A LAN-ról elérhető adminisztrációs webfelületet, az SSH-t és a VRRP-t nem kell kitenni az internetre. A DHCP ne ossza ki a VIP-t még akkor sem, amikor mindkét CT áll. Egyes routerek a cél MAC-címét is megjegyzik. Ha az első irány működik, de az átváltás után a WAN nem, ellenőrizd a szomszédtáblát és a statikus IP/MAC párosításokat.

**Telefonos ellenőrzés**

1. Kapcsold ki a Wi-Fit, maradj mobilhálózaton.
2. Aktiváld a már ismert tesztprofilt. Ellenőrizd a friss kézfogást és a fogadott adatmennyiség növekedését.
3. Nyiss meg egy helyi, független célt. Például a routert és a B adminisztrációs felületét, ha jogosult vagy rá. Használj valódi frissítést, ne csak a böngészőben hagyott oldalt nézd.
4. Átváltás közben hagyd bekapcsolva a profilt. A méréshez jegyezd fel az utolsó sikeres és az első ismét sikeres kérést.
5. Ugyanezt próbáld ki egy külső Wi-Fi-ről és a saját Wi-Fi-ről. Az otthoni publikus végpont eléréséhez NAT-visszafordítás vagy jól beállított belső névfeloldás kellhet.

### Azonos IP-tartomány otthon és a távoli hálózaton

Ha a kliens helyi LAN-ja és a távoli cél is ugyanaz a /24, elsőként ellenőrizd, hogy létrejön-e egyáltalán a kézfogás. Ha nem, először a DDNS, az UDP-port és az aktuális végpont a kérdés. A sikeres internetböngészés split tunnelnél semmit nem bizonyít a VPN-ről.

Az egyik lehetséges megoldás egyetlen szerverhez a pontos /32 útvonal. Ha az egész /24 tartományt a VPN felé akarod terelni, a mintában a kliens `AllowedIPs` értéke lehet `10.77.9.0/24, 10.44.8.0/25, 10.44.8.128/25`. A hosszabb prefix átveheti az azonos helyi címek forgalmát. Ezzel elveszhet a helyben azonos címet használó nyomtató, DNS vagy router elérése. Két külön eszköz ugyanazon a címen nem választható ki egyszerre egyszerű útvonalakkal. Tartós megoldás lehet az egyik LAN átcímzése. A kiszolgáló peerjeinél továbbra is az adott kliens VPN-címe szerepeljen.

## 9. DDNS, a változó publikus IP kezelése

Válassz pontosan egy módot még a generálás előtt.

**`off`** esetén a meglévő router vagy külön gép végzi a frissítést, illetve statikus az elérés. Ezt használd első laborpróbához.

**`external`** esetén az `external_unit` szolgáltatásnak mindkét CT-n léteznie kell. A módszer a korábban jól működő DDNS-program megtartására való. Egy folyamatosan futó systemd szolgáltatást válassz. Nézd meg, nincs-e mellette külön cron, timer vagy második frissítő. A `systemctl disable` a saját indulást tiltja, fájlt nem töröl. A szerepkezelő MASTER-ként indítja, visszalépéskor leállítja.

**`cloudflare`** esetén a mellékelt Python-program egy létező, DNS-only A rekordot kezel. A rekordot előre hozd létre. A proxynak ki kell lennie kapcsolva. A szűkített jogosultságú API-token csak a szükséges zónához férjen hozzá. A program a publikus IPv4-et a `https://api.ipify.org` szolgáltatástól kéri le, amely így látja a kimenő IP-t. Eltérés esetén újra ellenőrzi a VIP-t, mielőtt a Cloudflare-rekord címmezőjét módosítja. A lekérdezés kétpercenként ismétlődik.

**Mindkét CT-ben, kizárólag helyi fájlban** hozd létre a titkokat az [adatminta](examples/twin-cloudflare.json.example) alapján. Új telepítésnél

```bash
umask 077
test -e /etc/twin-cloudflare.json || touch /etc/twin-cloudflare.json
chmod 600 /etc/twin-cloudflare.json
nano /etc/twin-cloudflare.json
```

Az előkészítés után, a CT-ben a `/usr/local/sbin/twin-ddns` önállóan, kapcsoló nélkül csak olvas. `MATCH` vagy `CHANGE NEEDED` várható. A `--live` futást a szolgáltatás kezeli. Ellenőrizd külön az A rekordot külső DNS-ben is. A DDNS-egység aktív állapota önmagában nem igazolja a névfeloldást. A kliens nyitott kapcsolata címmódosulás után új névfeloldást igényelhet. A tokeneket soha ne küldd el e-mailben vagy egy AI-nak.

<a id="mail"></a>
## 10. Magyar e-mailes állapotjelentések

Mindkét host a saját `/etc/msmtprc` fájljában tárolja az SMTP-beállításokat. Ez lehet a már működő alapértelmezett `msmtp` fiókod. A [minta](examples/msmtprc.example) Gmail SMTP-t használ. Az adott fiókban engedélyezett hitelesítési mód kell. Ha alkalmazásjelszót használsz, azt csak a helyi konfigurációba írd, és szükség esetén vond vissza. A program `msmtp -a default` módban küld. Minden gépen ellenőrizd a fájl tulajdonosát és módját.

```bash
stat -c '%U:%G %a' /etc/msmtprc
```

Elvárt eredmény `root:root 600`. Ha hiányzik a fájl, ne hozd létre a publikus repóban. A mintát másold a hostra, szűkítsd a jogosultságot és szerkeszd helyben. AppArmor esetén egy tiltást az adott szolgáltatás naplójából vizsgálj ki. Ne kapcsold ki a teljes host védelmét.

**Először mindkét hoston, küldés nélkül**

```bash
python3 /opt/twin/monitor.py --local
python3 /opt/twin/monitor.py
```

Az első parancs csak az ottani CT-t olvassa. A második párhuzamosan lekéri a két állapotot. Ha az eredmény `OK`, mindkét oldalon ugyanazt a szereposztást kell látnod. Ha `UNKNOWN`, először az SSH-t és az ügynök elérhetőségét vizsgáld.

Ha a generáláskor `mail = true` volt, **egy levél tényleges elküldéséhez** hostonként egyszer

```bash
python3 /opt/twin/monitor.py --test-mail
```

Ha utólag aktiválod a levélküldést, a két host `/opt/twin/site.json` fájljában egységesen állítsd át a `site.mail` mezőt JSON `true` értékre, valamint ellenőrizd a feladót és a címzettet. A privát TOML-t is tartsd naprakészen. A CT nem küld e-mailt. Az üzenet két részt tartalmaz, egyszerű szöveget és HTML-t. A megjelenés mintája a [böngészőben megnyitható állomány](docs/mail-preview.html).

### Melyik gép küldi az üzenetet?

| Helyzet | Tervezett küldő |
|---|---|
| Tartalék átvette a VIP-t | B |
| B elveszett, A továbbra is aktív | A |
| Szinkron tartós hibája | B |
| Mindkét VIP látható | A, ha mindkettőt le tudja kérdezni |
| Helyreállás | A helyben rögzített előző esemény felelőse |

Egy állapotváltáshoz általában két egyező mérés kell. Hiányos adatoknál három. Ha az elszigetelt host a saját LAN-céljait sem éri el, és a partner állapota is ismeretlen, elnyomja a helyi másodlagos riasztást. A két gép nem tart fenn közös tranzakciós eseménynaplót. Külön hibák, aszimmetrikus hálózat vagy újraindítás mellett lehet ismételt, hiányzó vagy késleltetett levél. Az SMTP-visszaigazolás és a helyi mentés között bekövetkező leállás is okozhat ismétlést.

A tényleges kézbesítési késést az ütemezés, a sikertelen SSH-próba, az SMTP és a levelezőszolgáltató együtt határozza meg. A levélben mért idő az állapotminták közötti különbség. Nem pontos csomagvesztési vagy felhasználói kiesési mérés.

## 11. Szinkronizálás és az időzítők aktiválása

**B hoston** ellenőrizd a forrás és a cél azonosságát

```bash
python3 /opt/twin/sync.py
```

Az `IDENTICAL` jó. A `DIFFERENT` első telepítésnél vizsgálatot igényel. Lehet, hogy tévedésből két külön szerver kulcsait próbálod összefűzni. A kód a peerlista előtt lévő interfészbeállítások módosítását szándékosan elutasítja. Egy teljesen üres peerlista szintén tiltott. A szerverkulcs-cserét külön karbantartásként végezd.

**B host, ha A a hiteles forrás és az előellenőrzés rendben van**

```bash
systemctl enable --now twin-sync.timer
systemctl start twin-sync.service
journalctl -u twin-sync.service -n 12 --no-pager
```

**A és B hoston külön**

```bash
systemctl enable --now twin-monitor.timer
systemctl start twin-monitor.service
systemctl list-timers 'twin-*' --all --no-pager
journalctl -u twin-monitor.service -n 10 --no-pager
```

A monitor futások után 30, a szinkron 60 másodpercet vár a következő ütemezésig. A futás ideje ehhez hozzáadódik. A `oneshot` szolgáltatás két futás között inaktív. Az időzítő legyen aktív. Egy monitorciklus legfeljebb egy várakozó levelet küld. Sikertelenség esetén növekvő várakozás következik, legfeljebb egy óra. A helyi állapot és az utolsó száz átmenet a `/var/lib/twin/state.json` fájlba kerül.

### Új kliens létrehozása és visszavonása

1. Mindig az elsődleges CT-ben kezeld a peereket. PiVPN esetén `pivpn -a` a létrehozás és `pivpn -r` a visszavonás. Ellenőrizd, melyik profilt választod.
2. A profil QR-kódját csak a tulajdonos képernyőjén jelenítsd meg. A QR-kód a titkot is tartalmazza. Új gépre új profilt adj.
3. Amikor B készenlétben van, nézd meg a `twin-sync.service` naplóját. Az első körben `UPDATED`, a következőben `IDENTICAL` várható.
4. Ellenőrizd az elsődleges aktív peerlistáját és a tartalékon tárolt konfiguráció egyezőségét. A `wg show wg0 peers | wc -l` darabszámot ad, azonos darabszám mellett is lehet eltérő tartalom.
5. A következő kontrollált átváltáskor teszteld, hogy az új profil működik, a visszavont már nem.

**Visszavonás sürgős esetben.** Ha B pillanatnyilag aktív, az automata nem írja felül a futó tartalék konfigurációját. A régi jogosultság az aktív oldalon még használható lehet. Ilyenkor a biztonsági eseményt kezeld külön. Független konzolról ellenőrizd az aktív gépet, szükség esetén ideiglenesen zárd a router VPN-portját, és csak a két szerver naprakész állapotának ellenőrzése után engedélyezd újra. Visszaállításkor korábbi mentésből újra megjelenhet egy már visszavont peer.

A szinkron kizárólag a szerverfájlt viheti át. A kliensoldali `.conf` fájlok, a PiVPN kliensadatbázisa, a QR-kódok, a Keepalived, az SMTP és a DDNS titkok nem követik automatikusan a változást. A B oldali PiVPN adminisztrációs adatbázisa emiatt elavulhat. Tartós szerepcsere előtt gondoskodj róla külön.

### Mi történik eltéréskor?

- A B host ellenőrzött SSH-kapcsolaton lekéri a két fájl SHA256-értékét. Egyezés esetén nem hoz létre ideiglenes másolatot.
- Eltéréskor egy csak root számára hozzáférhető ideiglenes állományon át a tartalék `/etc/wireguard/twin-new.conf` fájljába kerül az új verzió. A forrás és a cél állapotát újra ellenőrzi.
- Az ügynök összeveti az interfész direktíváit, vizsgálja a peerek mezőit és a /32 vagy /128 útvonalakat. A `wg-quick strip` eredményét figyelőport nélkül egy ideiglenes, nem aktivált WG-interfészre tölti.
- Ha a VIP vagy a `wg0` aktív, az alkalmazás elmarad. Egyébként az előző fájl `wg0.conf.previous` néven a CT-n belül marad, és az új fájl átnevezéssel lép a helyére.
- A hibás vagy elhalasztott művelet a systemd-ben hibát jelez. Három egymást követő hibás monitorciklus után normál VPN-üzemben külön értesítés indulhat. Aktív kieséskor a másodlagos szinkronhibát elnyomja a program. Az elhalasztott módosítás következő körben újra megpróbálható.


## 12. Tesztmenetrend

Csak akkor menj tovább, ha az előző sor elvárt eredményét láttad. Minden átállás előtt legyen helyi hozzáférésed, legyen meg a router eredeti szabálya, és legyen külön mentésed. A B host felületét közvetlenül nyisd meg, ne az A hoston át.

| Sorrend | Próba | Elvárt jel | Visszalépés |
|---|---|---|---|
| 1 | Két monitor próbaüzemben | Mindkettő `OK`, pontosan egy VIP | Rossz hostnév vagy jogosultság javítása |
| 2 | Tesztlevél mindkét hostról | Két megkülönböztethető levél | SMTP-hiba esetén csak a levelezést javítsd |
| 3 | B konténer újraindítása | B visszatér készenlétbe | Téves átvételkor B Keepalived leállítása |
| 4 | A Keepalived szabályos leállítása | B viszi a VIP-t és a VPN-t | Ellenőrzés után A indítása |
| 5 | A WG önálló leállítása | Több rossz próba, B átvétel, átmeneti tiltás | Ne indítsd egyszerre kézzel a két VPN-t |
| 6 | Új tesztpeer, majd visszavonás | Mindkét állapot átkerül B-re | Eltérésnél a visszavonás biztonsági eljárása |
| 7 | Külső mobilteszt, DNS, kézfogás | Elérhető független LAN-cél | Router, DNS és UDP ellenőrzése |
| 8 | Tervezett fizikai teszt | B átvesz, A visszaáll, quorum újra rendben | Rendellenességnél a kábelt azonnal vissza |
| 9 | Elkülönített visszaállítás másik hardveren | Saját konzol, működő útvonalak és csak egy VIP | A próbahálózatot tartsd elszigetelve |

**Szabályozott szerepváltás, A host**

```bash
pct exec 201 -- systemctl stop keepalived
```

**B host**, ismételd meg néhány másodperc múlva is

```bash
pct exec 203 -- /usr/local/sbin/twin-agent status
pct exec 203 -- journalctl -b -t twin -n 12 --no-pager
python3 /opt/twin/monitor.py
```

Várj legalább két teljes monitorciklust az e-mail ellenőrzéséhez. Jegyezd fel az eseményazonosítót és az első újra sikeres mobilos kérést. Ha visszaállítod A-t még a megerősítés előtt, helyesen maradhat el az értesítés.

**Visszaállítás, A host**

```bash
pct exec 201 -- systemctl start keepalived
```

Ellenőrizd az A és B címeket, és a mobilos elérést. A helyreállási levélben ugyanaz az azonosító várható, amennyiben ugyanaz a gép figyelte végig az eseményt.

**Önálló WG-hiba, csak működő tartalék mellett, A host**

```bash
pct exec 201 -- systemctl stop wg-quick@wg0
```

Az állapotvizsgálat öt másodpercenként fut. Három egymást követő hibás aktív próba után az adott CT 300 másodpercig visszalép. A helyreállás további jó mérést és választást igényel. Tartós hiba esetén a visszatérő gép újra megkísérelheti az átvételt, ezért ilyenkor állítsd le a hibás oldalon a Keepalivedet és javítsd ki a hibát. A pontos késleltetés függ az ütemezéstől, a processzorterheléstől és az ügyféltől.

**Fizikai teszt kizárólag karbantartási ablakban.** Előtte `pvecm status`, `ha-manager status`, a futó mentések és migrációk, NAS-írások, valamint a tényleges hálózati út ellenőrzése szükséges. Ha a gép más erőforrásait klaszter-HA vagy watchdog kezeli, a leválasztás újraindítást vagy más következményt okozhat. Ha ez nincs tisztázva, maradj a szabályozott tesztnél. A teljes host kábelének kihúzása a rajta lévő többi szolgáltatást és a klaszter kapcsolatát is érinti. A teszt után a fizikai kábel legyen visszakötve, a quorum és a VIP-tulajdonos legyen újra ellenőrizve. Egyetlen sikeres teszt nem zárja ki az eltérő hálózati hibákat.

## 13. Milyen gyorsan érzékeli a hibát?

| Ellenőrzés | Időköz | Mit vizsgál? | Tűrés |
|---|---:|---|---|
| WG_NETWORK | 3 s | Fix cím, carrier, IPv4 forwarding, NAT, fájl | 3 rossz, 2 jó |
| WG_CONNECTIVITY | 3 s | Párhuzamos átjáró- és switch-ping | 2 rossz, 3 jó |
| WG_SERVICE | 5 s | VIP mellett WG egység, cím, port, peerek | 3 rossz belső mérés után 300 s tiltás |
| VRRP | 1 s | Partnerhirdetés | A választást a Keepalived kezeli |
| Host monitor | Futás + 30 s | Szerepkör, hibák, elérhetőség | 2 azonos minta, UNKNOWN esetén 3 |
| Szinkron | Futás + 60 s | Forrás és tartalék konfiguráció | Aktív tartalék esetén halasztás |
| Beépített DDNS | Sikeres frissítés + 120 s | Publikus IPv4, Cloudflare A rekord | Hibánál systemd újraindítás |

A `WG_SERVICE` a tartalékon VIP nélkül nem követel futó VPN-t. Egy aktív WG interfész és a helyes figyelőport még nem bizonyítja, hogy a router kívülről is továbbítja a forgalmat. A legjobb kombináció a helyi ellenőrzés, egy külső próbakliens és a saját naplók együttes értékelése.

<a id="backup"></a>
## 14. Mit ments el, mielőtt lecseréled a gépeidet?

**Ez a ZIP újraépítési alap.** Egy új fizikai gép az eredeti kliensek számára akkor tud ugyanaz a VPN-szerver maradni, ha a megfelelő szerverkulcs, peerek, megosztott kulcsok, címek és külső végpont is rendelkezésre állnak. A GitHubra csak a sablonok kerüljenek.

| Mentési réteg | Tartalom | Hol tartsd? |
|---|---|---|
| Forráscsomag | Jelen repó, minták, dokumentáció, tesztek | GitHub vagy külön felhő |
| Privát telepítési adatok | Saját TOML, címterv, router export, átállási jegyzetek | Titkosított, verziózott tár |
| Proxmox hostok | Monitor, időzítők, állapotok, msmtp-konfiguráció | Mindkét gépről külön titkosított archívum |
| Két LXC | WireGuard, PiVPN, DDNS, Keepalived, NAT és rendszerfájlok | Ellenőrzött, titkosított mentési cél |
| Kliensprofilok | Privát kliensfájlok és QR-kódok, ha megőrzöd őket | Elkülönített, titkosított mentés |
| Helyreállítási titkok | Jelszavak, szükséges kulcsok, többfaktoros helyreállító kódok | A mentéstől külön kezelt jelszókezelő vagy offline másolat |

**Gyors mentés a jelenleg futó, korábbi változatról is** a repó gyökeréből, a megfelelő helyi CT azonosítójával. A szkript az ismert régi monitorfájlokat is keresi. Egyedi elérési út esetén nézd át a listát. Ez a lépés nem módosítja a működő rendszert.

```bash
# Az A hoston, a saját CT számoddal
bash tools/private-backup.sh 201
```

```bash
# A B hoston, a saját CT számoddal
bash tools/private-backup.sh 203
```

Az archívum GnuPG-jelszót kér helyben, majd próbaolvasást végez. Csak a host kiegészítéseit menti. Külön készíts Proxmox-mentést a két CT-ről. Nézd át a [visszaállítási kézikönyvet](docs/RECOVERY.md), még a régi gépek kikapcsolása előtt. A mentés csak akkor ér valamit, ha a jelszó megvan, a fájl olvasható és a visszaállítást kipróbáltad.

<a id="debug"></a>
## 15. Hibakeresési kézikönyv

### Mindkét gépen MASTER, vagy a VIP felváltva két MAC-címről válaszol

1. Mindkét host közvetlen konzolját használd. Ellenőrizd a CT-k `ip -4 -br addr` kimenetét és a `journalctl -b -u keepalived` naplót.
2. Ha az elsődleges valóban egészséges és a VIP nála van, a B oldalon állítsd le a Keepalivedet. Ellenőrizd, hogy elengedte a címet és a VPN-t.
3. Ellenőrizd a VRID-t, a forrás- és cél-IP-ket, a bridge-et és a VLAN-t. Két irányban vizsgáld az IP 112-es forgalmat.
4. A hálózati hiba javítása után indítsd vissza B-t. Csak akkor tekintsd késznek, ha B tényleg STANDBY.

### A VPN mutatója zöld, de a telefon nem éri el a LAN-t

Az aktív CT-ben a `wg show wg0 latest-handshakes` és a `wg show wg0 transfer` segít. Ezek nyilvános kliensazonosítókat is mutathatnak, ne oszd meg őket nyersen. Ha nincs friss kézfogás, vizsgáld az A rekordot, a DNS-only módot, a portot és a router VIP-célját. Ha van kézfogás, ellenőrizd a kliens útvonalait, az IPv4-továbbítást, a NAT-ot, a FORWARD-láncot és a cél tűzfalát. Egy blokkolt ping önmagában kevés, próbálj ismert TCP-szolgáltatást.

### A régi IP is ott maradt vagy Address already assigned jelent meg

A `pct config` a tartós konfigurációt mutatja, az `ip addr` a futó hálózatot. Kézzel felvett másodlagos cím és meleg hálózati átállítás ütközhet. Ne töröld vaktában az elsődleges címet, mert a másodlagos is eltűnhet. Helyi konzolról ellenőrizd a két állapotot. Ha a mentett cím jó, a másik oldal tesztelten szolgáltat és nincs aktív munka a CT-ben, tervezetten indítsd újra a CT-t, majd ellenőrizd az útvonalat.

### Keepalived fut, de nincs aktív VPN

```bash
# Az érintett CT-ben
journalctl -b -u keepalived -n 60 --no-pager
journalctl -b -t twin -n 30 --no-pager
systemctl is-active keepalived wg-quick@wg0
/usr/local/sbin/twin-agent status
/usr/local/sbin/twin-agent network && echo NETWORK_OK
/usr/local/sbin/twin-agent connectivity && echo LAN_OK
```

A `blocked=true` korábbi szolgáltatáshibát jelez. A `/run/twin-block` monotón időhöz tartozik, nem naptári időpont. Ne töröld automatikusan. Ellenőrizd, hogy a WireGuard-konfigurációban valóban létezik legalább egy engedélyezett peer. Ha a NAT-szabály eltérő, de működő nftables megoldást használ a hálózatod, a minta `network()` függvényét kell a helyi szabályhoz illeszteni.

### Kimaradó vagy ismételt levél

Az adott hoston ellenőrizd a `journalctl -u twin-monitor.service` kimenetet és a `systemctl list-timers 'twin-*'` sort. A `--test-mail` valódi levelet küld. A `--local` csak adatot gyűjt. Ellenőrizd, hogy a két host ugyanazt a topológiát látja-e. Ha a hálózat szétvált, egy gép nem tudhat biztosan a másik e-mailes állapotáról. A `state.json` fájl törlésével a helyi üzenetsor és az eseményazonosítók is elvesznek. Mentés nélkül ne töröld.

### A szinkron hibás vagy késik

Ellenőrizd B-n a `systemctl status twin-sync.timer`, `journalctl -u twin-sync.service -n 30` és `python3 /opt/twin/sync.py` kimenetét. Aktív tartalékon a különbség szándékosan maradhat fenn. Ha A nem érhető el, ne másolj automatikusan B-ről A-ra. A helyreállt A legutóbbi állapotát és az utolsó visszavonásokat külön ellenőrizd. Azonos `wg0.conf` mellett sem állítható, hogy a PiVPN kliensadatbázisa is azonos.

### A Proxmox felülete elérhetetlen

Nyisd meg a másik host közvetlen címét. A cluster webfelületen keresztül megnyitott távoli konzol az éppen kiesett gépen át is mehet. A `pvecm status` mutatja a tagságot. Két szavazatból egy kiesésekor az írás korlátozott lehet. Állítsd helyre a kommunikációt, ellenőrizd a quorumot, és kerüld a kényszerített szavazatszám-változtatást.

## 16. Leállítás és visszatérés önálló VPN-re

Készülj rövid kiesésre, nyiss helyi konzolt és dokumentáld az eredeti routercélt. Először állítsd le a két host monitoridőzítőjét és B szinkronidőzítőjét. Ellenőrizd, hogy nem fut már szinkronizálás. A szolgáltatások letiltása előtt vizsgáld meg, melyik CT birtokolja a VIP-t.

1. Az elsődleges konfigurációjának ellenőrzése után B-n `pct exec 203 -- systemctl disable --now keepalived`.
2. A-n `pct exec 201 -- systemctl disable --now keepalived`. A VIP ezzel megszűnik, a VPN átmenetileg leállhat.
3. A-n indítsd az önálló VPN-t a `pct exec 201 -- systemctl enable --now wg-quick@wg0` paranccsal. Ellenőrizd az állapotot és a szervercímet.
4. Állítsd vissza az UDP-továbbítást az A CT tényleges, fix LAN-címére. Csak egy DDNS-frissítő maradjon. A beépített DDNS a VIP meglétét ellenőrzi íráskor, ezért önálló módban a korábbi routeres vagy külső megoldásra térj vissza.
5. Mobilteszt, majd a konfigurációk archiválása. Ne töröld a kulcsokat a kliensoldal ellenőrzése előtt.

## 17. Fájltérkép és karbantartás

| Fájl | Szerepe |
|---|---|
| [render.py](render.py) | Két csomag készítése egy TOML alapján |
| [tools/install.sh](tools/install.sh) | Host- és CT-ellenőrzés, előkészítés |
| [src/agent.py](src/agent.py) | CT-szintű állapotvizsgálat, szerepváltás és fogadó oldali szinkron |
| [src/monitor.py](src/monitor.py) | Állapot, felelősség, sor, ismétlési késleltetés |
| [src/report.py](src/report.py) | Magyar HTML és egyszerű szöveges levél |
| [src/sync.py](src/sync.py) | B-ről kezdeményezett, egyirányú konfigurációátvitel |
| [src/ddns.py](src/ddns.py) | Opcionális Cloudflare-frissítő |
| [tools/private-backup.sh](tools/private-backup.sh) | Hostfájlok helyi titkosított mentése |
| [tests/test_twin.py](tests/test_twin.py) | Hálózat nélküli tesztek |
| [docs/RECOVERY.md](docs/RECOVERY.md) | Hardvercsere, teljes mentés, visszaállítás |
| [docs/PUBLISH.md](docs/PUBLISH.md) | GitHub-leírás és publikálás előtti ellenőrzés |

A saját változtatásaidat külön verzióban vezesd. Frissítés előtt jegyezd fel az aktuális működő állapotot. Laborban generálj új kimenetet, hasonlítsd össze a fájlokat, és mindig a készenléti gépen kezdd. Ne cseréld egyszerre a két oldalt.

## 18. Elsődleges műszaki hivatkozások

- [Proxmox VE – Linux Container Toolkit](https://pve.proxmox.com/pve-docs/pct.1.html)
- [Proxmox VE – Cluster Manager, quorum és QDevice](https://pve.proxmox.com/pve-docs/pvecm.1.html)
- [Proxmox VE – mentés és helyreállítás](https://pve.proxmox.com/pve-docs/chapter-vzdump.html)
- [Debian Bookworm – keepalived.conf(5)](https://manpages.debian.org/bookworm/keepalived/keepalived.conf.5.en.html)
- [WireGuard Quick Start](https://www.wireguard.com/quickstart/)
- [Debian – wg-quick(8)](https://manpages.debian.org/bookworm/wireguard-tools/wg-quick.8.en.html)
- [Cloudflare – DNS rekord módosítása](https://developers.cloudflare.com/api/dns/records/methods/edit/)
- [Debian – msmtp](https://manpages.debian.org/bookworm/msmtp/msmtp.1.en.html)

## 19. Eredet és felhasználás

A kódot, a szövegeket és a mintákat AI hozta létre. A felhasználó valós laborban megfigyelt tapasztalatai alapján készültek. A projekt független a Proxmox, a WireGuard, a Cloudflare és a PiVPN fejlesztőitől. A csomag nem tartalmaz harmadik fél által kiadott programbinárisokat. A publikálás előtt válassz tudatosan licencet, és tüntesd fel a saját változtatásaidat. A kiadási javaslatot és az ismert korlátokat a docs könyvtár tartalmazza.

