# Önálló VPN-alap egy üres Debian CT-ből

Ez a fejezet a README előkészítő útvonala. Ha már van működő PiVPN-ed, ne hozz létre új kulcsokat. Ellenőrizd a feltételeket, és a jelenlegi hiteles állapotból készíts tartalékot.

## 1. Két CT, két külön LAN-cím

A Proxmox webes felületén tölts le egy támogatott Debian LXC sablont. Az egyes hostokon hozz létre egy-egy külön, nem privilegizált konténert. Kiindulásként 2 vCPU, 1 GiB RAM és 8 GiB hely használható, ez a várt forgalom és a naplózás függvényében változhat. Azonos, elérhető LAN/VLAN, eltérő MAC és saját, ütközésmentes, rögzített cím kell. Példánkban CT-A `10.44.8.20/24`, CT-B `10.44.8.21/24`, gateway `10.44.8.1`. Az első próbáig maradjon kézi indítás.

Mindkét CT-ben telepítsd a README 6. részében szereplő csomagokat. A következő parancsok **a Debian vendégben** futnak. A saját címeidet használd. A próba csak egy új, üres WG-interfészt hoz létre és távolít el.

```bash
ip -br -4 addr
ip route
ip link add twin-probe type wireguard && ip link del twin-probe
ping -c 2 -W 1 10.44.8.1
ping -c 2 -W 1 10.44.8.2
```

Ha a kernel nem támogatja a WireGuardot vagy a CT nem kapta meg a szükséges jogosultságokat, állj meg. Ne kapcsold ki találomra az AppArmort, és ne alakítsd át a vendéget automatikusan privilegizáltra.

## 2. Első szerver és tesztkliens

Két út közül választhatsz. A PiVPN telepítése és a klienskezelés saját eljárása szerint történik. A másik út a hagyományos WireGuard. Az alábbi példa csak üres A konténerben használható. A saját titkokat ne másold ki chatbe vagy publikus mappába.

```bash
umask 077
install -d -m 700 /etc/wireguard
cd /etc/wireguard
test ! -e server.key && test ! -e wg0.conf && wg genkey > server.key
wg pubkey < server.key > server.pub
```

A kliensen külön kulcspárt hozz létre, például a WireGuard alkalmazás új üres alagút funkciójával. A szerver a kliens nyilvános kulcsát kapja meg, a kliens a `server.pub` tartalmát. A kliens titkos kulcsának nincs helye a szerverfájlban. Ha előre megosztott kulcsot használsz, azt egy alkalommal generáld `wg genpsk` használatával és külön, védett csatornán add át. Ha nem használsz ilyet, a sort mindkét oldalon hagyd ki.

Az [elsődleges minta](../examples/wg0.conf.example) alapján töltsd ki helyben az `/etc/wireguard/wg0.conf` fájlt. A PrivateKey mezőbe a szerver titkos kulcsa kerül. Soha ne írj valódi titkot egy git által követett mintahelyre. Használj `chmod 600 /etc/wireguard/wg0.conf` jogosultságot. A [kliensminta](../examples/client.conf.example) első eszközének VPN-címe `10.77.9.2/32`. Új klienshez új kulcs és cím kell. A mellékelt szinkron ellenőrzője kliensenként külön hostútvonalat vár.

## 3. IPv4-továbbítás és NAT

A minta NAT-ot használ, és feltételezi, hogy a két CT dedikált VPN-gép. Az alapértelmezett FORWARD szabályokat és a Proxmox tűzfalat is vizsgáld meg. Gondold végig, melyik kliens melyik belső célhoz férhet hozzá. A példa NAT-sora nem ad célonkénti hozzáférés-szabályozást. Tűzfalat ne üríts és ne állíts át általános ACCEPT állapotra.

Mindkét CT-ben, a minta VPN-hálózat és interfész átírásával

```bash
printf '%s\n' 'net.ipv4.ip_forward=1' > /etc/sysctl.d/85-twin.conf
sysctl -p /etc/sysctl.d/85-twin.conf
iptables -S FORWARD
iptables -t nat -S POSTROUTING
```

Ha még nincs megfelelő szabály, tedd fel pontosan egyszer. A megjegyzést a hálózati ellenőrző is használja.

```bash
iptables -t nat -C POSTROUTING -s 10.77.9.0/24 -o eth0 -m comment --comment wireguard-nat-rule -j MASQUERADE ||
iptables -t nat -A POSTROUTING -s 10.77.9.0/24 -o eth0 -m comment --comment wireguard-nat-rule -j MASQUERADE
```

A szabály már a `wg0` indítása előtt legyen elérhető, különben az ügynök nem engedi az elsődleges szerepet. Az erre a célra létrehozott tiszta CT-ben használható az `iptables-persistent` csomag. Telepítéskor olvasd el, melyik jelenlegi szabályokat fogja elmenteni. Már üzemelő tűzfalon annak saját tartós konfigurációját használd. Újraindítás után ellenőrizd a `sysctl net.ipv4.ip_forward` és az `iptables -t nat -S POSTROUTING` eredményét. Azonos funkciójú, de másképp megfogalmazott nftables szabály esetén a mintakódot módosítani kell.

## 4. Önálló próba és a kezdeti másolat

CT-A-ban `systemctl start wg-quick@wg0`, majd `wg show wg0 listen-port` és `wg show wg0 peers | wc -l`. Ideiglenesen a router a saját CT-A címre továbbítson. A klienssel valódi külső hálózatról próbáld ki. A teszt idejére kizárólag az A oldalon legyen aktív VPN.

A B konténerbe az A `wg0.conf` pontos, biztonságos másolata kell. Ha már így készült, a következő lépést hagyd ki. Az alábbi parancs a **B Proxmox hoston** fut az ellenőrzött A-host SSH elérés beállítása után. A példa feltételezi, hogy az üres B CT-ben van `/etc/wireguard` könyvtár és még nincs konfiguráció. Ellenőrizd az ID-ket. A temporary fájl a B host /run területére kerül.

```bash
(
  set -euo pipefail
  umask 077
  f=$(mktemp /run/twin-first.XXXXXXXX)
  trap 'rm -f "$f"' EXIT
  pct exec 203 -- test ! -e /etc/wireguard/wg0.conf
  ssh -o BatchMode=yes -o StrictHostKeyChecking=yes root@10.44.8.10 'pct exec 201 -- cat /etc/wireguard/wg0.conf' > "$f"
  test -s "$f"
  pct push 203 "$f" /etc/wireguard/wg0.conf --perms 0600 --user 0 --group 0
  sha256sum "$f"
  pct exec 203 -- sha256sum /etc/wireguard/wg0.conf
)
```

A két kivonatnak egyeznie kell. A B oldalon továbbra se indítsd kézzel a WG-t. A további telepítést a [README 7. részétől](../README.md#install) folytasd.

