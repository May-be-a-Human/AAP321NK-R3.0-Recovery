# 8. Disarm, stay in stock, and roll back

This page covers the state that sits around the `mtd19` restore: the stock→mainline handoff, the Wi-Fi BDF overlay files, and what to do if you want the unit to remain in stock.

> Nothing on this page is required for the `mtd19` recovery itself. The stock restore writes only `mtd19`. Do these steps only when you intentionally want to change which OS boots or undo the Wi-Fi fix.

---

## 8.1 How arming works

The handoff is controlled by a flag file on the stock `cfg` volume (`mtd15`, mounted as `/configs` in stock, or attachable from mainline):

| `/configs/handoff.off` | State | Cold-boot result |
|---|---|---|
| **absent** | **armed** | stock boots → hook runs → hands off to mainline OpenWrt in `mtd18` |
| **present** | **disarmed** | stock boots and stays in stock; OpenWrt is not started |

On the verified unit the handoff is **armed** (`handoff.off` absent), so every cold boot goes stock → mainline. The handoff only boots the **inactive** slot; on this active-slot-B unit, mainline is in slot A (`mtd18`) and the DTB must be `kit/owrt_mem.slotA.dtb` with `/opt/iduhandoff/slot` = `A`.

### Automatic disarm

If a fire hangs the TrustZone and the unit watchdog-resets into stock, the hook disarms itself on the next boot instead of looping. `/configs/handoff.log` records `AUTO-DISARM: last hand-off never reached mainline` (or another reason). This path is logic-verified but was not exercised in the field recovery.

---

## 8.2 Stay in stock (disarm)

**Cable/port state:** all SSH and file steps on this page are done over the router **LAN** — cable on a router LAN port, wired NIC on LAN DHCP/static, laptop Wi-Fi untouched. There is no WAN/TFTP step here. Cold-boot verification uses the serial console with the cable left on LAN; if the unit is armed it hands off to mainline and returns at its mainline LAN address (`192.168.1.1` on the verified unit), if disarmed it stays at the stock LAN address. If SSH stops answering after a reboot, renew the wired NIC lease (`ipconfig /renew "<Ethernet>"`) before assuming a failure.

### From stock (when the unit is already in the stock OS)

```sh
touch /configs/handoff.off
sync
```

The next cold boot stays in stock. There is no need to edit U-Boot env, `BOOTCONFIG`, `mtd18`, or `mtd19`.

### From mainline OpenWrt

Attach `mtd15` (`cfg`) if it is not already attached, touch the flag, sync, and detach:

```sh
# Find cfg's UBI device number (attach if needed)
D=$(ubiattach -m 15 2>&1 | sed -n 's/.*UBI device number \([0-9]*\).*/\1/p')
if [ -z "$D" ]; then
    for u in /sys/class/ubi/ubi[0-9]*; do
        [ "$(cat "$u/mtd_num" 2>/dev/null)" = "15" ] && D=${u##*ubi}
    done
fi
[ -n "$D" ] || { echo "could not attach cfg (mtd15)"; exit 1; }
mkdir -p /mnt/cfg
mount -t ubifs "ubi${D}:cfg" /mnt/cfg
touch /mnt/cfg/handoff.off
sync
umount /mnt/cfg
ubidetach -d "$D"
```

If `ubi${D}:cfg` is not accepted by your busybox `mount`, use the volume device shown in `ls /dev/ubi${D}_*` and `/sys/class/ubi/ubi${D}_*/name` (the one named `cfg`).

### Re-arm

```sh
# From stock:
rm -f /configs/handoff.off
sync
```

or from mainline by mounting `cfg` as above and removing `/mnt/cfg/handoff.off`, then `sync`.

After either change, verify with a cold power cycle and the serial console: disarmed boots stay in stock; armed boots show `iduhandoff: handing off to mainline in 4s` and then mainline Linux 6.18.52.

> **Never** try to force stock by editing `BOOTCONFIG` (`mtd2`/`mtd3`) or by changing `mtd10` (`APPSBLENV`). The supported escape is the `handoff.off` flag. If the flag approach does not take effect, read `/configs/handoff.log` and the upstream [RECOVERY.md](https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/RECOVERY.md).

---

## 8.3 If the handoff is broken or you want it removed

