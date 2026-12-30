# 11. Failed attempts and dead ends — do not repeat

This page records the approaches that were tried or considered during the 2026-12-30 recovery, why they failed or were rejected, and the verified alternative. Read this before improvising. Raw logs remain private; curated excerpts are in [Evidence 06](evidence/06-failed-attempts.md).

## Quick index

| Attempt | Observed outcome | Rule | Verified alternative |
|---|---|---|---|
| OpenWrt `mtd -q write` to `mtd19` | Command returned success and Linux readback SHA-256 matched, but stock boot hit ECC failures at PEB 154 and SQUASHFS errors | **Never repeat** | Stock U-Boot `nand erase` + four 25 MiB `nand write` chunks |
| U-Boot `setenv ethact eth1` / LAN-side TFTP | `Link status/Get speed/Get duplex not mapped` and `eth0 Down Speed :10 Half duplex`; no transfer | **Never use** | Ethernet cable on router **WAN**, `ethact=eth0`, link-local static addresses |
| First `tftpboot` of chunk 1 in the final rewrite | `eth0 Down Speed :10 Half duplex`; no bytes transferred | **Do not erase/write while link is down** | Check WAN link, retry `tftpboot` only, verify byte count and CRC before erase |
| Typing at the serial `NOKIA >` prompt | Vendor menu says it resets after 10 s; it is not the U-Boot shell | **Do not type there** | Power-cycle and glitch again; wait for `IPQ5018#` |
| U-Boot `saveenv` with a custom `bootcmd` pointing at `mtd18` | `saveenv` returned OK, then bootloop with `Kernel image authentication failed`; later env-save failures and `ubi0: empty MTD device detected` | **Never edit/save U-Boot env** | RAM-only network `setenv`; stock U-Boot rewrite; existing stock-to-mainline handoff |
| Draft `mtd10` env edit (`bootcmd=bootipq`, `boot_fail_count=0`, `sb_flag=114`) | Never executed | **Do not follow** | The same U-Boot `mtd19` rewrite, with no persistent env write by the operator |
| Donor `AAP321NK_R_2.0` stock backup | Compatibility check passed geometry/UBI/trust-anchor checks, but firmware/build/boot-chain differed and anti-rollback was unverified; **not flashed** | **Never mix units/firmware builds** | Your own complete 100 MiB raw `mtd19` dump (or the exact matching verified R3.0 image) |

---

## 11.1 OpenWrt-side `mtd write` to `mtd19`

**What was tried**

From mainline OpenWrt, the verified 100 MiB image was copied to the router and written with:

```sh
mtd -q write /tmp/mtd19_rootfs_1.bin /dev/mtd19
sync
```

The command returned `rc=0`. Before the write, the router held the expected `mtd19` size and health (`800 good`, `0 bad`, `0 corrupt` PEBs). After the write, a readback of `/dev/mtd19ro` had the exact source SHA-256 (`1a421084…`).

**How it failed**

On the next boot, the stock boot path reported:

```text
UBI error: cannot attach mtd19
qpic_nand_read_page_scope_multi_page: ecc failure while reading from d001000
qpic_nand_read_page_scope_multi_page: ecc failure while reading from d8c1000
ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:92160
ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:93184
ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:94208
ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:95232
SQUASHFS error: Unable to read fragment cache entry [90bb32]
```

**Why it failed**

The exact low-level cause was not instrumented further. What is proven is that a Linux raw readback matching the image does **not** prove the stock boot chain can read the slot cleanly: the stock path hit uncorrectable ECC errors and could not mount its squashfs root. This was not a corrupt or incomplete source image.

**Do not repeat**

Do not use `mtd write`, `mtd -q write`, `ubiformat`, or `flash_erase` from OpenWrt to restore this stock slot. See [Evidence 01](evidence/01-fatal-openwrt-write.md) and the [stock recovery runbook](03-STOCK-RECOVERY-RUNBOOK.md).

---

## 11.2 U-Boot `ethact=eth1` and LAN-side TFTP

**What was tried**

From the U-Boot prompt, the interface was switched to `eth1` and a TFTP load was attempted:

```text
setenv ethact eth1
tftpboot 0x44000000 <firmware-file>
```

**How it failed**

```text
Link status/Get speed/Get duplex not mapped
eth0  Down Speed :10 Half duplex
```

No bytes were transferred. In the verified configuration — cable on the router **WAN** port with `ethact=eth0` and the link-local settings — the same board reported `eth0 up Speed :1000 Full duplex`, `Using eth0 device`, and transferred the file.

**Why it failed**

The `tftpboot` output still named `eth0` (`eth0  Down Speed :10 Half duplex`), showing that the TFTP path used `eth0` and that link was down. With `ethact=eth1`, the command did not bring up a usable link, and the earlier session's cable was on the router LAN side, where U-Boot did not bring the link up. After setting `ethact=eth0`, re-applying the link-local settings, and using the router **WAN** cable, the board reported `eth0 up Speed :1000 Full duplex`, `Using eth0 device`, and transferred the file. The exact split between the `eth1` setting and the LAN-side cable was not separately instrumented; both differ from the verified configuration, so neither is used.

