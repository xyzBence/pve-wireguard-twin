# Test Report · v0.1.0

## What the operator tested on the original system

The original deployment ran on two physical Proxmox hosts. When the operator stopped the primary service, the backup took over the virtual IP address and started WireGuard and the DNS updater. After a WireGuard failure, the logs showed that the primary resumed its role once the 300-second cooldown had expired.

The operator could still reach the LAN router through the VPN after disconnecting the primary host’s network cable. During the first test, the isolated host sent an extra alert and recovery email after reconnecting. The operator reported that the duplicate messages stopped after a change to the notification logic and a repeat of the cable test.

Only excerpts of some original source files were available when this release was developed. Version 0.1.0 uses a separate implementation. The earlier results do not establish how long a service interruption will last or guarantee notification delivery in this release.

## What we verified for this release

**All 13 automated tests passed on Python 3.12.**

| Area | Test coverage |
|---|---|
| Configuration generation | Generating configurations for both roles and rejecting invalid input |
| Monitoring | Classifying events, selecting which host sends alerts, handling recovery and isolation, and saving state |
| Synchronization | Handling failures and recovery, skipping identical files, rejecting the wrong sync direction and allowing valid peer changes |
| Supporting features | Composing email, checking the cooldown and testing DNS lookups with simulated data |

To repeat the checks, run the following commands from the root of the extracted project. The output directory `out-test` must not already exist.

```bash
sha256sum -c SHA256SUMS
python3 -m unittest discover -s tests -v
python3 render.py examples/site.toml out-test
bash -n tools/install.sh
bash -n tools/private-backup.sh
systemd-analyze verify src/twin-*
```

Look for `OK` in the Python test summary. Lines beginning with `ISOLATED` or `EVENT` describe simulated conditions. The `systemd-analyze verify` command performs a static check of the unit files. These checks do not install Proxmox, modify DNS records or send real email.

## Checks required before production deployment

**The following live tests were still outstanding when this release was prepared.** Run them in an isolated lab and record your results in the [test worksheet](WORKSHEET.md).

- Verify permissions and SSH access on both hosts.
- Run Keepalived’s built-in configuration check, review the firewall rules and confirm that VRRP advertisements can travel in both directions.
- Connect over cellular data and verify access to a service on the LAN.
- Confirm that test messages arrive via SMTP and that the DNS record updates when the public IP address changes.
- Simulate a synchronization failure and verify that synchronization resumes after recovery.
- Reboot each host separately and verify that the expected roles return.
- Restore the system on different hardware and verify that it works independently of the original hosts.
