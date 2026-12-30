# 10. Verification evidence

This section contains **manually curated, sanitized excerpts** from the actual recovery on **2026-12-30**. Raw serial/TFTP logs, full U-Boot environments, stock images, chunk binaries, and per-unit backups are intentionally not part of this repository.

> Raw log files contain local Windows paths, unit MACs/serials, environment values, and vendor identity fields. They stay private. Keep them out of commits and issue attachments.

---

## Evidence files

| File | What it proves |
|---|---|
| [evidence/01-fatal-openwrt-write.md](evidence/01-fatal-openwrt-write.md) | The OpenWrt-side `mtd -q write` returned success and read back with the exact image SHA-256, yet the next stock boot hit ECC failures (PEB 154: `92160`, `93184`, `94208`, `95232`) and `SQUASHFS error: Unable to read fragment cache entry [90bb32]`. This is why OpenWrt-side writing is forbidden for this slot. |
| [evidence/02-uboot-chunk-write-verify.md](evidence/02-uboot-chunk-write-verify.md) | The stock U-Boot rewrite: the command sequence, TFTP byte counts, RAM CRC32 values, `nand erase 0x0b9c0000 0x06400000`, four `nand write` operations with `26214400 bytes written: OK`, four `nand read` + matching CRC32 checks, and the final `reset`. Also records the first `eth0 Down` attempt and the 8th banner cue. |
| [evidence/03-stock-clean-boot-handoff.md](evidence/03-stock-clean-boot-handoff.md) | After reset: U-Boot selects image1, attaches an 800-good/0-bad/0-corrupt UBI, boots stock Linux 5.4.213, mounts squashfs, reports `SOFTWAREVERSION=HJL.L91p01` / `HOMEOSVERSION=24.04.00`, runs the handoff hook, and hands off to mainline Linux 6.18.52 (`r0-c2c86ed`) from `mtd18`. Also lists harmless lines that are present on healthy boots. |
| [evidence/04-mainline-live-verification.md](evidence/04-mainline-live-verification.md) | Live read-only SSH output from mainline: kernel, CPUs, cmdline (`ubi.mtd=rootfs root=/dev/ubiblock0_1`), MTD labels, overlay/`/opt` mounts, slot `A`, DTB/handoff/kernel SHA-256 values, ack service, and UBI volume names. |
| [evidence/05-wifi-bdf-verification.md](evidence/05-wifi-bdf-verification.md) | Vendor board file MD5s, absence of `board-2.bin`, `iwinfo` showing ch1 HE20 and ch36 HE80 both at **30 dBm**, and no board-data errors in dmesg. |
| [evidence/06-failed-attempts.md](evidence/06-failed-attempts.md) | Sanitized excerpts of the dead ends: `ethact eth1`/LAN-side TFTP failure, `saveenv`/custom `bootcmd` bootloop and env-save failures, `NOKIA >` vendor prompt, the first `eth0 Down` chunk-1 TFTP attempt, and the carried-over env state at the start of the successful rewrite. Explanations are in [Failed attempts and dead ends](11-FAILED-ATTEMPTS.md). |

---

## Summary of verified state

| Area | Verified result |
|---|---|
| Stock image written | 104,857,600 bytes, SHA-256 `1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0`, CRC32 `1f6c3502` |
| Writer | Stock U-Boot 2016.01, RAM-only network vars, `nand erase` + 4 × 25 MiB `nand write` |
| Write verification | 4/4 chunks `26214400 bytes written: OK`; 4/4 `nand read` `bytes read: OK`; CRC32 `e676bccc`, `1a2a998d`, `1a4e3d84`, `fe77069d` all matched |
| Stock boot | Linux 5.4.213; UBI 800 good / 0 bad / 0 corrupt PEBs; sequence `205873152`; 5 volumes; squashfs root mounted; vendor profile `HJL.L91p01` / `24.04.00`; no ECC or SQUASHFS errors in the final boot |
| Handoff | Armed; stock hook -> mainline; `/opt/iduhandoff/slot` = `A`; DTB SHA-256 `4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4` = `kit/owrt_mem.slotA.dtb`; `handoff.sh` SHA-256 `22ed763b…`; `owrt_Image` SHA-256 `ebff2a41…` |
| Mainline | Linux 6.18.52 aarch64 (`r0-c2c86ed`), CPUs `0-1`, cmdline includes `ubi.mtd=rootfs root=/dev/ubiblock0_1`, overlay on `ubi0_2`, `/opt` on `ubi1_0`, MTD labels `mtd18 rootfs`, `mtd19 rootfs_1`, `mtd15 cfg`, `mtd22 user_data` |
| Wi-Fi BDF | 2.4 GHz `board.bin` MD5 `3504453c13ef7391bd0c214d97496609`; 5 GHz `board.bin` MD5 `f25d8228794fb1466310ee0f53271888`; `board-2.bin` absent; `phy0-ap0` ch1 HE20 30 dBm; `phy1-ap0` ch36 HE80 30 dBm; no BDF errors |
| NAND writes | `mtd19` only: one `nand erase` + four `nand write` chunks by the operator. **No persistent env write by the operator.** `mtd18` (OpenWrt), signed `mtd0–9`/`mtd11–14`/`mtd17`, `mtd15` (`cfg`), `mtd22` (`user_data`), `ART`/calibration untouched by the `mtd19` restore. |
| `mtd10` (U-Boot env) | **Not factory-pristine, and not restored to pristine by this recovery.** The live env at the start of the successful session still held earlier experimental changes (custom `bootcmd`, duplicated `bootargs` with `maxcpus=1`, `boot_fail_count=4`, `sb_flag=114`). The final `reset` triggered the vendor's own `BOOT FAIL 4 TIMES` env save (`boot_fail_count` 4→5, single-copy `bootargs`) before booting stock cleanly. The verified recovery made **no** `saveenv`/`fw_setenv` and does **not** require env cleanup. See [Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end). |