**Do not repeat**

Never attempt U-Boot TFTP from the LAN port or with `ethact=eth1`. Use the exact [port-switching procedure](12-PORT-SWITCHING.md): cable on **WAN**, `ethact=eth0`, `ipaddr=169.254.155.20`, `serverip=169.254.155.203`, `netmask=255.255.0.0`. See [Evidence 06 §A](evidence/06-failed-attempts.md).

---

## 11.3 First chunk-1 TFTP attempt in the final rewrite

**What happened**

Even with the cable and commands correct, the first `tftpboot 0x44000000 mtd19_p1.bin` in the final rewrite returned immediately:

```text
eth0  Down Speed :10 Half duplex
Link status/Get speed/Get duplex not mapped
```

No erase or write had been issued yet. The operator checked the link and re-issued `tftpboot` at 03:02:46. That attempt reported `eth0 up Speed :1000 Full duplex`, `Using eth0 device`, `Bytes transferred = 26214400 (1900000 hex)`, and the CRC32 matched before `nand erase` was sent.

**Why it matters**

A failed TFTP attempt is recoverable as long as you stop **before** erase/write. It is not a reason to bypass the byte-count or CRC checks. The precise physical reason the first attempt was down was not logged; a reseated WAN cable, link negotiation, or timing are all plausible. The safe response is to verify the WAN cable/NIC, wait for the prompt to stay stable, and retry only the `tftpboot` command.

**Do not repeat**

