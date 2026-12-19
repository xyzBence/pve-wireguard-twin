# Telepítési munkalap

Ments privát másolatot a repón kívül. A segítővel csak a szükséges mezőket oszd meg. Jelszó, token, QR-kód és kulcs ide sem kerülhet.

| Mező | Példa | Saját érték |
|---|---|---|
| Cél | új labor / mentés / költözés | |
| Helyi konzol elérhető | mindkét gép | |
| Elsődleges host, cím, CT, CT-IP | alpha, 10.44.8.10, 201, 10.44.8.20 | |
| Tartalék host, cím, CT, CT-IP | beta, 10.44.8.11, 203, 10.44.8.21 | |
| LAN és DHCP-tartomány | 10.44.8.0/24, .100–.199 | |
| Interfész a CT-ben | eth0 | |
| Átjáró és második pingcél | 10.44.8.1 és 10.44.8.2 | |
| VIP és VRID | 10.44.8.22, 51 | |
| Prioritás | 150 / 100 | |
| WG cím és UDP-port | 10.77.9.1/24, 51820 | |
| Kliens végpontja | vpn.example.org | |
| Régi porttovábbítás célja | visszaállításhoz írd fel | |
| DDNS mód | off / external / cloudflare | |
| SMTP mindkét gépről tesztelve | igen / nem | |
| Külső kliens és független belső cél | mobilnet, router | |
| Mentés helye és utolsó próba dátuma | privát nyilvántartásban | |

## Átadási napló

Minden sor mellé kerüljön időpont, tapasztalat és szükség esetén a következő teendő. Ami kimaradt, maradjon üresen.

- [ ] Két külön gép, helyes CT-k, nincs másik folyamatban lévő karbantartás.
- [ ] Mentés és visszaállítási lehetőség igazolva.
- [ ] Mindkét irányban hitelesített SSH és elérhető hálózati célok.
- [ ] Önálló VPN működik, egyező konfigurációk, a tartalék WG áll.
- [ ] Az ellenőrzés mindkét hoston lefutott. A generált fájlokat átnéztük.
- [ ] Egyetlen VIP-tulajdonos. Router UDP-szabály a VIP-re mutat.
- [ ] Mobilnetről a belső cél elérhető, a kézfogás friss.
- [ ] Szinkron eredménye, időzítők és a levelezés ellenőrizve.
- [ ] Tervezett átadás, visszaváltás és újraindítás egyesével tesztelve.
- [ ] Izolációs próba lezárva, mindkét gép elérhető, quorum rendben.
- [ ] A végleges állapot mentése elkészült és külön hálózaton visszaolvasható.

| Próba | Hiba kezdete | Új VIP-tulajdonos | Első sikeres külső kérés | Riasztás / helyreállás darab | Eltérés |
|---|---|---|---|---|---|
| Szabályos átadás | | | | | |
| WG-hiba | | | | | |
| Kábel bontása | | | | | |
| Visszatérés | | | | | |

Az üzenet időpontja a megfigyelés késleltetését is tartalmazza. A tényleges kieséshez a kliens utolsó és első sikeres kérését jegyezd fel.