## Note on an abandoned draft plan

The local working log `mtd19-restore-20261230.log` ends with a preliminary "Boot-path note" that proposed editing `mtd10` environment values (`bootcmd=bootipq`, `boot_fail_count=0`, `sb_flag=114`) and saving them. **That plan was not executed.** The verified final recovery used stock U-Boot RAM-only `setenv` commands, `nand erase`/`nand write` for the four chunks, readback CRC32 checks, and `reset`; the operator made no persistent environment write during that recovery. Do not follow the draft note.

That is separate from an **earlier** experiment on the same unit that did run `saveenv` with a custom `bootcmd` and persisted changes; those changes were still present in the env at the start of the successful session and are covered in [Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end) and [Evidence 06 §B/§E](evidence/06-failed-attempts.md). Do not confuse "the final recovery made no env write" with "`mtd10` is pristine."

## Chain of evidence in the source logs

The working logs used to build these excerpts were:

| Source log | Used for |
|---|---|
| `mtd19-restore-20261230.log` | Successful OpenWrt-side write metadata and post-write hash (Evidence 01A) |
| `logs/stock-ecc-fail-20261230-024945.log` | ECC/SQUASHFS failure after the OpenWrt write (Evidence 01B) |
| `logs/lifeline-stdout-rewrite-20261230-024945.log` | Host-side command injection timeline (Evidence 02A) |
| `uboot-capture.log` | U-Boot write/readback output and the post-reset boot/handoff (Evidence 02B, 03) |
| `mtd19-stock-clean-boot-20261230.log` | Earlier failed attempts plus the final clean boot; only final clean segment is represented in Evidence 03 |
| `uboot-capture-session1.log` | Earlier `ethact eth1`/LAN-side TFTP failure and successful `ethact eth0` + WAN TFTP (Evidence 06 §A) |
| `logs/uboot-capture-20261230-003301.log` | Experimental `saveenv`/custom `bootcmd` bootloop and env-save failures (Evidence 06 §B) |
| `serial-stop-attempt.log` | Vendor `NOKIA >` prompt after serial-stop attempt (Evidence 06 §C) |
| `stock-compat-ref-20261114.md` | Donor `AAP321NK_R_2.0` compatibility check; rejected and never flashed ([Failed attempts §11.7](11-FAILED-ATTEMPTS.md#117-donor-aap321nk_r_20-stock-backup)) |
| Live SSH checks | Mainline and Wi-Fi verification (Evidence 04, 05) |

> **Port switching:** the WAN/LAN cable state for each phase, the Windows static/DHCP commands, and the check that proves each switch are in [Ethernet port switching](12-PORT-SWITCHING.md). The WAN/LAN state affects the TFTP failures in Evidence 06 §A/§D and the post-boot SSH checks in Evidence 04/05.

The canonical machine-readable layout of the chunk split is `recovery/mtd19-uboot-rewrite-plan.json` (local working file, not committed because it contains a local source path). Equivalent checksums are listed in [Artifacts and links](09-ARTIFACTS-AND-LINKS.md#91-stock-image-used-for-the-mtd19-recovery) and [Flash map](02-FLASH-MAP.md#chunk-and-nand-offset-table).

## What was deliberately left out

- Raw logs and `printenv` dumps (unit MACs, serials, identity strings, env values, paths).
- Private stock backup, generated chunks, full `mtd19` image, donor/UBI dumps, `cfg` contents.
- Stock/mainline passwords, SSH keys, `ROOTKEEP_PW`, `/etc/config/wireless`, test-AP credentials.
- Tailscale state, local IPs other than generic LAN/static examples, Windows usernames/paths.
- Per-unit ART/calibration data and UBI UUIDs.
- Unmasked board photos or image metadata. The sanitized photos in [`images/`](images/) mask the per-unit QR/serial stickers, strip EXIF/ICC metadata, and keep only the board landmarks needed for UART wiring and the NAND glitch. Build-host/user identifiers in kernel version strings are replaced with placeholders.
