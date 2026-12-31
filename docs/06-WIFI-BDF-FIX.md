# 6. Wi-Fi TX-power / BDF fix

**Applies to:** AAP321NK running **previous mainline OpenWrt builds (pre-v1.1, including the vendored `r0-c2c86ed` kernel)** or any unit where the automatic first-boot install did not run/fail. On **Release v1.1 and later (`r0-ee41c9d`+)**, `S09aap321nk-wifi-bdf` installs the vendor board files automatically on the first mainline boot before `ath11k` loads — no manual script and no extra reboot are required; verify with the checks in [Handoff verification §5.2](05-HANDOFF-VERIFY.md#52-verify-the-running-handoff-from-mainline-openwrt) and the pinned [handoff README — two methods](../vendor/handoff/README.md#first-boot-wifi-and-handoff-ack-two-methods). On this active-slot-B unit the manual fix (when needed) runs from mainline OpenWrt on slot A (`mtd18`), while the vendor `wifi_fw` volume lives in the restored stock slot B (`mtd19`, visible from mainline as `rootfs_1`).

**Symptom:** Wi-Fi range is far weaker than stock. 5 GHz is typically capped at **22 dBm** and 2.4 GHz at **27 dBm**, no matter what `txpower` is configured; attempts to set 30 dBm are accepted and silently clamped.

**Cause:** previous OpenWrt images ship the **generic upstream ath11k board files** (`board.bin` / `board-2.bin` from the `ath11k-firmware` package). Those files carry per-rate power/antenna limits for a generic board and clamp this board's radios.

**What the fix does:** the vendor's own board data is still on the unit inside the stock firmware's `wifi_fw` UBI volume (on `mtd19`). Vendor firmware selects the files by name because both radios report board id `0xff`:

| Radio | Firmware path | Vendor file in `wifi_fw` |
|---|---|---|
| 2.4 GHz (IPQ5018) | `/lib/firmware/ath11k/IPQ5018/hw1.0/board.bin` | `bdwlan.b24` |
| 5 GHz (QCN6122) | `/lib/firmware/ath11k/QCN6122/hw1.0/board.bin` | `qcn6122/bdwlan.b60` |

`tools/wifi-bdf-fix.sh` mounts the stock `wifi_fw` volume **read-only**, copies the vendor files into the mainline overlay as `board.bin`, removes `board-2.bin` (ath11k prefers that container when present), verifies each copy by MD5, and leaves the radio calibration (`ART`) untouched. It downloads nothing. It writes **not** to NAND.

> The script **attaches** the stock slot read-only if it is not already attached. It never runs `ubiformat`, `flash_erase`, or any write to `mtd19`. It detaches the slot again (and removes the temporary `ubiblock`) when it exits. Still confirm it is the only process touching the stock slot while it runs.

**Cable/port state for this whole page:** wired Ethernet cable on a router **LAN** port; laptop wired NIC on the router LAN (DHCP is fine); **no** cable move to WAN and **no** change to laptop Wi-Fi. If you just finished the stock-recovery runbook, complete **Switch 2 (WAN → LAN)** and the LAN reachability checks in [Ethernet port switching §12.4](12-PORT-SWITCHING.md#124-switch-2--wan--lan-before-sshhandoff-wi-fi-checks) first. If SSH stops answering after the `reboot` below, run `ipconfig /renew "<Ethernet>"` on the wired NIC (PowerShell) and wait 2–3 minutes; do not move the cable or touch Wi-Fi.

---

## 6.1 Check whether the unit has the bug

From the laptop, with the wired cable on a router **LAN** port and the wired NIC holding a LAN address (verified mainline: `192.168.1.1`, laptop `<laptop-lan-ip>/24`), SSH to the mainline side as `root@<unit-ip>` and read the current transmit power:

```sh
iwinfo phy1-ap0 info | grep -E 'Channel|Tx-Power'   # 5 GHz
iwinfo phy0-ap0 info | grep -E 'Channel|Tx-Power'   # 2.4 GHz
```

| Reading | Meaning |
|---|---|
| 5 GHz = **22 dBm**, 2.4 GHz = **27 dBm** | generic board data is active — apply the fix |
| 5 GHz = **30 dBm**, 2.4 GHz = **30 dBm** | vendor board data already active — nothing to do |

If an interface is missing, that radio is disabled. Previous builds (including the vendored `r0-c2c86ed` kernel) can have **both radios disabled** on a fresh overlay, so there may be no Wi-Fi at all until enabled; Release v1.1+ applies its first-boot wireless defaults automatically at `S98aap321nk-wifi-init`. On a previous build, enable the 5 GHz radio if needed:

```sh
uci set wireless.radio1.disabled=0
uci set wireless.default_radio1.disabled=0
uci commit wireless
wifi reload
```

(Do not publish your `/etc/config/wireless` or test-AP credentials; configure SSIDs/keys privately.)

---

## 6.2 Apply the fix (previous builds / manual fallback)

From the repository root on the laptop:

```sh
UNIT=root@<unit-ip>
scp -O tools/wifi-bdf-fix.sh "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/wifi-bdf-fix.sh'
```

`-O` selects the legacy SCP protocol, which the unit's dropbear/sshd setup accepted in the verified recovery.

Expected script output ends with `[ok]` lines (the block device numbers may differ on your unit):

```text
1) looking for the vendor 'wifi_fw' volume (stock slot)
   mtd18 (rootfs) is already attached as ubi0
   no wifi_fw on ubi0
   mtd19 (rootfs_1) -> ubi1
   found volume 'wifi_fw' = ubi1_1
  [ok]   mounted (squashfs)

2) locating the vendor board files
  [ok]   2.4 GHz: bdwlan.b24
  [ok]   5 GHz:   qcn6122/bdwlan.b60

3) installing
  [ok]   5 GHz board.bin installed (md5 verified)
  [ok]   2.4 GHz board.bin installed (md5 verified)
   originals backed up in /root/bdf-backup
```

The exact volume/UBI numbers (`ubi1_1`, etc.) depend on what is already attached; the `[ok]` lines and "originals backed up" are the parts that matter. The script is safe to re-run: the first backups in `/root/bdf-backup/` are never overwritten.

### Reboot is required

```sh
ssh "$UNIT" 'reboot'
```

`wifi reload` is **not** enough. The ath11k driver reads the board file only when it probes each radio at boot. After rebooting, the unit runs stock first and then hands off to mainline; allow about 2–3 minutes before connecting again.

**Keep the cable on router LAN and the wired NIC on DHCP for this reboot — there is no port switch.** The mainline LAN address (`192.168.1.1` on the verified unit) returns after the handoff. If SSH is not reachable after 2–3 minutes, check the wired adapter and renew its DHCP lease:

```powershell
Get-NetAdapter -Name "<Ethernet>" | Format-Table Name, Status, LinkSpeed
ipconfig /renew "<Ethernet>"
ping <unit-ip>
```

Do not move the cable to WAN and do not change or disconnect Wi-Fi. If mainline does not return at all, use the serial console to see whether stock booted and the handoff ran; see [Troubleshooting](07-TROUBLESHOOTING.md).

---

## 6.3 Verify after reboot

Wait for mainline to come back over the **same LAN cable/DHCP** (no port move), then check from the laptop:

```sh
ssh "$UNIT" 'md5sum /lib/firmware/ath11k/IPQ5018/hw1.0/board.bin \
                     /lib/firmware/ath11k/QCN6122/hw1.0/board.bin'
ssh "$UNIT" 'ls /lib/firmware/ath11k/IPQ5018/hw1.0/board-2.bin \
                    /lib/firmware/ath11k/QCN6122/hw1.0/board-2.bin 2>&1'
ssh "$UNIT" 'iwinfo phy0-ap0 info | grep -E "Channel|HT Mode|Tx-Power"'
ssh "$UNIT" 'iwinfo phy1-ap0 info | grep -E "Channel|HT Mode|Tx-Power"'
ssh "$UNIT" 'dmesg | grep -iE "board-?data|board-?2|board\\.bin|failed to.*bdf" | tail -5'
```

Verified on this unit after the BDF fix + reboot:

| Check | Result |
|---|---|
| 2.4 GHz `IPQ5018/hw1.0/board.bin` MD5 | `3504453c13ef7391bd0c214d97496609` |
| 5 GHz `QCN6122/hw1.0/board.bin` MD5 | `f25d8228794fb1466310ee0f53271888` |
| `board-2.bin` (both radios) | absent (`No such file or directory`) |
| `phy0-ap0` | Master, **Channel 1 (2.412 GHz), HE20, Tx-Power 30 dBm** |
| `phy1-ap0` | Master, **Channel 36 (5.180 GHz), HE80, Tx-Power 30 dBm** |
| dmesg board-data errors | none |

Going from 22 dBm to 30 dBm on 5 GHz is +8 dB, about **6× the radiated power**; 2.4 GHz doubles from 27 to 30 dBm.

### Expected radio behaviour worth knowing

- **160 MHz on channel 36 is not broken, just slow to start.** A 160 MHz channel on ch36 spans ch36–64, which includes DFS channels 52–64. The AP must complete a ~60 s radar check; during that time it is silent (`Tx-Power: 0 dBm`, SSID not yet broadcast), then comes up at full power by itself. The verified unit uses **80 MHz on ch36**, which starts immediately.
- **160 MHz on channel 149 and above is not allowed** (the regulatory database marks those channels `NO_160MHZ`). Selecting 160 MHz there leaves the radio silent. Use 80 MHz or a lower channel.
- Previous builds may ship both radios **disabled** and require enabling them plus your own SSID/key privately; Release v1.1+ applies its first-boot wireless defaults automatically. Do not commit `/etc/config/wireless`.

---

## 6.4 Roll back the Wi-Fi fix

The script keeps the first-run originals in `/root/bdf-backup/` (inside the mainline overlay, so they survive reboots). If the fix ever needs to be undone:

```sh
Q=/lib/firmware/ath11k/QCN6122/hw1.0
I=/lib/firmware/ath11k/IPQ5018/hw1.0

[ -f /root/bdf-backup/5g.board.bin ]   && cp -f /root/bdf-backup/5g.board.bin   "$Q/board.bin"
[ -f /root/bdf-backup/5g.board-2.bin ] && cp -f /root/bdf-backup/5g.board-2.bin "$Q/board-2.bin"
[ -f /root/bdf-backup/24g.board.bin ]   && cp -f /root/bdf-backup/24g.board.bin   "$I/board.bin"
[ -f /root/bdf-backup/24g.board-2.bin ] && cp -f /root/bdf-backup/24g.board-2.bin "$I/board-2.bin"
sync
reboot
```

The `[ -f ... ]` guards matter: if the original install had no `board-2.bin`, no backup of it exists, and you should not create an empty one. After reboot, `iwinfo` should show the previous capped values (22 dBm on 5 GHz, 27 dBm on 2.4 GHz).

If the script reports `no 'wifi_fw' volume found`, the stock slot's `wifi_fw` volume is missing (for example the stock OS was overwritten or its UBI is damaged). The script changes nothing in that case. Restore `mtd19` first with [the stock recovery runbook](03-STOCK-RECOVERY-RUNBOOK.md), then re-run the BDF fix.

Next: [Troubleshooting](07-TROUBLESHOOTING.md).
