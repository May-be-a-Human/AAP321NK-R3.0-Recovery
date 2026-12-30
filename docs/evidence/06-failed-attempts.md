# Evidence 06 — Sanitized excerpts of failed attempts and carried-over env state

Curated excerpts from the failed attempts on 2026-12-30. Raw serial/TFTP logs remain private; paths, MAC-like values, environment identity fields, and unrelated boot noise are omitted. No credentials, serials, MACs, or per-unit secrets appear here.

The related failures are explained in [Failed attempts and dead ends](../11-FAILED-ATTEMPTS.md).

---

## A. `ethact eth1` / LAN-side TFTP

Source: `recovery/uboot-capture-session1.log` (local raw capture). This was an earlier access/backup session, not the final stock rewrite. The session eventually succeeded with `ethact eth0` and the WAN cable.

```text
IPQ5018# setenv ethact eth1
IPQ5018# tftpboot 0x44000000 openwrt-qualcommax-ipq50xx-airtel_aap321nk-initramfs-uImage.itb
Link status/Get speed/Get duplex not mapped
eth0  Down Speed :10 Half duplex
...
IPQ5018# setenv ethact eth0
IPQ5018# setenv ipaddr 169.254.155.20
IPQ5018# setenv serverip 169.254.155.203
IPQ5018# setenv netmask 255.255.0.0
IPQ5018# tftpboot 0x44000000 openwrt-qualcommax-ipq50xx-airtel_aap321nk-initramfs-uImage.itb
eth0 up Speed :1000 Full duplex
Using eth0 device
TFTP from server 169.254.155.203; our IP address is 169.254.155.20
```

---

## B. Experimental `saveenv` / custom `bootcmd` bootloop

Source: `recovery/logs/uboot-capture-20261230-003301.log` (local raw capture). Command output is reduced to the relevant lines; repeated bootloop and repeated NAND write lines are marked with `...`.

```text
IPQ5018# setenv mtdids nand0=nand0
IPQ5018# setenv mtdparts mtdparts=nand0:0x6400000@0x55c0000(fs),
IPQ5018# setenv bootcmd 'setenv mtdids nand0=nand0; setenv mtdparts mtdparts=nand0:0x6400000@0x55c0000(fs),; ubi part fs; ubi read 0x44000000 kernel; bootm 0x44000000'
IPQ5018# printenv bootcmd
bootcmd=setenv mtdids nand0=nand0; setenv mtdparts mtdparts=nand0:0x6400000@0x55c0000(fs),; ubi part fs; ubi read 0x44000000 kernel; bootm 0x44000000
IPQ5018# saveenv
Saving Environment to NAND...
...
Writing to NAND... OK
...
IPQ5018# reset
resetting ...
...
Kernel image authentication failed
BUG: failure at board/qca/arm/common/cmd_bootqca.c:1005/do_boot_signedimg()!
resetting ...
...
Kernel image authentication failed
BUG: failure at board/qca/arm/common/cmd_bootqca.c:1005/do_boot_signedimg()!
resetting ...
```

Later in the same failed capture, environment-save attempts fail through bad-block skips:

```text
Saving Environment to NAND...
Skipping bad block at  0x00c80000
Writing to NAND... FAILED!
erase_and_write_env offset 0xc80000 failed !
...
Skipping bad block at  0x00da0000
Writing to NAND... FAILED!
erase_and_write_env offset 0xda0000 failed !
ubi0: empty MTD device detected
ART partition read failed..
```

---

## C. Serial-stop attempt reached the vendor `NOKIA >` prompt

Source: `recovery/serial-stop-attempt.log` (local raw capture). Repeated identical prompt lines are reduced to one.

```text
>>>> this command line is only used to get G984Serial before login Uboot command line <<<<
>>>> please type "?" to get more info <<<<
>>>> system will reset if no any command for over 10s <<<<
NOKIA >
```

This is not the `IPQ5018#` U-Boot prompt. Do not type at it; power-cycle and repeat the glitch.

---

## D. First chunk-1 TFTP attempt in the final rewrite

Source: `recovery/uboot-capture.log` (local raw capture). The first attempt returned link-down before any transfer; the later retry succeeded and was followed by the CRC check and NAND erase.

```text
IPQ5018# tftpboot 0x44000000 mtd19_p1.bin
eth0  Down Speed :10 Half duplex
Link status/Get speed/Get duplex not mapped
...
IPQ5018# tftpboot 0x44000000 mtd19_p1.bin
eth0 up Speed :1000 Full duplex
Using eth0 device
TFTP from server 169.254.155.203; our IP address is 169.254.155.20
Filename 'mtd19_p1.bin'.
...
Bytes transferred = 26214400 (1900000 hex)
```

No `nand erase` or `nand write` was issued after the failed attempt; the successful retry's byte count and CRC were verified first.

---

## E. Environment state present at the start of the successful rewrite

Source: `recovery/uboot-capture.log` (local raw capture). The final recovery's `printenv` showed that earlier persisted changes were still in the live environment. Only the relevant fields are shown; no MACs or identity fields are copied.

```text
boot_fail_count=4
bootargs=console=ttyMSM0,115200n8 bootversion=... ubi.mtd=rootfs root=mtd:ubi_rootfs rootfstype=squashfs rootwait maxcpus=1 bootversion=... ubi.mtd=rootfs ...
bootcmd=setenv mtdids nand0=nand0; setenv mtdparts mtdparts=nand0:0x6400000@0x55c0000(fs),; ubi part fs; ubi read 0x44000000 kernel; bootm 0x44000000
sb_flag=114
```

After the four chunks were written and CRC-verified, the operator sent `reset`. The vendor boot path then took over; the excerpt below is from the same capture:

```text
IPQ5018# reset
resetting ...
...
U-Boot 2016.01 ...
Hit any key to stop autoboot:  1  ...  0
reboot reason is: system reset(reboot)
boot_fail_count get success, value is 4...
sb_value get success, value is 0x72...
current active image partition is image1..
**** BOOT FAIL 4 TIMES****
sb_flag before save 72...
Saving Environment to NAND...
...
ubi0: attaching mtd1
...
ubi0: good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0
...
```

After that vendor-side save, the env dump from the stock boot showed `boot_fail_count=5` (was 4), a single-copy `bootargs` (still containing `maxcpus=1`), and `mtdparts=...@0x55c0000`; the custom `bootcmd` line was still present, yet the vendor boot flow selected image1 (`mtd19`) and booted stock cleanly.

Key point: the operator's recovery procedure issued **no** `saveenv`; the persisted env was already modified by the earlier failed experiment, and the vendor boot path saved its own state after reset. Stock still booted cleanly. Do not attempt to "normalize" `mtd10` as part of recovery.
