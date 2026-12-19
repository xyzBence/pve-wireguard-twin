# PVE WireGuard Twin

**One VPN address, two Proxmox hosts.** If the primary host goes offline, a Debian LXC container on the second host can take over the same virtual IP address. Phones and laptops keep their existing server hostname, UDP port and server public key.

**Version** 0.1.0 · **Guide** English · **Runtime** Proxmox VE, Debian LXC, Python 3.11+, systemd · **Status** Preview release for lab validation

> **AI-generated code and documentation.** OpenAI ChatGPT / Codex reconstructed this project from configuration notes and test results collected while building a two-host homelab. The [test report](docs/TESTS.md) distinguishes observations from the original installation from checks performed on this generalized implementation. Test this release on an isolated network before deploying it.

[Start here](#start) · [Topology](#topo) · [Site settings](#site) · [Installation](#install) · [Router](#switch) · [Email](#mail) · [Backups](#backup) · [Troubleshooting](#debug) · [AI assistant instructions](AGENTS.md)

This README is in English. The companion guides, some console messages and the notification templates in v0.1.0 are in Hungarian. Where useful, this guide includes the exact text to look for.

## What the project does

| Feature | How it works | How to verify it |
|---|---|---|
| Virtual IP (VIP) | Keepalived moves one address between two running containers | Only one `eth0` interface owns the VIP |
| WireGuard | The MASTER starts `wg-quick@wg0` | Check for a recent handshake and open a LAN page over cellular data |
| Service failure | A node with repeated local failures steps aside temporarily | The peer takes the VIP and the failing node logs a 300-second cooldown |
| Connectivity checks | Each container probes the gateway and a second reliable LAN device | At least one target replies |
| Dynamic DNS | Use an existing service, the bundled Cloudflare updater or no local updater | The A record matches your current public IPv4 address |
| Configuration sync | The backup compares both `wg0.conf` files and validates changes before applying them | Look for `IDENTICAL` or `UPDATED` and check for overdue sync alerts |
| Notifications | Hungarian HTML and plain-text messages include timestamps, roles, faults, recovery and uptime | Send a test message, then verify a real failover and recovery |
| Hardware migration | A site file, generator, local backup script and restore procedure support rebuilding | Restore on an isolated network without relying on the original hosts |

The project protects the VPN entry point. A game server running exclusively on the failed host will still go offline. During testing, choose a LAN destination that will remain available independently of the primary, such as your router.

<a id="start"></a>
## 1. Choose your starting point

**Preserving a working installation?** Go directly to [backups](#backup). Avoid running the installer over an existing manual setup. The ZIP contains the software and instructions for rebuilding. You must separately preserve your current server private key, peers, DDNS credentials and site settings.

**Already have two prepared containers?** Follow the checklist below. Replace every sample address and container ID with the values for your site. The installer separates preflight checks, staging and activation so that copying files alone cannot start a second VPN.

**Starting from scratch?** Build a standalone WireGuard server and confirm that it works from outside your home network. The [baseline guide](docs/BASELINE.md) covers packages, addresses, NAT and keys. Return here once the baseline works.

**Working with an AI assistant?** Provide the source tree, [assistant instructions](AGENTS.md) and a sanitized copy of your [worksheet](docs/WORKSHEET.md). Ask the assistant to give one command at a time, name the exact host or container, explain the expected output and wait for confirmation. Never paste passwords, private keys or complete client profiles.

### Try it without a live server

Extract the ZIP on Linux and open a terminal in the directory containing `render.py`. This demo uses only example files. You need Python 3.11 or later and time zone data for `Europe/Budapest`. No pip dependencies are required.

```bash
python3 --version
python3 -m unittest discover -s tests -v
python3 render.py examples/site.toml out
diff -u out/primary/keepalived.conf out/backup/keepalived.conf
```

The tests should finish with `OK`. The generator should create two directories. An exit code of 1 from `diff` is expected because the source addresses, peers, priorities and router IDs differ. The output path must be new. If `out` exists, use a fresh name such as `out-02` throughout the example.

### Deployment checklist for a prepared pair

1. Make a separate backup and open a direct console on each Proxmox host.
2. Select two fixed container addresses and one shared VIP. Check DHCP and existing allocations.
3. Verify the primary VPN. Keep standalone WireGuard stopped on the backup. Both servers must share the same WireGuard identity and peer list.
4. Verify host-to-host SSH in both directions. Copy `examples/site.toml` outside the repository and edit the copy.
5. Generate both directories in one run. Use `primary` only on the primary host and `backup` only on the backup host.
6. Run preflight checks on both hosts, then stage with `--stage`. Activate Keepalived on the primary first.
7. Once the primary owns the VIP, start Keepalived on the backup. Confirm that only one node owns the address before editing the router rule.
8. Enable monitoring, synchronization and startup at boot. Run a controlled test, then back up the working installation.

<a id="topo"></a>
## 2. How traffic reaches your LAN

```mermaid
flowchart TD
    C["Phone or laptop"] -->|"vpn.example.org UDP 51820"| R["Router"]
    D["DNS A record"] -.-> C
    R -->|"Port forwarding"| V["VIP · 10.44.8.22"]
    V -->|"Normal operation"| A["alpha · CT 201 · .20"]
    V -.->|"On failover"| B["beta · CT 203 · .21"]
    A <-->|"VRRP · IP 112"| B
    A --> L["Local network"]
    B --> L
    H["beta host"] -->|"SSH pull"| P["alpha host"]
    H -->|"pct"| B
    P -->|"pct"| A
```

The router forwards one public UDP port to the VIP. The active container holds that address alongside its own permanent LAN address. When the peer takes over, the router rule stays in place. Clients continue to use the same DNS name. Both containers need the same WireGuard server private key so that clients can authenticate either one.

The hosts do not replicate active WireGuard sessions, NAT mappings or TCP state. A client may need a fresh handshake. A browser refresh may succeed even if a long-running file transfer stalls. Plan for a short interruption.

### Four types of internal addresses

| Address | Example | Where to configure it |
|---|---|---|
| Proxmox management | `10.44.8.10` and `10.44.8.11` | Physical host network settings |
| Permanent container addresses | `10.44.8.20/24` and `10.44.8.21/24` | Proxmox → CT → Network → eth0 |
| Floating address | `10.44.8.22/32` | Keepalived only. Never assign it permanently to either CT |
| VPN gateway | `10.77.9.1/24` | The Interface section of `wg0.conf` in both containers |

Your public address is a separate, external value. Inbound access requires a reachable public IPv4 address, a matching NAT rule and a path that permits UDP. If your ISP uses carrier-grade NAT, DDNS alone cannot make your router reachable from the internet.

## 3. Requirements and limitations

- Two physical Proxmox VE hosts, each with a local Debian LXC container ready to start. The examples use distinct hostnames `alpha` and `beta`.
- A shared LAN or VLAN with direct unicast VRRP between the container addresses. Allow **IP protocol 112** between those two peers. This is an IP protocol number, not a TCP or UDP port. Keep VRRP off the WAN.
- Each container needs systemd, access to kernel WireGuard support and permission to add addresses, send probes and create a WireGuard interface in its network namespace.
- The example targets a home IPv4 VPN with individual host routes per client. IPv6 /128 peer entries can be retained. Health checks, VIP handling and DDNS target IPv4. Site-to-site prefixes require a separate validation and routing plan.
- Two local ICMP targets that are consistently online. A gateway and a managed switch work well. Avoid laptops that sleep or move between networks.
- Verified, noninteractive SSH in both directions between the hosts. This design assumes mutual administrative trust. A compromise of root on one host may put the other at risk.
- A separate WireGuard client profile for each device. Avoid sharing one private client key between devices that connect simultaneously.

### Quorum and cold starts

Keepalived in the containers decides which node serves the VPN. Corosync manages Proxmox cluster quorum independently. In a two-vote cluster without an external voter, a surviving host may lose quorum. A running CT can still take over the VPN, but a host booting alone may be unable to start its CT. Setting `pct set … --onboot 1` does not override quorum.

The package leaves cluster votes unchanged and does not configure forced quorum or Proxmox HA resources. After a power outage, check quorum, both containers and VIP ownership separately. If a standalone cold start is essential, plan independent voting and fencing before relying on that scenario.

### Network partitions and dual MASTER

Probing the router and switch catches many cable failures. If only VRRP traffic is blocked while both containers can reach the gateway, both may become MASTER. Monitoring may detect the conflict but cannot physically prevent it. Restrict VRRP to the two designated peers on a trusted LAN. See [troubleshooting](#debug) for recovery.

<a id="site"></a>
## 4. Configure your site

The example uses `10.44.8.0/24` with a DHCP pool of `.100–.199`. All static addresses and the VIP sit outside the pool. Adapt the address plan to your router first. Avoid pinning the VIP to one MAC address.

**Primary host · root shell · extracted repository directory**

```bash
umask 077
cp -n examples/site.toml /root/twin.toml
nano /root/twin.toml
```

| Field | What to enter | Common mistake or symptom |
|---|---|---|
| `network` | LAN network address and prefix | One or more addresses fall outside the subnet |
| `vip` | An unused IPv4 address excluded from DHCP | Alternating responses from different MAC addresses |
| `gateway` and `switch` | Two distinct addresses reachable by ping from both containers | Both containers stay in FAULT |
| `vrid` | A VRRP identifier unused by other groups on this segment | Unexpected advertisements in the logs |
| `interface` | LAN interface inside the CT, usually `eth0` | Entering `vmbr0` or the display label `eth0@if…` |
| `vpn` | WireGuard server address with prefix | Entering the network address instead of the server address |
| `port` | WireGuard listening port, also used externally in this guide | Different ports on the two servers |
| `endpoint` | Plain DNS hostname | Including `https://` or `:51820` |
| `timezone` | Time zone for email, such as `Europe/Budapest` | Missing tzdata on the host |
| `ddns` | `off`, `external` or `cloudflare` | Two updaters writing to the same record |
| `external_unit` | Full name of an existing long-running systemd service | A oneshot service immediately becomes inactive |
| `mail` | Start with `false` and use `true` once msmtp works | With mail disabled, only local logs are available |
| `sender` and `recipient` | Real addresses in your private file only | Hosts send to different recipients |
| `node` | Output of `hostname -s` on the physical host | Using the container hostname |
| `host` | Proxmox management address | SSH connects to a guest |
| `ct` | Local LXC ID | Proxmox looks for a container on the wrong host |
| `ip` | Permanent LAN address of the container without a prefix | Using the VIP for both containers |
| `priority` | A higher value for the primary | The backup wins during normal operation |

The generator checks for address conflicts, overlapping IPv4 networks, invalid IDs, priority errors and several formatting issues. It cannot inspect your DHCP leases or actual MAC addresses offline.

## 5. Identify your consoles and check the network

**A** is the primary Proxmox host. **B** is the backup Proxmox host. **CT-A** runs on A and **CT-B** runs on B. Run `pct` on the physical host. Replace the sample IDs `201` and `203` throughout. Never paste the `root@…#` shell prompt.

**Run separately on each host**

```bash
hostname -s
pct list
ip -br -4 addr
python3 --version
systemctl list-timers --all | grep -Ei 'twin|wireguard|monitor' || true
crontab -l 2>/dev/null | grep -Ei 'failover|wireguard|keepalived' || true
```

For a cluster, also run `pvecm status` and `ha-manager status`. Document and disable any previous cron job that starts or stops the containers before migrating. Only one controller should manage failover.

Run `pct config 201` on **A** and `pct config 203` on **B**. Check for distinct MAC addresses, distinct fixed IPv4 addresses, the correct gateway and bridge. If you cloned a backup, isolate the clone before its first boot or change its IP and disable cloned WireGuard and DDNS startup first. Check machine IDs and SSH host keys. Both containers intentionally share the WireGuard server identity, but each should have its own SSH host keys.

**Check the VIP on B before starting Keepalived**

```bash
pct exec 203 -- arping -D -I eth0 -c 5 10.44.8.22
pct exec 203 -- ping -c 3 -W 1 10.44.8.20
pct exec 203 -- ping -c 3 -W 1 10.44.8.1
pct exec 203 -- ping -c 3 -W 1 10.44.8.2
```

Expect zero replies for the VIP and positive responses from all three ping targets. Repeat in the other direction with the appropriate addresses and CT ID. A silent ARP probe cannot rule out a powered-off device that already uses the address.

## 6. SSH, permissions and packages

Both hosts need `openssh-client`, `python3` and `tzdata`. For email, add `msmtp` and `ca-certificates`. Read the APT transaction summary before proceeding. Stop if it proposes removing Proxmox packages.

**Inside each Debian CT**, for example after running `pct enter 201` on A

```bash
apt-get update
apt-get install --no-install-recommends keepalived wireguard-tools iproute2 iputils-ping iputils-arping iptables python3 ca-certificates curl
```

On a fresh CT, check that Keepalived and any sample VPN are inactive. Back up an existing system using the [migration guide](docs/RECOVERY.md) before making changes. Type `exit` to return to the host shell.

**On the receiving host’s own console**, check its ED25519 fingerprint.

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

**From A to B**, accept the fingerprint only if it matches the value displayed directly on B. In this example B is `10.44.8.11`. Repeat from B to A using `10.44.8.10`. Use an administrator-managed SSH key and keep host key checking enabled.

```bash
ssh -o HostKeyAlgorithms=ssh-ed25519 root@10.44.8.11 hostname
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=4 root@10.44.8.11 'hostname -s; pct status 203'
```

The first command establishes trust. The second fails if authentication would require a password. Resolve administrative SSH access before proceeding. Never copy a private SSH key from one host to the other. Consider a restricted command gateway for a new deployment. This reference implementation uses direct root SSH, so restrict access to the management network with firewall rules.

<a id="install"></a>
## 7. Generate and install the files

Start with two locally tested WireGuard containers. Both should have identical `wg0.conf` files with at least one configured client. The primary may be serving a standalone VPN. Keep WireGuard and the DNS updater stopped on the backup. If you have not reached this point, follow the [baseline guide](docs/BASELINE.md) first.

### 7.1 Generate both packages in one place

**Host A**, from the extracted directory after editing your private site file

```bash
umask 077
python3 -m unittest discover -s tests -v
python3 render.py /root/twin.toml /root/twin-build
ls -l /root/twin-build/{primary,backup}/keepalived.conf
diff -u /root/twin-build/{primary,backup}/keepalived.conf
```

Both configurations should have the same `virtual_router_id`, VIP, scripts and three health checks. Each node sends advertisements to the other container’s permanent address. Both intentionally use `state BACKUP`. The higher priority makes A the preferred MASTER.

**From A**, transfer only the backup folder to B. The command stops if the destination directory already exists. If SCP fails halfway through, inspect the remote directory before retrying.

```bash
ssh -o StrictHostKeyChecking=yes root@10.44.8.11 'mkdir -m 700 /root/twin-backup' &&
scp -o StrictHostKeyChecking=yes /root/twin-build/backup/* root@10.44.8.11:/root/twin-backup/
```

The generated files contain internal addresses and may include email addresses. Keep them outside the repository. The generated `site.json` contains no private key. Store secrets in their designated local files.

### 7.2 Run preflight checks without starting services

**Host B**

```bash
cd /root/twin-backup
bash install.sh
```

**Host A**

```bash
cd /root/twin-build/primary
bash install.sh
```

Look for `Ellenőrzés kész` (“Check complete”). If it is missing, review the last successful step. Verify the hostname, CT ID, IP address, installed packages, `wg0.conf` and any optional DDNS or SMTP prerequisites. Review output from `bash -x install.sh` before sharing it because it may reveal site details.

### 7.3 Stage the installation

**Host B first, then host A**, each in its own directory from the previous step

```bash
bash install.sh --stage
```

The last line should say `STAGED`. The installer copies the host programs to `/opt/twin` and places the agent and `/etc/twin.json` inside the CT. It stages the Keepalived configuration as `twin.pending` and checks configuration syntax, network prerequisites and LAN connectivity. Router settings and monitoring timers remain unchanged.

Staging stops on conflicts and does not automatically roll back partially completed installations. For example, if `twin.pending` already exists and the NAT check failed, correct NAT and repeat the following checks on the affected container. Identify which step created an existing file before removing anything.

```bash
pct exec 203 -- keepalived -t -f /etc/keepalived/twin.pending
pct exec 203 -- /usr/local/sbin/twin-agent network && echo NETWORK_OK
pct exec 203 -- /usr/local/sbin/twin-agent connectivity && echo LAN_OK
```

The example uses B. Repeat on A with ID `201`. A successful Keepalived check may produce no output. For a `script_security` error, inspect the executable and all parent directories. Root should own them and no group or other user should have write permission along the agent path.

### 7.4 Activate the pair for the first time

**Use an independent management connection.** Entering BACKUP can stop the VPN. Keep a direct console open and leave Keepalived stopped on B. If you use an external DDNS updater, disable its independent startup and any old timer on both sides. Retain the service definition.

**Host A**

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

Check the following on A before continuing.

- The CT has its fixed address and the VIP ending in `.22/32`.
- `wg0` has the expected VPN address. The fields `vip`, `healthy`, `network` and `connectivity` are all `true`.
- Both `keepalived` and `wg` are active. DDNS should report `off` when disabled.
- The log shows a transition to MASTER without repeated rapid role changes.

Leave B stopped if any check fails. Startup may require several successful network probes. Allow another 15 seconds if appropriate, then use the [troubleshooting guide](#debug).

**Host B**, if tcpdump and nsenter are available

```bash
timeout 10 nsenter -t "$(lxc-info -n 203 -pH)" -n tcpdump -ni eth0 -c 5 'ip proto 112 and src host 10.44.8.20'
```

Advertisements should come from CT-A’s permanent IP. The example uses VRID 51 and priority 150. If the packets never reach the interface, check the bridge, VLAN and filtering of IP protocol 112. Successful ping alone does not establish that VRRP can pass.

**Host B, only after verifying A**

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

On B, expect `vip=false`, `keepalived=active`, `wg=inactive`, `healthy=null` and only its permanent LAN address. Here `null` means the inactive VPN was exempt from active-service checks. If B also claims the VIP, stop Keepalived on B and investigate. Leave the router unchanged.

**Enable CT startup on each host separately**

```bash
# On host A
pct set 201 --onboot 1
```

```bash
# On host B
pct set 203 --onboot 1
```

Keepalived now starts at boot in both containers. A running `wg-quick@wg0` unit may still show `disabled` because the role handler starts it. That is expected.

<a id="switch"></a>
## 8. Configure the router and verify a real client connection

Save a screenshot or export of the original forwarding rule in a private location. Edit the existing rule if possible. Avoid leaving two destinations enabled for the same external port.

| Field | Example |
|---|---|
| Protocol | UDP |
| External port | 51820 |
| Internal destination | 10.44.8.22 |
| Internal port | 51820 |
| Source | Permit the client source addresses required by your firewall policy |

Keep management interfaces, SSH and VRRP off the public internet. Exclude the VIP from DHCP even when both containers are stopped. Some routers remember the destination MAC address. If inbound connections fail only after a takeover, inspect the router’s neighbor table and static IP/MAC bindings.

### Test from a phone

1. Turn off Wi-Fi and use cellular data.
2. Activate a known working profile. Look for a recent handshake and increasing received bytes.
3. Refresh a LAN service independent of A, such as your router or B’s administration page if authorized. Confirm the browser makes a fresh request.
4. Leave the profile enabled during failover. Record the last successful request before the interruption and the first successful one afterward.
5. Repeat on external Wi-Fi and your home Wi-Fi. Reaching the public endpoint from home may require NAT loopback or internal DNS configured for local clients.

### When the client LAN and home LAN use the same subnet

If both networks use the same /24, first check whether WireGuard completes a handshake. If it does not, check DDNS, the UDP port and the current endpoint. Ordinary browsing can work over a split tunnel even when the VPN is down.

For one remote server, consider a specific /32 route. To direct an entire overlapping /24 through the tunnel, the example client could use `AllowedIPs = 10.77.9.0/24, 10.44.8.0/25, 10.44.8.128/25`. The more specific prefixes may override local routes, potentially cutting off a local printer, DNS server or router. Simple routing cannot distinguish two devices at the same address. Renumbering one LAN is often the durable solution. On the server, keep each peer’s own VPN address in its entry.

## 9. Dynamic DNS for a changing public IP

Choose exactly one mode before generating the packages.

**`off`** works for a static endpoint or when a router or separate system already handles DNS. Use this for your first lab run.

**`external`** keeps an existing updater. The service named in `external_unit` must exist on both CTs and remain running. Check for competing cron jobs, timers and duplicate updaters. The `systemctl disable` command removes independent startup links while retaining the service file. The role handler starts the service on promotion to MASTER and stops it on demotion.

**`cloudflare`** uses the bundled Python updater. Create a DNS-only A record in advance and disable proxying. Restrict the API token to the required zone and permissions. The updater queries `https://api.ipify.org` every two minutes, so that service sees your outgoing IP address. If the address differs from the record, the updater rechecks VIP ownership before changing the Cloudflare record.

**Inside both containers**, create a local credentials file using the [example structure](examples/twin-cloudflare.json.example). For a new installation, run the following.

```bash
umask 077
test -e /etc/twin-cloudflare.json || touch /etc/twin-cloudflare.json
chmod 600 /etc/twin-cloudflare.json
nano /etc/twin-cloudflare.json
```

After staging, run `/usr/local/sbin/twin-ddns` inside the CT without arguments for a read-only check. Expect `MATCH` or `CHANGE NEEDED`. The service handles `--live` mode. Verify the public A record independently. An active DDNS service alone cannot prove that the name resolves correctly. Clients may need to resolve the endpoint again after an IP change. Never email tokens or share them with an AI assistant.

<a id="mail"></a>
## 10. Hungarian email notifications

Each host stores its own SMTP settings in `/etc/msmtprc`. You can reuse a working default `msmtp` account. The [example](examples/msmtprc.example) uses Gmail SMTP. Choose an authentication method enabled for your account. Keep any app password in the local configuration only and revoke it if exposed. The monitor sends through `msmtp -a default`. Check ownership and permissions on both hosts.

```bash
stat -c '%U:%G %a' /etc/msmtprc
```

Expect `root:root 600`. If the file is missing, copy the example to the host, restrict its permissions and edit it locally outside the repository. Investigate AppArmor denials in the relevant logs. Keep host-wide protection enabled.

**First, run these checks on both hosts without sending mail**

```bash
python3 /opt/twin/monitor.py --local
python3 /opt/twin/monitor.py
```

The first command reads only the local CT. The second queries both containers in parallel. For `OK`, both hosts should agree on the roles. For `UNKNOWN`, check SSH and agent availability first.

**Send one real message from each host** if you generated the configuration with `mail = true`.

```bash
python3 /opt/twin/monitor.py --test-mail
```

To enable mail later, set `site.mail` to the JSON boolean `true` in `/opt/twin/site.json` on both hosts. Check the sender and recipient and update the private TOML file too. The hosts send the messages. Each includes plain-text and HTML versions. Open the [HTML preview](docs/mail-preview.html) to see the layout.

### Which host sends each message?

| Situation | Intended sender |
|---|---|
| Backup takes the VIP | B |
| B becomes unavailable while A is active | A |
| Persistent synchronization failure | B |
| Both containers own the VIP | A if it can query both sides |
| Recovery | The owner recorded locally for the previous incident |

Most changes require two matching samples. Incomplete information requires three. If an isolated host cannot reach either LAN probe target and its peer status is unknown, it suppresses the extra local alert. The hosts maintain independent event records. Asymmetric failures, restarts or multiple faults can still cause delayed, repeated or missing messages. A crash between SMTP acceptance and saving local state can also cause a duplicate.

Delivery time includes the monitoring interval, any SSH timeout, SMTP processing and mail-provider delays. Incident duration measures the interval between observed states. Measure actual service interruption from client requests.

## 11. Enable synchronization and monitoring timers

**On B**, compare the source and destination first.

```bash
python3 /opt/twin/sync.py
```

`IDENTICAL` is the expected result. Investigate `DIFFERENT` during initial installation. You might be trying to combine unrelated server identities. The validator rejects changes to interface settings before the peer list and rejects an empty peer list. Schedule server key rotation as separate maintenance.

**Host B, once A is confirmed as the authoritative source and preflight checks pass**

```bash
systemctl enable --now twin-sync.timer
systemctl start twin-sync.service
journalctl -u twin-sync.service -n 12 --no-pager
```

**Run separately on A and B**

```bash
systemctl enable --now twin-monitor.timer
systemctl start twin-monitor.service
systemctl list-timers 'twin-*' --all --no-pager
journalctl -u twin-monitor.service -n 10 --no-pager
```

The monitor waits 30 seconds after each run and the sync job waits 60 seconds. Add the execution time to estimate the full interval. A `oneshot` service is normally inactive between runs. Its timer should remain active. Each monitoring cycle sends at most one queued message. Failed deliveries use increasing retry delays up to one hour. Local state and the last 100 transitions are stored in `/var/lib/twin/state.json`.

### Add or revoke a client

1. Manage peers on the primary CT. With PiVPN, use `pivpn -a` to add and `pivpn -r` to revoke. Confirm the selected profile.
2. Show the QR code only to the intended owner. It contains private credentials. Give each new device its own profile.
3. While B is on standby, check the `twin-sync.service` log. Expect `UPDATED` on the first run after a change, followed by `IDENTICAL`.
4. Check the active peer list on A and confirm that the stored configuration on B matches. The command `wg show wg0 peers | wc -l` gives a count. Equal counts can hide different peers.
5. During the next controlled takeover, confirm the new profile works and the revoked profile can no longer connect.

**Emergency revocation.** While B is active, automatic synchronization defers replacement of the backup configuration. A revoked client could still have access there. Use an independent console to identify the active server. If necessary, temporarily close the router’s VPN port until you have verified both servers. Restoring an old backup can also reintroduce a revoked peer.

Only the server configuration file is synchronized. Client `.conf` files, PiVPN’s client database, QR codes, Keepalived settings, SMTP credentials and DDNS secrets require separate maintenance. Before making B the permanent primary, update its administrative records.

### How changes are applied

1. B compares SHA-256 checksums of the local and remote configurations over verified SSH. Matching files require no temporary copy.
2. For a mismatch, the new version passes through a root-only temporary file into `/etc/wireguard/twin-new.conf` on the backup. The job rechecks the source and target.
3. The agent compares interface directives, checks peer fields and validates /32 or /128 routes. It removes the listening port from the output of `wg-quick strip` and loads the result into a temporary WireGuard interface that stays down.
4. If the VIP or `wg0` is active, the agent defers replacement. Otherwise it retains the previous file as `wg0.conf.previous` inside the CT and renames the new file into place.
5. Failed or deferred operations appear as failures in systemd. Three consecutive unhealthy monitor cycles during normal VPN operation can trigger a separate alert. During an active outage, the monitor suppresses secondary sync warnings. The next sync run can retry a deferred update.

## 12. Test plan

Proceed only after observing the expected result for the previous step. Before each transition, confirm local console access, keep the original router rule available and maintain a separate backup. Open B’s management interface directly rather than through A.

| Step | Test | Expected result | If something goes wrong |
|---|---|---|---|
| 1 | Dry-run both monitors | Both report `OK`, exactly one VIP owner | Correct hostnames or permissions |
| 2 | Send a test email from each host | Two distinguishable messages arrive | Troubleshoot SMTP separately |
| 3 | Restart CT-B | B returns to standby | Stop Keepalived on B if it takes over unexpectedly |
| 4 | Stop Keepalived gracefully on A | B holds the VIP and serves the VPN | Restart Keepalived on A after checking B |
| 5 | Stop only WireGuard on A | Repeated failed checks, takeover by B and temporary cooldown on A | Avoid starting both VPNs manually |
| 6 | Add and revoke a test peer | Both changes reach B | Follow emergency revocation guidance if they differ |
| 7 | Check cellular access, DNS and handshake | An independent LAN service responds | Check the router, DNS and UDP forwarding |
| 8 | Perform a planned physical isolation test | B takes over, A returns and quorum recovers | Reconnect the cable immediately if anything unexpected happens |
| 9 | Restore on separate hardware in isolation | Console access, correct routes and one VIP owner | Keep the test network isolated |

**Controlled failover · host A**

```bash
pct exec 201 -- systemctl stop keepalived
```

**Host B** — repeat after a few seconds.

```bash
pct exec 203 -- /usr/local/sbin/twin-agent status
pct exec 203 -- journalctl -b -t twin -n 12 --no-pager
python3 /opt/twin/monitor.py
```

Allow at least two full monitoring cycles for email confirmation. Record the incident ID and the first successful cellular request after takeover. Restoring A before confirmation may correctly suppress an alert.

**Restore the primary · host A**

```bash
pct exec 201 -- systemctl start keepalived
```

Check both containers’ addresses and cellular access. If the same host tracked the full incident, the recovery message should carry the original incident ID.

**Simulate a WireGuard-only failure on A after confirming the backup works**

```bash
pct exec 201 -- systemctl stop wg-quick@wg0
```

The service check runs every five seconds. Three consecutive failed active checks put the affected CT into a 300-second cooldown. Recovery also requires successful checks and a new election. A persistent fault may cause repeated attempts to reclaim the VIP. If that happens, stop Keepalived on the faulty node and repair the underlying issue. Scheduling, CPU load and client behavior all affect the observed downtime.

**Reserve physical isolation tests for a maintenance window.** Check `pvecm status`, `ha-manager status`, running backups, migrations, NAS writes and the actual network path first. Cluster HA or a watchdog managing other resources could cause a reboot or other side effects. If you have not established the risks, use the controlled test only. Disconnecting an entire host affects every service using that link as well as cluster communication. After the test, reconnect the cable and verify quorum and VIP ownership. A successful cable test covers only one failure mode.

## 13. Detection and recovery timing

| Check | Interval | What it checks | Threshold or behavior |
|---|---:|---|---|
| WG_NETWORK | 3 s | Fixed address, carrier, IPv4 forwarding, NAT and configuration file | 3 failures to fail, 2 successes to recover |
| WG_CONNECTIVITY | 3 s | Parallel gateway and switch probes | 2 failures to fail, 3 successes to recover |
| WG_SERVICE | 5 s | WireGuard unit, address, port and peers while holding the VIP | 300-second cooldown after 3 failed internal checks |
| VRRP | 1 s | Peer advertisements | Keepalived manages the election |
| Host monitor | Runtime + 30 s | Roles, faults and reachability | 2 matching samples, 3 for UNKNOWN |
| Sync | Runtime + 60 s | Primary and backup server files | Deferred while the backup is active |
| Built-in DDNS | Successful check + 120 s | Public IPv4 and Cloudflare A record | systemd restarts the updater on failure |

`WG_SERVICE` allows the standby VPN to remain stopped while it has no VIP. An active interface and the correct port cannot confirm external forwarding. Combine local checks with a real external client and review the logs on both hosts.

<a id="backup"></a>
## 14. What to preserve before replacing your hardware

**The ZIP provides the software for rebuilding.** To keep existing clients working after a hardware change, preserve the server key, peer definitions, preshared keys, addresses and public endpoint. Only publish sanitized examples on GitHub.

| Backup layer | Contents | Where to keep it |
|---|---|---|
| Source package | Repository, templates, documentation and tests | GitHub or separate cloud storage |
| Private site settings | Your TOML file, address plan, router export and migration notes | Encrypted, versioned storage |
| Proxmox hosts | Monitor, timers, event state and msmtp settings | A separate encrypted archive from each host |
| Both containers | WireGuard, PiVPN, DDNS, Keepalived, NAT and system files | A verified encrypted backup destination |
| Client profiles | Private client files and QR codes if retained | Separate encrypted storage |
| Recovery credentials | Passwords, essential keys and multi-factor recovery codes | A password manager or offline copy separate from the backups |

### Quick backup for current or earlier installations

Run the following from the repository root on the appropriate host, substituting its local CT ID. The script also looks for known files from the earlier monitor implementation. Review the list if you use custom paths. It reads the running configuration without changing the services.

```bash
# On host A, using your own CT ID
bash tools/private-backup.sh 201
```

```bash
# On host B, using your own CT ID
bash tools/private-backup.sh 203
```

GnuPG prompts locally for a passphrase. The script then checks that it can read the archive. **This covers host additions only.** Create separate Proxmox backups of both containers. Review the [recovery manual](docs/RECOVERY.md) before retiring the old machines. Verify the passphrase, archive readability and a complete test restore.

<a id="debug"></a>
## 15. Troubleshooting

### Both nodes are MASTER or two MAC addresses answer for the VIP

1. Open a direct console on each host. Inside each CT, inspect `ip -4 -br addr` and `journalctl -b -u keepalived`.
2. If the primary is healthy and owns the VIP, stop Keepalived on B. Verify B releases the address and stops WireGuard.
3. Check VRID, source and destination addresses, bridge and VLAN. Inspect IP protocol 112 in both directions.
4. Fix the network issue before restarting Keepalived on B. Confirm B actually returns to STANDBY.

### The VPN indicator is green but the phone cannot reach the LAN

Inside the active CT, check `wg show wg0 latest-handshakes` and `wg show wg0 transfer`. Redact public client identifiers before sharing output. If the handshake is stale, check the A record, DNS-only mode, UDP port and router destination. With a fresh handshake, inspect client routes, IPv4 forwarding, NAT, the FORWARD chain and the destination firewall. Try a known TCP service if ping is blocked.

### An old address remains assigned or you see “Address already assigned”

`pct config` shows persistent settings. `ip addr` shows the running network state. A manually added secondary address can conflict with a live network update. Removing a primary address can also remove secondary addresses. Compare both views from a local console. If the saved address is correct, the peer is confirmed to be serving traffic and the CT has no active work, schedule a container restart and verify the resulting route.

### Keepalived is running but neither node serves the VPN

```bash
# Inside the affected CT
journalctl -b -u keepalived -n 60 --no-pager
journalctl -b -t twin -n 30 --no-pager
systemctl is-active keepalived wg-quick@wg0
/usr/local/sbin/twin-agent status
/usr/local/sbin/twin-agent network && echo NETWORK_OK
/usr/local/sbin/twin-agent connectivity && echo LAN_OK
```

`blocked=true` indicates an earlier service failure. The value in `/run/twin-block` uses a monotonic clock and cannot be interpreted as a calendar timestamp. Avoid deleting it automatically. Check that the WireGuard configuration contains at least one authorized peer. If your deployment uses an equivalent native nftables rule, adapt the sample `network()` function to your local rule set.

### Missing or repeated email

On the affected host, check `journalctl -u twin-monitor.service` and `systemctl list-timers 'twin-*'`. The `--test-mail` flag sends real mail. The `--local` flag collects local data only. Compare the topology reported by both hosts. During a partition, neither host can reliably confirm what the other has sent. Deleting `state.json` discards queued messages and incident identifiers. Back it up before any reset.

### Configuration sync fails or falls behind

On B, check `systemctl status twin-sync.timer`, `journalctl -u twin-sync.service -n 30` and `python3 /opt/twin/sync.py`. Differences can persist intentionally while B serves the VPN. If A is unreachable, avoid automatically reversing the sync direction. Review A’s latest state and recent revocations after recovery. Identical `wg0.conf` files do not establish that the PiVPN client databases match.

### The Proxmox web interface is unreachable

Open the other host’s management address directly. A remote console launched from the cluster UI may depend on the disconnected host. Use `pvecm status` to check membership. Losing one vote in a two-vote cluster can restrict writes. Restore communication and confirm quorum. Avoid forcing changes to the expected vote count.

## 16. Return to a standalone VPN

Plan for a brief interruption. Open local consoles and record the original router destination. Stop the monitoring timers on both hosts and the sync timer on B. Confirm no synchronization job is still running. Identify the current VIP owner before disabling services.

1. Verify the primary configuration. On B, run `pct exec 203 -- systemctl disable --now keepalived`.
2. On A, run `pct exec 201 -- systemctl disable --now keepalived`. This removes the VIP and may interrupt the VPN.
3. Start standalone WireGuard on A with `pct exec 201 -- systemctl enable --now wg-quick@wg0`. Verify service status and the server address.
4. Point the UDP forwarding rule at CT-A’s permanent LAN address. Keep one DDNS updater. The built-in updater requires VIP ownership before writing, so return to a router-based or external updater for standalone use.
5. Test over cellular data and archive the configurations. Retain the keys until you have verified client access.

## 17. Repository map and maintenance

| File | Purpose |
|---|---|
| [render.py](render.py) | Generate both deployment packages from a single TOML file |
| [tools/install.sh](tools/install.sh) | Check host and CT prerequisites and stage files |
| [src/agent.py](src/agent.py) | Check CT health, handle role changes and validate incoming sync updates |
| [src/monitor.py](src/monitor.py) | Track events, select the sender, queue messages and schedule retries |
| [src/report.py](src/report.py) | Generate Hungarian HTML and plain-text email |
| [src/sync.py](src/sync.py) | Pull the server configuration from A to B |
| [src/ddns.py](src/ddns.py) | Update Cloudflare DNS when enabled |
| [tools/private-backup.sh](tools/private-backup.sh) | Create a local encrypted archive of host files |
| [tests/test_twin.py](tests/test_twin.py) | Run offline tests |
| [docs/RECOVERY.md](docs/RECOVERY.md) | Back up, migrate hardware and restore |
| [docs/PUBLISH.md](docs/PUBLISH.md) | Prepare the GitHub description and review files before publication |

Track local changes in a separate version. Record the working state before each upgrade. Generate fresh output in a lab, compare the files and start with the standby node. Verify one side before changing the other.

## 18. Technical references

- [Proxmox VE – Linux Container Toolkit](https://pve.proxmox.com/pve-docs/pct.1.html)
- [Proxmox VE – Cluster Manager, quorum and QDevice](https://pve.proxmox.com/pve-docs/pvecm.1.html)
- [Proxmox VE – Backup and restore](https://pve.proxmox.com/pve-docs/chapter-vzdump.html)
- [Debian Bookworm – keepalived.conf(5)](https://manpages.debian.org/bookworm/keepalived/keepalived.conf.5.en.html)
- [WireGuard Quick Start](https://www.wireguard.com/quickstart/)
- [Debian – wg-quick(8)](https://manpages.debian.org/bookworm/wireguard-tools/wg-quick.8.en.html)
- [Cloudflare – Update a DNS record](https://developers.cloudflare.com/api/dns/records/methods/edit/)
- [Debian – msmtp](https://manpages.debian.org/bookworm/msmtp/msmtp.1.en.html)

## 19. Attribution and use

AI generated the code, documentation and examples from the operator’s observations in a working homelab. This independent project has no affiliation with the developers of Proxmox, WireGuard, Cloudflare or PiVPN. The package includes no third-party program binaries. Choose a license before publishing and document your own modifications. The `docs` directory contains release guidance and known limitations.

