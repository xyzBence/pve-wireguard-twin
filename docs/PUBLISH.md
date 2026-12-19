# GitHub-kiadási lap

**Repository name** `pve-wireguard-twin`

**About** Két Proxmox LXC közötti automatikus WireGuard-átváltás Keepaliveddel, Cloudflare DDNS-sel, ellenőrzött konfigurációszinkronnal és magyar HTML-értesítésekkel.

**Topics** proxmox, wireguard, keepalived, vrrp, lxc, homelab, failover, python, systemd, cloudflare, hungarian

**Javasolt első kiadás** v0.1.0, pre-release. A kód és a dokumentáció AI által készült. A saját labor eredményeit a pontos verzióval és a korlátokkal együtt tedd közzé.

## Mi kerüljön a tárolóba?

Frissen kicsomagolt példánnyal kezdj, ne az éles szerverről másolt könyvtárral. A példák maradjanak fiktívek. A saját TOML, generált állományok, levelek, képernyőképek, mentések és titkok maradjanak a repón kívül. A .gitignore segít, de a már követett fájlokat nem védi. A SHA256SUMS a kiadott ZIP tartalmára vonatkozik. Szerkesztés után generáld újra vagy hagyd ki a következő kiadásból.

A projekt gyökerében, külön helyi munkamappában futtasd.

```bash
git init -b main
git add .github .gitattributes .gitignore README.md AGENTS.md render.py docs examples src tests tools SHA256SUMS
git diff --cached --stat
git diff --cached
```

Nézd végig a teljes változást. Ellenőrizd a mintákat és a levélelőnézetet is. Ha titkot találsz, állj meg. Már feltöltött hitelesítő adatot vonj vissza és cserélj le. Egy későbbi törlés a Git előzményeit nem tisztítja meg.

Ellenőrzés után készíts helyi commitot.

```bash
git commit -m "Initial AI-generated WireGuard Twin lab release"
```

A GitHubon hozz létre üres, kezdetben privát repót a fenti névvel. Ne generáltass hozzá második README-t. Másold ki a saját repód SSH-címét. A következő parancs már feltöltést végez, csak saját döntésed után használd.

```bash
git remote add origin git@github.com:SAJAT_FELHASZNALO/pve-wireguard-twin.git
git remote -v
git push -u origin main
```

Ellenőrizd a fájllistát és az Actions futását. A csomag nem választ helyetted licencet. Nyilvánossá tétel előtt dönts a felhasználási feltételekről. A saját privát mentéseidet külön, titkosítva őrizd.
