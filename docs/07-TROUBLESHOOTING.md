# 7. Troubleshooting

Use this page when a step does not match the expected output. **Default rule: stop, keep the unit powered, re-check the command/offset/plan, and do not write any partition other than `mtd19`.** Never "try" `mtd write`, `ubiformat`, `fw_setenv`, or `saveenv` as a workaround.

Before improvising, check [Failed attempts and dead ends](11-FAILED-ATTEMPTS.md) for the exact failure signatures and the verified alternative, and [Ethernet port switching](12-PORT-SWITCHING.md) for the WAN/LAN cable state required at each phase.

---

## 7.1 Boot and stock-OS failures

### Stock boot shows ECC errors / SQUASHFS errors after an OpenWrt write

Signature seen after `mtd -q write` from OpenWrt, even though the Linux readback SHA-256 matched the image:

```text
qpic_nand_read_page_scope_multi_page: ecc failure while reading from d001000
...
ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:92160 ...
ubi0 error: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:92160, read 512 bytes
SQUASHFS error: Unable to read fragment cache entry [90bb32]
```

- **Cause:** the stock-side ECC/UBI layout left by the OpenWrt-side raw write is not readable by the stock boot path. This is not a bad backup: the image hash was verified before and after the OpenWrt write.
- **Fix:** the stock U-Boot rewrite in [the runbook](03-STOCK-RECOVERY-RUNBOOK.md). **Do not repeat `mtd -q write`.** This failure is recorded in [Failed attempts §11.1](11-FAILED-ATTEMPTS.md#111-openwrt-side-mtd-write-to-mtd19) and [Evidence 01](evidence/01-fatal-openwrt-write.md).
- **Note:** ECC errors localized to PEB 154 (offsets ~`92160`, `93184`, `94208`, `95232` within the UBI device) and block `90bb32` are the specific failure signature seen in the field. Any ECC or SQUASHFS error during stock boot means the restore is not complete.

### Stock prints `ubi0: empty MTD device detected`

The stock slot is erased or has no valid UBI. This happens if erase ran but chunks were not written (or the unit was power-cut in between). Return to U-Boot and complete erase + all four writes + readback CRC checks.

### Stock U-Boot reports `Read 0 bytes from volume kernel` / `ubi_rootfs`

**Harmless on this unit.** Those two lines also appear in the verified clean boot before the stock kernel starts. Judge the boot by the absence of `ecc failure`, UBI `ECC error` warnings, `SQUASHFS error`, `empty MTD device detected`, and by the kernel reaching userspace and the handoff lines.

### Stock kernel prints `ERR: get factory_reset_flag but failed ...` or `mount -t squashfs ... /tmp/backup_rootfs failed`

**Harmless vendor noise** also present in the verified clean boot. Ignore unless the boot actually stalls or shows ECC/SQUASHFS errors.

### Stock kernel prints `UBIFS error: compressor "zstd" is not compiled in` for `rootfs_data`

**Expected if it appears.** A UBI `rootfs_data` volume formatted by mainline uses zstd; the stock kernel cannot mount it. It is not the boot root and does not stop stock from working or handing off. Do not "fix" it by erasing anything. (It did not appear on the verified clean boot; the upstream handoff notes document it as a known compatibility effect.)

### Stock boot is clean but the unit stays in stock instead of handing off

Either the handoff is disarmed or broken:

- Check whether `/configs/handoff.off` exists (stock: `ls -l /configs/handoff.off`). If it exists, the unit is intentionally disarmed. Remove it to arm: `rm /configs/handoff.off; sync`.
- Check `/configs/handoff.log`. A healthy armed boot contains `iduhandoff: handing off to mainline in 4s`; a failure logs an `AUTO-DISARM:` reason.
- If `/configs/sysupgrade.tgz` is missing or 0 bytes, `/etc/rc.local` and the cron entry are not restored and the hook never runs. Re-run the stock-side `stock/install.sh /tmp A` from the handoff repository (see [Handoff verification](05-HANDOFF-VERIFY.md)).
- See [Disarm / rollback](08-DISARM-ROLLBACK.md) and the upstream [RECOVERY.md](https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/RECOVERY.md).

### Bootloop: `Kernel image authentication failed` / `BUG: failure at board/qca/arm/common/cmd_bootqca.c:1005/do_boot_signedimg()!`

This is the signature of the earlier experimental `saveenv` with a custom `bootcmd` pointing at `mtd18` (or another non-vendor boot path). It is a **known dead end**; see [Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end) and [Evidence 06 §B](evidence/06-failed-attempts.md). Do **not** respond by editing `bootcmd`/`mtdparts`/`bootargs` or running `saveenv` again. If the unit can still be caught at `IPQ5018#`, keep all env edits RAM-only and use the verified stock `mtd19` rewrite in the runbook; do not write `mtd2`/`mtd3`/`mtd10`.

### `**** BOOT FAIL 4 TIMES****` and `Saving Environment to NAND...` during boot

On this unit the vendor bootloader printed this after the final `reset`, then erased/wrote its own env area and continued to the healthy stock boot. It is the vendor boot path's own logic, not a command from this kit, and it is **not** a failure indicator on its own. Let it finish; never run `saveenv` yourself and never interrupt it. See [Evidence 06 §E](evidence/06-failed-attempts.md). Judge the boot by the stock UBI/kernel result and absence of ECC/SQUASHFS/empty-MTD errors.

### Unit reaches mainline but panics with no `root=` / cannot mount root

Wrong DTB for the slot. On this **active-slot-B** unit, OpenWrt is in slot A (`mtd18`) and needs `kit/owrt_mem.slotA.dtb` (`/chosen/bootargs` uses `ubi.mtd=rootfs`). The slot-B `kit/owrt_mem.dtb` uses `ubi.mtd=rootfs_1` and is wrong here. Verify `/opt/iduhandoff/slot` = `A` and the DTB SHA-256 = `4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4`. Reinstall with slot argument `A`; never edit U-Boot env or `BOOTCONFIG` to "fix" this.

### Mainline boots but has no Ethernet (only `lo`)

Usually a recompiled DTB (missing the mainline `ipq5018-gmac-dwmac` node) or the wrong shipped DTB. Restore the shipped `kit/owrt_mem.slotA.dtb` via `stock/install.sh /tmp A`; do not rebuild the DTB from `owrt_mem.dts`.

---

## 7.2 Serial / lifeline problems

### Lifeline reports `cannot open COMx` / permission denied

The serial port is owned by another program. Close terminal emulators, `watch_boot.py`, other lifeline instances, or stale Python processes. **Never run two serial programs on the same port.** On Linux, check permissions on `/dev/ttyUSB0` (`dialout` group).

### Prompt seen as `NOKIA >` instead of `IPQ5018#`

That is the vendor menu/failsafe prompt (`>>>> system will reset if no any command for over 10s <<<<`), not the target U-Boot shell. **Do not type at `NOKIA >`.** Power-cycle and repeat the U2 pin-2 → gold ground ring glitch on the next boot. Several attempts are normal; it took eight banner cues in the verified recovery. See [Failed attempts §11.4](11-FAILED-ATTEMPTS.md#114-serial-stop-attempt-reached-the-nokia--menu).

### Glitch never catches the prompt

- Re-check that you are cueing on RED (`U-Boot 2016.01`) and ORANGE (`Saving Environment to NAND`), not earlier or later.
- Confirm the short is **U2 pin 2** (the pin next to the white dot on U2) to the **gold-coated screw hole/ground ring** just above U2, brief and controlled. See the [board photos](../README.md#hardware-connections-and-nand-glitch-point).
- Confirm the unit was fully powered off between attempts (wait a few seconds after removing power before powering on again).
- Remove any mains-powered peripherals that could back-feed the board.
- Keep the lifeline and TFTP server open across attempts; do not change commands until the prompt is caught.

### The U-Boot prompt executes the previous command again on its own

This Nokia U-Boot treats a bare Enter/CR as "repeat last command". That is why the lifeline keepalive sends `setenv bootdelay 1` (RAM-only) rather than a bare CR. Do not send raw newlines/Enter from another terminal while the lifeline owns the port. Commands from `work/uboot_cmd.txt` are sent only after the file is modified and the previous batch finished.

### Commands were sent before I was ready / more than one command went at once

`uboot_lifeline.py` sends every non-empty line in `work/uboot_cmd.txt` when the file changes. If you accidentally put several steps in the file, **do not reset**; wait for the batch to finish. If a `nand erase` or `nand write` was combined with a following command, verify what actually ran in `uboot-capture.log`, then check NAND with `nand read` + `crc32` for each chunk; if anything is off, re-erase and redo all four chunks. Always keep one step per file write.

### Prompt times out / unit resets while idle at the prompt

The lifeline logs `PROMPT TIMED OUT` and waits for the next boot. Catch the next prompt with the glitch. Do not power off during any NAND operation.

---

## 7.3 TFTP problems

### U-Boot prints `eth0 Down`, `Link status/Get speed/Get duplex not mapped`, or never sends an RRQ

This is almost always cable/port or host-NIC state. Check in this order:

1. **Cable is on the router WAN port** — not the LAN port. U-Boot reported `eth0 up Speed :1000 Full duplex` and `Using eth0 device` only with the cable on **WAN**; on LAN the link was down. This is **Switch 1** in [Ethernet port switching §12.2](12-PORT-SWITCHING.md#122-switch-1--lan--wan-before-u-boottftp). Reseat both ends if needed.
2. **Wired NIC is `Up` with static `169.254.155.203/16`, no gateway, DHCP disabled** (`Get-NetAdapter`, `Get-NetIPConfiguration`). Do not change Wi-Fi.
3. **U-Boot has the RAM-only settings**: `ethact=eth0`, `ipaddr=169.254.155.20`, `serverip=169.254.155.203`, `netmask=255.255.0.0`. Check with `printenv` if needed. Do **not** use `ethact=eth1` — an earlier session got `Link status/Get speed/Get duplex not mapped` + `eth0  Down Speed :10 Half duplex` with `eth1`/LAN-side TFTP; the working config is `ethact=eth0` + WAN ([Failed attempts §11.2](11-FAILED-ATTEMPTS.md#112-u-boot-ethacteth1-and-lan-side-tftp)).
4. **Windows Firewall** allows inbound UDP 69 for Python on Private networks; temporary rule `AAP321NK TFTP UDP 69` if you created one.
5. **At the right prompt:** only `IPQ5018#` works; `NOKIA >` ignores these commands.

The verified final rewrite had its first chunk-1 `tftpboot` return `eth0 Down` with no transfer, then succeed on retry with `eth0 up Speed :1000 Full duplex`; no erase or write was issued until the retry's byte count and CRC matched. If you see the down-link message, re-check the items above and retry **only `tftpboot`**. Never run `nand erase` or `nand write` after a failed transfer. See [Failed attempts §11.3](11-FAILED-ATTEMPTS.md#113-first-chunk-1-tftp-attempt-in-the-final-rewrite).

### RRQ arrives, but transfer stalls with retries / timeout

- If the TFTP terminal shows repeated requests or retransmissions with little progress, a VPN/Tailscale route covering `169.254.0.0/16` may be stealing the server's UDP replies. Start the server with `--local-ip 169.254.155.203 --ifindex <wired NIC index>` (see [U-Boot lifeline details](04-UBOOT-LIFELINE.md#45-tftp-server-behavior-and-windows-routing)).
- Make sure the server root is the generated `dist/mtd19-chunks` directory and the filename matches exactly.
- Check cable/port and that no other TFTP server is bound to UDP 69.

### `TFTP error: File not found`

The filename in `tftpboot` must be one of `mtd19_p1.bin` … `mtd19_p4.bin` and the TFTP server must be serving the directory containing them. It serves by basename only.

### `Bytes transferred` is not `26214400 (1900000 hex)`

Do not continue to `crc32`/`nand write`. Re-run `tftpboot` for that chunk. If the file size is wrong on the host, re-run `split_mtd19.py verify`.

### `crc32` mismatch after TFTP

Do **not** run `nand write`. Re-run `tftpboot` and check CRC again (TFTP corruption is rare but retryable). If it matches on retry, continue. If it still differs, re-verify the chunk file against `rewrite-plan.json` and confirm the expected CRC for **your** image/plan. Never write a chunk whose RAM CRC does not match the plan.

### An earlier TFTP attempt stalled or failed, and a later one worked

The verified log contains retry gaps (including the first chunk-1 `eth0 Down` attempt); that is acceptable as long as the final load printed the expected byte count, `crc32` matched, and the write/readback checks all passed. Do not proceed while a transfer is incomplete, and do not erase/write after a failed attempt.

---

## 7.4 NAND erase / write / readback problems

### Wrong offset or size appears on screen

Expected erase line:

```text
NAND erase: device 0 offset 0xb9c0000, size 0x6400000
```

Expected write/read lines (for the four chunks):

```text
offset 0xb9c0000, size 0x1900000
offset 0xd2c0000, size 0x1900000
offset 0xebc0000, size 0x1900000
offset 0x104c0000, size 0x1900000
```

If anything differs, **stop**. Do not type `reset` or continue with the next chunk; keep the prompt alive and re-check the command against the table.

### `nand write` did not print `26214400 bytes written: OK`

If it reports an error, bad block, or short write: do not reset. Run `nand read` + `crc32` for each chunk to see what landed. The safe fix is to re-erase `0x0b9c0000 0x06400000` and rewrite all four chunks from chunk 1. If U-Boot keeps failing on the same region, stop and keep the unit at the prompt.

### A readback CRC does not match

1. Do not reset.
2. Re-run erase + all four writes + all four readback checks.
3. If a mismatch persists after a clean rewrite, the NAND may have a genuine bad block or the RAM buffer/load layout was disturbed. Stop, record the exact output, keep the prompt alive. Do not erase other partitions or move the target offset.

### After `reset`, stock still fails / old errors repeat

Possibilities: reset was sent before all readbacks passed; the erase was skipped or interrupted; or a wrong chunk was written. Power-cycle, catch the prompt again, and check erase/write/readback all over. Never write `mtd19` from OpenWrt to "save time".

### `nand read` says `bytes read: OK` but CRC is wrong

NAND readback returned data that doesn't match the chunk. Re-erase and rewrite. Also confirm the expected CRC belongs to the chunk you loaded (e.g. don't compare chunk 2 against the chunk 1 CRC).

---

## 7.5 Post-recovery / Wi-Fi

### SSH to `<unit-ip>` fails after the unit boots

Check the **Switch 2 (WAN → LAN)** state first ([Ethernet port switching §12.4](12-PORT-SWITCHING.md#124-switch-2--wan--lan-before-sshhandoff-wi-fi-checks)):

- Cable is on a router **LAN** port, not WAN.
- Wired NIC no longer has `169.254.155.203/16`; it has a router-LAN address (`<laptop-lan-ip>/24` on the verified unit, DHCP was `192.168.1.x`).
- Run `Get-NetAdapter` / `Get-NetIPConfiguration`, `ipconfig /renew "<Ethernet>"`, `ping <unit-ip>`, `Test-NetConnection <unit-ip> -Port 22`.
- If laptop Wi-Fi is also on `192.168.1.0/24`, check `Find-NetRoute -RemoteIPAddress <unit-ip>` and adjust only the wired NIC's metric; never disconnect or change Wi-Fi.
- If the handoff is disarmed, the unit is in stock OS: use the stock LAN address/credentials (stock is `5.4.213 armv7l`, mainline is `6.18.52 aarch64`). SSH host-key warnings are expected when switching between stock and mainline; use a temporary known-hosts file.
- Serial is the tie-breaker: if serial never showed mainline booting, go back to [Troubleshooting §7.1](#71-boot-and-stock-os-failures) rather than changing network settings blindly.

### `wifi-bdf-fix.sh` says `no 'wifi_fw' volume found`

This manual script is for **previous builds / fallback**; Release v1.1+ (`r0-ee41c9d`+) runs `S09aap321nk-wifi-bdf` automatically at first boot (check `dmesg | grep aap321nk-wifi-bdf` and `/etc/aap321nk-wifi-bdf.done`). For the manual script, the stock slot's UBI with `wifi_fw` is missing or not attaching. Confirm mainline `/proc/mtd` shows `mtd19 "rootfs_1"` and stock slot is healthy (stock boot showed `ubi0: good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0`). If `mtd19` is damaged, redo the stock recovery, then re-run the BDF fix. The script changes nothing when it cannot find the volume.

### `iwinfo` still shows 22 dBm / 27 dBm after the script

- Did the unit actually reboot after the BDF fix? `wifi reload` is not enough; ath11k reads the board file only at probe.
- Confirm `board.bin` MD5s match `f25d8228794fb1466310ee0f53271888` (5 GHz) and `3504453c13ef7391bd0c214d97496609` (2.4 GHz), and `board-2.bin` is **absent** in both directories.
- Check `dmesg` for ath11k board/bdf errors. If the vendor copy failed, the script prints `[WARN] ... md5 mismatch`; re-run it (it is safe to re-run).

### 5 GHz / 2.4 GHz interface is missing

Previous builds (including the vendored `r0-c2c86ed` kernel) may ship both radios disabled by default; enable radio(s) via UCI (not committed here) and `wifi reload`, then re-check `iwinfo`. Release v1.1+ (`r0-ee41c9d`+) applies its first-boot wireless defaults automatically at `S98aap321nk-wifi-init`; check `dmesg | grep aap321nk-wifi-init` and `/etc/aap321nk-wifi-defaults-done` if radios are still missing (the script may have scheduled one guarded retry reboot, marked by `/etc/aap321nk-wifi-rebooted`).

### Wi-Fi is silent for ~60 s on 5 GHz, or permanently silent on high channels

See [Wi-Fi BDF fix §6.3](06-WIFI-BDF-FIX.md#63-verify-after-reboot): 160 MHz on ch36 waits for DFS radar check (~60 s); 160 MHz on ch149+ is not allowed. Use 80 MHz on ch36 (verified) or a lower channel.

### SSH warns about changed host key when switching between stock and mainline

Stock and mainline have **different SSH host keys**. An earlier `known_hosts` entry for the same IP will trigger a warning. For read-only checks, use a temporary known-hosts file (for example `-o UserKnownHostsFile="$TMP/known_hosts"`), and do not blindly edit your global `known_hosts`. Confirm you are connecting to the right OS (`uname -rm`: stock `5.4.213 armv7l`, mainline `6.18.52 aarch64`).

Next: [Disarm / rollback](08-DISARM-ROLLBACK.md).