Do not issue `nand erase` or `nand write` after a link-down attempt, a short byte count, or a CRC mismatch. See [Step 7.1](03-STOCK-RECOVERY-RUNBOOK.md#71-load-chunk-1-into-ram).

---

## 11.4 Serial-stop attempt reached the `NOKIA >` menu

**What was tried**

Trying to interrupt or type at the vendor boot prompt produced the vendor menu/prompt instead of the U-Boot shell:

```text
>>>> this command line is only used to get G984Serial before login Uboot command line <<<<
>>>> please type "?" to get more info <<<<
>>>> system will reset if no any command for over 10s <<<<
NOKIA >
```

**Why it failed**

`NOKIA >` is a vendor menu/failsafe prompt, not the `IPQ5018#` U-Boot command line. It does not accept the recovery command set (`nand`, `tftpboot`, `crc32`). Waiting there causes a reset, and typing there is not part of this procedure.

**Do not repeat**

Do not type at `NOKIA >`. Power-cycle the unit and repeat the pin-2 glitch on the next boot. Only the GREEN `IPQ5018#` prompt is a valid U-Boot prompt. See [Evidence 06 §C](evidence/06-failed-attempts.md) and [Troubleshooting](07-TROUBLESHOOTING.md#prompt-seen-as-nokia--instead-of-ipq5018).

---

## 11.5 Experimental `saveenv` / custom `bootcmd` — the most damaging dead end

**What was tried**

An earlier experiment tried to make U-Boot boot mainline from `mtd18` automatically:

```text
setenv mtdids nand0=nand0
setenv mtdparts mtdparts=nand0:0x6400000@0x55c0000(fs),
setenv bootcmd 'setenv mtdids nand0=nand0; setenv mtdparts mtdparts=nand0:0x6400000@0x55c0000(fs),; ubi part fs; ubi read 0x44000000 kernel; bootm 0x44000000'
saveenv
reset
```

**How it failed**

`saveenv` initially printed `Saving Environment to NAND...` and `Writing to NAND... OK` lines. After reset, the unit entered a repeated bootloop:

```text
Kernel image authentication failed
BUG: failure at board/qca/arm/common/cmd_bootqca.c:1005/do_boot_signedimg()!
resetting ...
```

Later in the same failed capture, the environment area began reporting failures:

```text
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

**Why it failed**

The custom `bootcmd` bypassed the vendor's normal active-slot/signed-boot flow and called `bootm` on the slot-A mainline kernel through a path that rejects it (`do_boot_signedimg`). Persisting that command turned a one-boot experiment into a bootloop. Repeated reset attempts then produced environment-save failures in the `mtd10` region and left the unit in an unstable boot state. `mtd10` (`APPSBLENV`) is not a safe place to improvise a boot selector.

**Verified alternative**

The successful recovery made **no** `saveenv`, `fw_setenv`, or manual `mtd10` write. It only set these RAM-only network variables at the U-Boot prompt:

```text
setenv ethact eth0
setenv ipaddr 169.254.155.20
setenv serverip 169.254.155.203
setenv netmask 255.255.0.0
```

The lifeline's keepalive (`setenv bootdelay 1`) is also RAM-only. After the four chunks were written and read back with matching CRC32s, `reset` booted stock cleanly, and the already-installed handoff launched mainline from `mtd18`.

### Environment-state warning for this unit

The final successful recovery did **not** restore `mtd10` to factory-pristine state. At the start of the successful session, `printenv` still showed the earlier experiment's persisted changes, including:

- a custom `bootcmd` that overrode `mtdparts` to `@0x55c0000` and booted from `mtd18`;
- `bootargs` duplicated with `maxcpus=1` and a repeated `bootversion`/UBI block;
- `boot_fail_count=4` and `sb_flag=114`.

That means the stock kernel command line on this unit can show duplicated arguments, including `maxcpus=1`. On the final reset, the vendor U-Boot printed `**** BOOT FAIL 4 TIMES****`, automatically saved its environment through its own boot logic, selected active image1 (`mtd19`), attached the stock UBI, and booted stock. That vendor-side save changed `boot_fail_count` from 4 to 5 and rewrote `bootargs` to a single copy that still contained `maxcpus=1`; the custom `bootcmd` line remained in the env dump, but the vendor boot flow still selected image1. The recovery operator did not issue that save or any environment edit.

**Do not repeat or "clean up"**

- Do not run `saveenv`, `fw_setenv`, or `setenv bootcmd/bootargs/mtdparts/mtdids/boot_fail_count/sb_flag` as part of recovery.
- Do not try to restore `mtd10` from a donor, a dump, or a draft command list.
- Do not assume `printenv` must look factory-default in order for recovery to work. Recovery works with the already-persisted environment above.
- If the handoff is broken, use the handoff repository's supported disarm/reinstall path ([Handoff verification](05-HANDOFF-VERIFY.md)); do not edit U-Boot env or `BOOTCONFIG` manually.

See [Evidence 06 §B](evidence/06-failed-attempts.md) for sanitized excerpts.

---

## 11.6 Abandoned `mtd10` environment-edit draft

A working note written after the failed OpenWrt `mtd` write proposed saving a different environment:

```text
bootcmd=bootipq
bootargs=console=ttyMSM0,115200n8
delete stale fs/mtdparts overrides
boot_fail_count=0
sb_flag=114
```

**Status:** drafted only; **never executed**.

**Why rejected:** it required another persistent `mtd10` write, repeated the same class of risk as the failed `saveenv` experiment, and was unnecessary once the stock U-Boot erase/write path was found. The verified recovery succeeded with the existing environment untouched by the operator.

**Do not follow that note.** Use the four RAM-only network settings and the stock U-Boot `mtd19` rewrite in the [runbook](03-STOCK-RECOVERY-RUNBOOK.md).

---

## 11.7 Donor `AAP321NK_R_2.0` stock backup

**What was considered**

A complete `AAP321NK_R_2.0` reference backup was checked for compatibility because its `mtd19` was also active-slot-B stock and its NAND/UBI geometry matched. **No NAND write was made from it.**

**Why it was rejected**

| Item | R2.0 donor | Target R3.0 |
|---|---|---|
| Vendor software | `HJL.K95p02` / `24.03.00` | `HJL.L91p01` / `24.04.00` |
| Build | 2024-09-27 | 2024-12-27 |
| Stock kernel build | 2024-04-25 | 2024-11-26 |
| Bootloader metadata | `2402_0420` | Newer target chain (`2402_0422` in the compatibility note) |
| `cfg` | R2.0 | R3.0 — never copy donor `cfg` |

The secure-boot root/intermediate trust anchor and partition sizes matched, but the firmware build and boot chain did not. Anti-rollback enforcement was unverified offline, and running an older R2.0 rootfs against the target's R3.0 `cfg` risked config/version problems. The exact firmware/build mismatch makes it unsuitable as a recovery source even though it may look structurally compatible.

**Do not repeat**

- Never flash a stock image from another unit, another firmware build, or a donor backup.
- Never write a whole-device image or copy any donor partition (`mtd0`–`mtd18`, `cfg`, `ART`, `RI`, logs, `user_data`).
- Use only your own complete `104,857,600`-byte raw `mtd19` dump (or the exact verified image matching your unit's build), split with `tools/split_mtd19.py`. If the image matches the field-verified baseline, use that baseline; otherwise generate a new plan from your own dump with `--new-image` after confirming its size/hash.

---

## 11.8 Access workarounds are not repairs

Earlier sessions used U-Boot to load an initramfs or to boot the existing mainline image from `mtd18` manually. Those paths were useful only to get an OpenWrt shell for inspection/backup while stock was broken. They did not repair `mtd19`, and they did not restore the stock boot path. Only the stock U-Boot erase/write of `mtd19` did that.

If the unit can boot mainline from `mtd18` but stock still fails, the recovery is **not** complete. Do not stop there and do not try to "fix" stock by editing env or boot config.

### Not a confirmed dead end: TFTP routing safeguard

The `--local-ip 169.254.155.203 --ifindex <N>` options in `tools/tftp_serve.py` are a preventive Windows routing safeguard for VPN/Tailscale routes covering `169.254.0.0/16`. They were not added because of a proven field failure in the final recovery; using them is optional when no conflicting route exists. See [U-Boot lifeline details §4.5](04-UBOOT-LIFELINE.md#45-tftp-server-behavior-and-windows-routing).

Next: [Port switching](12-PORT-SWITCHING.md).