- **Broken persistent state** (boots land in stock, no `[iduhandoff]` lines, SSH gone): usually `/configs/sysupgrade.tgz` is missing or 0 bytes. Re-run `stock/install.sh /tmp A` from the handoff repo (see [Handoff verification](05-HANDOFF-VERIFY.md)), or follow upstream RECOVERY §5.
- **Uninstall the handoff**: use the handoff repo's `mainline/uninstall.sh` (while in mainline) and `stock/uninstall.sh` (from stock). Those remove the hook/ack service and, as applicable, restore the saved `bootargs`. They are not part of this recovery kit. Read upstream `README.md` and `docs/RECOVERY.md` before running them.
- **The OpenWrt slot (`mtd18`)**: this repository never writes `mtd18`. Re-flashing slot A with a stock backup or OpenWrt image is a separate operation outside the scope of the `mtd19` runbook. Do it only from the upstream handoff or mainline build instructions, and never from this stock-recovery procedure.
- **Full return to plain vendor behavior**: disarm, then use the vendor/stock service path or the upstream handoff uninstall notes. Do not attempt whole-device writes, `mtd2`/`mtd3` edits, or `fw_setenv`.

---

## 8.4 Roll back the Wi-Fi BDF fix

The BDF fix affects only two `board.bin` files in the mainline overlay and keeps originals in `/root/bdf-backup/` (both the manual `tools/wifi-bdf-fix.sh` for previous builds and Release v1.1+'s automatic `S09aap321nk-wifi-bdf` use this same backup location/format). Restore commands are in [Wi-Fi BDF fix §6.4](06-WIFI-BDF-FIX.md#64-roll-back-the-wi-fi-fix). After restoring, `sync`, `reboot`, and confirm the previous capped TX power (22 dBm on 5 GHz, 27 dBm on 2.4 GHz). On Release v1.1+ the automatic installer's marker `/etc/aap321nk-wifi-bdf.done` would cause it to skip reinstalling on later boots; remove that marker if you intentionally want it to re-run, and remember a future slot-A reflash wipes the overlay and re-enables automatic install.

Rolling back Wi-Fi does not touch `mtd19`, `mtd18`, `cfg`, or the handoff.

---

## 8.5 Re-running the mtd19 restore

If a later event damages stock again:

- Use the same stock U-Boot procedure and the same chunk layout. The TFTP file names are always `mtd19_p1.bin` … `mtd19_p4.bin` (use the exact chunk set from **one** verified plan).
- There is no supported OpenWrt-side rollback path for `mtd19`; the original OpenWrt `mtd write` failure is the reason this repository exists.
- The pre-write live `mtd19` hash recorded in the failed first attempt was `b380e34384f71981b90bc04bcfb579fbd36b180e15e68867b13b06ef1d623292`. It is **not** a target or a recovery image; do not write it back. The working target is the partition image matching the verified baseline (`1a421084…`) or your own verified complete raw dump.

---

## 8.6 What this recovery leaves changed on the unit

- `mtd19`: rewritten with the verified stock image via stock U-Boot; this is the intended and only NAND partition written by the operator during recovery.
- `mtd10` (U-Boot env): the final recovery procedure made **no persistent env write** — the network settings and `bootdelay` were RAM-only. **However, this unit's `mtd10` is not factory-pristine.** Before the successful session it already carried persistent changes from an earlier experimental `saveenv` (custom `bootcmd` pointing at `mtd18`/`@0x55c0000`, duplicated `bootargs` with `maxcpus=1`, `boot_fail_count=4`, `sb_flag=114`, `mtdparts` at `@0xb9c0000`). After the final `reset`, the vendor boot path itself printed `**** BOOT FAIL 4 TIMES****` and saved its own state (`boot_fail_count` became 5; `bootargs` no longer duplicated), then booted stock cleanly. Do not try to "normalize" or restore `mtd10`; never run `saveenv` or `fw_setenv`. See [Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end).
- `mtd15` (`cfg`): untouched by the `mtd19` recovery; the handoff's arm/disarm state stays whatever it was.
- `mtd18` (OpenWrt slot A): untouched.
- Mainline overlay: after the BDF fix, two vendor `board.bin` files are installed (and `board-2.bin` removed if present), with originals in `/root/bdf-backup/`. Your own wireless config lives privately in `/etc/config/wireless`.

Next: [Artifacts and links](09-ARTIFACTS-AND-LINKS.md).
