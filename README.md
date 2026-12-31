# AAP321NK R3.0 Stock Recovery

> [!IMPORTANT]
> Made this repo using OpenCode to help someone in same situation to recover their router without wasting much time on this,
>
> **ALWAYS USE YOUR OWN BACKUPS TO RESTORE IF YOU HAVE THEM.**

Field-verified recovery kit for an **Airtel/Nokia AAP321NK_R_3.0** (`IPQ5018` + `QCN6122`, 512 MiB NAND) whose active **slot B stock OS on `mtd19`** was left unbootable by an OpenWrt-side write, while mainline OpenWrt remained intact in **slot A (`mtd18`)**.

This repository records the exact recovery that worked, the checksums and partition boundaries that make it repeatable, and the short post-recovery checks for the TrustZone handoff and Wi-Fi board data (BDF).

> **Status:** verified in the field on 2026-12-30. The unit cold-boots stock, hands off to mainline OpenWrt from `mtd18`, and runs both Wi-Fi radios at **30 dBm** with the vendor board files restored from the stock `wifi_fw` volume.

> [!WARNING]
> **Unofficial, use at your own risk.** This is an independent community write-up, not affiliated with or endorsed by Airtel, Nokia, Qualcomm, OpenWrt, or any other vendor or project. Flashing or recovering firmware can permanently damage your device, erase data, void warranties, and may breach operator or ISP terms. Read the [disclaimer and legal notice](#disclaimer-and-legal-notice) before doing anything.

---

## Disclaimer and legal notice

This repository is an independent, unofficial account of one recovery, shared for educational and repair-reference purposes only. It is not a supported product, official service manual, or legal/security/financial/insurance advice. All product names, trademarks, firmware, software, board data, and other third-party materials remain the property of their respective owners and are used only for identification and descriptive purposes. No affiliation, sponsorship, endorsement, authorization, or partnership with Airtel, Nokia, Qualcomm, OpenWrt, or any other vendor or rights holder is claimed or implied.

- **No warranty.** Everything here is provided **"AS IS"**, without warranty of any kind, express or implied, including merchantability, fitness for a particular purpose, accuracy, completeness, availability, or non-infringement. Procedures, scripts, checksums, links, and observations may contain errors, become outdated, or behave differently on other hardware, firmware versions, or revisions.
- **Use at your own risk.** You are solely responsible for any direct, indirect, incidental, consequential, or other loss or damage, including bricked or damaged devices, lost data, lost configuration, network or service interruption, security issues, warranty or contract problems, and legal or regulatory consequences. No author or contributor accepts liability for any such loss or damage.
- **Your backups, your device, your authorization.** Always keep and use your own verified backups before writing anything. Do not use these procedures on a device you do not own or are not authorized to service. A stock image, backup, partition layout, or credential from one unit or firmware build may not work on another.
- **Legal and contractual compliance.** Flashing, bootloader access, service modification, and use of third-party firmware may be restricted by law, regulation, warranty terms, or your operator/ISP contract. It is your responsibility to check and comply with all applicable rules before proceeding.
- **No proprietary firmware or secrets distributed.** This repository deliberately excludes raw vendor firmware, generated NAND chunks, per-unit backups, keys, certificates, password hashes, serial/MAC identity data, and other private material. Do not add or redistribute such material unless you have the legal right to do so.
- **Third-party material and licensing.** Original material in this repository is provided under GPL-2.0 (see [LICENSE](LICENSE)). The vendored [`vendor/handoff/`](vendor/handoff/PINNED-UPSTREAM.md) snapshot retains its upstream GPL-2.0 license and provenance; other third-party files, names, and marks remain under their own terms. GPL-2.0 does not grant rights to vendor firmware, BDF/board data, credentials, or trademarks.
- **Corrections and rights-holder requests.** If you find an error, or if you are a rights holder and believe material here infringes your rights or was included in error, please open an issue or contact the repository owner so it can be reviewed and corrected or removed.

---

## What this recovery fixes

A verified full raw stock image was first written to `mtd19` from OpenWrt with `mtd -q write`. Linux readback matched the image SHA-256, but on the next boot the stock loader reported NAND ECC failures while reading the UBI volume (`PEB 154:92160` through `95232`) and then `SQUASHFS error: Unable to read fragment cache entry [90bb32]`.

Rewriting the same verified image **through the stock U-Boot** with `nand erase` + four 25 MiB TFTP chunks + `nand write` fixed the ECC layout issue. Every chunk passed CRC32 on TFTP load and again after `nand read` from NAND. The stock OS then booted cleanly, and the already-installed slot-A handoff resumed booting mainline OpenWrt.

**Do not use `mtd write` or `ubiformat` from OpenWrt to restore this stock slot.**

> **Before improvising, read [Failed attempts and dead ends](docs/11-FAILED-ATTEMPTS.md).** It records every approach that was tried or considered — including the OpenWrt `mtd` write, U-Boot `ethact=eth1`, a serial `NOKIA >` stop attempt, an experimental `saveenv`/custom `bootcmd` bootloop, an abandoned `mtd10` edit draft, and a rejected R2.0 donor image — with the exact failure signatures, why each failed, and the safe alternative.
>
> **Port switching is explicit too:** [Ethernet port switching](docs/12-PORT-SWITCHING.md) lists every WAN/LAN move in order. In short: start on **LAN** for preflight, move the cable to **WAN** before U-Boot/TFTP, leave it on WAN through reset and boot, then move it back to **LAN** after mainline (or disarmed stock) is up. Leave laptop Wi-Fi untouched.

---

## At a glance

| Item | Value |
|---|---|
| Target unit | `AAP321NK_R_3.0`, stock active on slot **B** (`mtd19`), OpenWrt in slot **A** (`mtd18`) |
| Only partition written | `mtd19`: offset `0x0B9C0000`, size `0x06400000` (100 MiB, 800 × 128 KiB PEBs) |
| Writer used for final recovery | stock U-Boot 2016.01 over serial, TFTP chunks loaded at RAM `0x44000000` |
| Chunk layout | 4 × 25 MiB (`0x01900000` / `0x1900000` bytes) |
| Verified stock image | 104,857,600 bytes, SHA-256 `1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0`, CRC32 `1f6c3502` |
| Post-write proof | 4/4 chunks `bytes written: OK`; 4/4 `nand read` + CRC32 matched |
| Stock boot proof | Linux 5.4.213, `SOFTWAREVERSION=HJL.L91p01`, `HOMEOSVERSION=24.04.00`, UBI `800 good / 0 bad / 0 corrupt PEBs`, no ECC/SQUASHFS errors |
| Handoff proof | `/opt/iduhandoff/slot` = `A`; slot-A DTB sha256 `4cbdadb7…`; mainline Linux 6.18.52 `aarch64`, CPUs `0-1`, overlay + `/opt` mounted |
| Wi-Fi proof | vendor `board.bin` files installed; `phy0-ap0` and `phy1-ap0` both at 30 dBm |
| Offline handoff kit | pinned public snapshot in [`vendor/handoff/`](vendor/handoff/PINNED-UPSTREAM.md), including slot-A DTB, scripts, device helpers and the verified mainline `owrt_Image` |

The verified stock-image checksums identify the exact private backup used for this recovery. A raw `mtd19` dump from another unit or firmware build will have different UBI contents and checksums. Use your own complete 100 MiB raw `mtd19` dump; see the helper's `--new-image` mode.

---

## Safety rules — read before doing anything

- **Scope is `mtd19` only.** Never write `mtd18` (OpenWrt), `mtd15`/`mtd16` (`cfg`/`cfg_1`), `mtd22` (`user_data`), or any other partition during this recovery.
- **Never write** `mtd0`–`mtd9`, `mtd11`–`mtd14`, or `mtd17` (signed boot chain, `BOOTCONFIG`, `ART`, `RI`, training data), and never write a whole-device image.
- **Never touch `mtd2`/`mtd3` (`BOOTCONFIG`).** `mtd10` (`APPSBLENV`) is read-only at most. Do **not** run `fw_setenv`, `saveenv`, or any environment-save command, and do not try to "clean up" or normalize the U-Boot environment. The network changes below live in U-Boot RAM only. **Important:** this unit's persistent env was already modified by an earlier failed `saveenv` experiment; the final recovery did not restore it and still booted cleanly. See [Failed attempts §11.5](docs/11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end).
- **Do not use `mtd -q write` or `ubiformat` in OpenWrt for this stock image.** The stock U-Boot path in this repo is the verified method.
- **Do not change or disconnect laptop Wi-Fi.** Use a wired Ethernet adapter for the recovery link. Follow the [exact WAN/LAN switch sequence](docs/12-PORT-SWITCHING.md): router **LAN** for LAN SSH/preflight and post-boot checks, router **WAN** for U-Boot/TFTP. Laptop wired Ethernet uses `169.254.155.203/16` (no gateway) on WAN; the router's U-Boot uses `169.254.155.20/16`.
- **One serial owner only.** Never open the UART port in two programs at once; close `watch_boot.py` before starting `uboot_lifeline.py` on the same port.
- **Do not power off during `nand erase` or `nand write`, and do not leave NAND pin 2 grounded.** Apply the pin-2 (DO) glitch to GND only at the RED or ORANGE cue; stop at GREEN (`IPQ5018#`).
- **Never publish** per-unit backups, stock/root passwords, SSH keys, test-AP credentials, `/etc/config/wireless`, Tailscale state, `cfg` contents, serial/MAC identity data, or unsanitized raw logs. This repo contains only sanitized excerpts and scripts.

If any step does not match the stated expected output, **stop and read [Troubleshooting](docs/07-TROUBLESHOOTING.md)**. Do not improvise writes to other partitions.

---

## Hardware connections and NAND glitch point

These sanitized photos of the **AAP321NK_R_3.0** board show the exact landmarks used in this procedure. Per-unit QR/serial labels are masked and image metadata is stripped in the copies in this repository.

### UART console header `J15`

![AAP321NK R3.0 UART header J15 with GND, TX and RX marked](docs/images/board-uart-pinout.jpg)

Board `J15` pin order (top to bottom in the photo):

| Board `J15` pin | Landmark on the board | Connect to USB-to-TTL adapter |
|---|---|---|
| **GND** | at the `J15` name/silkscreen (top pin) | **GND** |
| **TX** | middle pin, between `J15` and the white triangle | **RXD** |
| **RX** | at the white triangle mark on the board (bottom pin) | **TXD** |

TX and RX are **crossed**: the adapter's receive pin goes to the board's transmit pin and vice versa. Use **3.3 V logic only** and do not use a 5 V TTL adapter. See [UART serial connection](docs/04-UBOOT-LIFELINE.md#41-serial-connection).

### USB-to-TTL adapter pins

![USB-to-TTL adapter with TXD, RXD and GND circled](docs/images/usb-ttl-adapter-pins.jpg)

Use only the circled pins **TXD**, **RXD**, and **GND**. The adapter must be configured for **3.3 V logic** before connecting. Connect **GND → GND** (common ground), **adapter TXD → board RX**, and **adapter RXD → board TX**. Leave the adapter's **5V, VCC, and 3V3** header pins unconnected to the board — in particular, never connect 5V to the board UART header unless you have verified it is safe.

### NAND pin-2 glitch: U2 pin 2 to the gold-coated ground ring

![AAP321NK R3.0 U2 pin 2 and gold-coated screw hole ground ring](docs/images/board-glitch-ground-point.jpg)

- **Pin 2** is at **U2** in the bottom-right corner: it is the pin immediately next to the **white dot** on U2 (marked `pin 2` in the photo).
- The ground point is the **gold-coated screw hole / ground ring** just above U2 (marked `GND/ground ring` in the photo).
- Briefly short **U2 pin 2 to that gold-coated ground ring only**: about 1 second at **RED** (`U-Boot 2016.01`), or hold through the `Erasing NAND...` / `Writing to NAND...` lines (~3–5 s) at **ORANGE** (`Saving Environment to NAND`), then release. At **GREEN** (`IPQ5018#`), stop shorting and keep the unit powered.
- Never short any other U2 pin, never hold pin 2 grounded continuously, and do not touch pins 1, 3–8 or any power rail. See [NAND glitch safety](docs/01-PREREQUISITES.md#nand-glitch-safety) and [runbook Step 5](docs/03-STOCK-RECOVERY-RUNBOOK.md#step-5--cold-boot-and-catch-the-u-boot-prompt-with-the-nand-cue).

---

## Recovery path

1. **[Prerequisites and Go/No-Go preflight](docs/01-PREREQUISITES.md)** — confirm slot layout, gather serial/TFTP/NAND-glitch hardware, verify backups and private files.
2. **[Flash map](docs/02-FLASH-MAP.md)** — understand the 100 MiB `mtd19` target and why stock/mainline label names are reversed.
3. **[Stock recovery runbook](docs/03-STOCK-RECOVERY-RUNBOOK.md)** — split the verified stock backup, start TFTP + lifeline, catch `IPQ5018#`, erase/write four chunks, verify readback, reset.
4. **[U-Boot lifeline details](docs/04-UBOOT-LIFELINE.md)** — serial cues, RAM-only U-Boot commands, command-injection discipline.
5. **[Handoff verification](docs/05-HANDOFF-VERIFY.md)** — confirm stock clean boot → handoff → mainline, slot-A DTB, overlay and `/opt`.
6. **[Wi-Fi BDF fix](docs/06-WIFI-BDF-FIX.md)** — Release v1.1+ (`r0-ee41c9d`+) images install vendor board files automatically at first boot (`S09aap321nk-wifi-bdf`); verify only. Previous builds (including the vendored `r0-c2c86ed` kernel) use the manual script from the stock `wifi_fw` volume and require a reboot. Verify vendor board files/absence of `board-2.bin` and full 30 dBm TX power.
7. **[Troubleshooting](docs/07-TROUBLESHOOTING.md)** and **[Disarm / rollback](docs/08-DISARM-ROLLBACK.md)** — failure signatures, keeping the unit in stock, undoing Wi-Fi changes.
8. **[Artifacts and links](docs/09-ARTIFACTS-AND-LINKS.md)** — verified stock chunk table, OpenWrt build/artifact links, handoff repository links and hashes. The safe public handoff kit is vendored offline in [`vendor/handoff/`](vendor/handoff/PINNED-UPSTREAM.md).
9. **[Verification evidence](docs/10-EVIDENCE.md)** — sanitized command/CRC excerpts from the actual recovery.
10. **[Failed attempts and dead ends](docs/11-FAILED-ATTEMPTS.md)** — everything tried or considered that failed or was rejected, with exact signatures and safe alternatives.
11. **[Ethernet port switching](docs/12-PORT-SWITCHING.md)** — every LAN→WAN→LAN cable move, host IP change, and expected check for each phase.

### Short version of the write sequence

**Cable/port check:** be on router **LAN** for initial preflight, move the wired cable to router **WAN** before TFTP/U-Boot work, leave it on WAN through reset/boot, then move it back to **LAN** after mainline (or disarmed stock) is up. Wi-Fi stays untouched. Full detail: [12-PORT-SWITCHING.md](docs/12-PORT-SWITCHING.md).

After the lifeline shows GREEN and `printenv` has returned, send **one step at a time**:

```text
# Step 6 — RAM-only network settings
setenv ethact eth0
setenv ipaddr 169.254.155.20
setenv serverip 169.254.155.203
setenv netmask 255.255.0.0

# For each chunk N = 1..4:
tftpboot 0x44000000 mtd19_pN.bin
crc32 0x44000000 0x1900000
# Before chunk 1 only:
nand erase 0x0b9c0000 0x06400000
nand write 0x44000000 <chunk_N_offset> 0x1900000

# After all four writes:
nand read 0x44000000 <chunk_N_offset> 0x1900000
crc32 0x44000000 0x1900000
# Repeat read + CRC for N = 1..4, then:
reset
```

The four offsets are `0x0b9c0000`, `0x0d2c0000`, `0x0ebc0000`, `0x104c0000`; the expected CRC32 values are `e676bccc`, `1a2a998d`, `1a4e3d84`, `fe77069d`. Exact per-step commands are generated by `tools/split_mtd19.py` into `dist/mtd19-chunks/uboot-commands.md`; never paste that whole file into `uboot_cmd.txt`. Never run `saveenv`; only the RAM-only network variables and the lifeline's RAM-only `setenv bootdelay 1` keepalive are used.

---

## Repository layout

```text
aap321nk-recovery/
├── README.md
├── LICENSE                         GPL-2.0
├── SHA256SUMS                      hashes of all tracked repo files
├── .gitattributes / .gitignore
├── vendor/
│   └── handoff/                    pinned public handoff kit + mainline owrt_Image (optional reinstall)
├── docs/
│   ├── 01-PREREQUISITES.md
│   ├── 02-FLASH-MAP.md
│   ├── 03-STOCK-RECOVERY-RUNBOOK.md
│   ├── 04-UBOOT-LIFELINE.md
│   ├── 05-HANDOFF-VERIFY.md
│   ├── 06-WIFI-BDF-FIX.md
│   ├── 07-TROUBLESHOOTING.md
│   ├── 08-DISARM-ROLLBACK.md
│   ├── 09-ARTIFACTS-AND-LINKS.md
│   ├── 10-EVIDENCE.md
│   ├── 11-FAILED-ATTEMPTS.md       what failed/was rejected and why
│   ├── 12-PORT-SWITCHING.md        every LAN/WAN cable switch and check
│   ├── images/                     sanitized board/UART/glitch photos (QR/serial labels masked)
│   └── evidence/                   sanitized excerpts only
└── tools/
    ├── split_mtd19.py              verify/split stock backup; generate plan + step checklist
    ├── uboot_lifeline.py           configurable serial cues + U-Boot prompt/keepalive + command injection
    ├── watch_boot.py               configurable read-only glitch-cue watcher
    ├── tftp_serve.py               read-only TFTP server with Windows --local-ip/--ifindex support
    ├── wifi-bdf-fix.sh             extract vendor BDFs from stock wifi_fw on the mainline side
    └── check_hashes.py             cross-platform verifier for SHA256SUMS
```

Generated chunks, logs, private backups, and vendor firmware images are intentionally excluded by `.gitignore` and are not committed. The vendored `vendor/handoff/` tree is the public, credential-free handoff kit plus the public mainline OpenWrt `owrt_Image`; see [its provenance note](vendor/handoff/PINNED-UPSTREAM.md).

---

## Quick start (host commands)

```powershell
# 1. Verify this repository's own files
python tools/check_hashes.py

# 2. Check your private full raw mtd19 stock backup
python tools/split_mtd19.py check <private-mtd19-backup.bin>

# 3. Split it into the four verified-layout TFTP chunks and generate a checklist
python tools/split_mtd19.py split <private-mtd19-backup.bin> dist/mtd19-chunks
python tools/split_mtd19.py verify dist/mtd19-chunks/rewrite-plan.json

# 4. With wired Ethernet on router WAN and adapter at 169.254.155.203/16,
#    start the read-only TFTP server (example Windows options; see runbook for --ifindex)
python tools/tftp_serve.py dist/mtd19-chunks --bind 0.0.0.0 --port 69 --local-ip 169.254.155.203 --ifindex <N>

# 5. In a second terminal, start the lifeline (use your actual port)
python tools/uboot_lifeline.py --port <PORT>

# 6. Optional (only if handoff verification/later reinstall needs it):
#    inspect provenance and use the offline kit in vendor/handoff/
```

Then follow [docs/03-STOCK-RECOVERY-RUNBOOK.md](docs/03-STOCK-RECOVERY-RUNBOOK.md) and [docs/12-PORT-SWITCHING.md](docs/12-PORT-SWITCHING.md). The optional handoff reinstall commands are in [vendor/handoff/PINNED-UPSTREAM.md](vendor/handoff/PINNED-UPSTREAM.md).

---

## Verified external references

| Resource | Location |
|---|---|
| Mainline OpenWrt source / build repo | <https://github.com/May-be-a-Human/Nokia-AAP321NK> (branch `AAP321NK`; current head verified 2026-12-31 as `ee41c9d48452442c018421259e513b96b73a51d4`, Release [`v1.1`](https://github.com/May-be-a-Human/Nokia-AAP321NK/releases/tag/v1.1)) |
| OpenWrt build workflow | <https://github.com/May-be-a-Human/Nokia-AAP321NK/actions/workflows/build-aap321nk.yml> |
| OpenWrt Actions run used here (historical, pre-v1.1) | <https://github.com/May-be-a-Human/Nokia-AAP321NK/actions/runs/52484191854> (`r0-c2c86ed`, artifact `AAP321NK-OpenWRT-v1.1`; older than the GitHub Release `v1.1`) |
| Handoff repository | <https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff> (branch `AAP321NK-R3.0`, verified head `3cdfc888460d0922eef3082228e5d64283eeb714`) |
| Slot-A install runbook (pinned) | <https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/INSTALL-slotA.md> |
| Handoff recovery notes (pinned) | <https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/RECOVERY.md> |
| Wi-Fi power fix upstream doc (pinned) | <https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/WIFI-POWER-FIX.md> |

Full checksums and artifact details are in [docs/09-ARTIFACTS-AND-LINKS.md](docs/09-ARTIFACTS-AND-LINKS.md).

---

## Offline recovery files included

Only safe, public recovery files are committed:

| Location | What it contains | When it is needed |
|---|---|---|
| `tools/` | `split_mtd19.py`, `uboot_lifeline.py`, `watch_boot.py`, `tftp_serve.py`, `wifi-bdf-fix.sh`, `check_hashes.py` | Always for host-side staging/lifeline and Wi-Fi fix |
| [`vendor/handoff/`](vendor/handoff/PINNED-UPSTREAM.md) | Pinned public handoff snapshot from commit `3cdfc88` (2026-12-31): slot-A/slot-B DTBs, pre-v1.1 `owrt_Image` (`r0-c2c86ed`), stock/mainline install/uninstall/verify scripts, payload, device helpers and build tools | Optional, only if handoff verification fails and reinstall is required. The vendored kernel predates Release v1.1, so offline reinstall uses the previous-build manual ack/BDF method (`mainline/install.sh` + `tools/wifi-bdf-fix.sh` + reboot); Release v1.1+ (`r0-ee41c9d`+) images run ack/BDF automatically at first boot |
| `docs/` | Runbook, flash map, port-switch table, failed attempts, sanitized photos and evidence | Reference |

The 41 files from the pinned upstream tree (commit `3cdfc88`) are byte-identical to upstream; this repository only edits `vendor/handoff/.gitignore` (to allow tracking the kernel), adds the public pre-v1.1 `kit/owrt_Image`, and adds the provenance note. Verify with `cd vendor/handoff && md5sum -c MANIFEST.md5` and with the repository-wide `python tools/check_hashes.py`.

## What is intentionally not in this repository

- **No raw `mtd19` stock image, generated TFTP chunks, UBI volume dump, or vendor firmware image.** The stock image contains vendor rootfs security material (embedded keys/certificates and password hashes) and is per-unit firmware, so it stays private. Generate `dist/mtd19-chunks/mtd19_p1..p4.bin` locally from a verified private backup as shown in [Quick start](#quick-start-host-commands); `dist/` is gitignored.
- No vendor `wifi_fw`/BDF dumps, per-unit identity, `cfg` contents, ART/calibration data, board serial/MAC identities, or `user_data`.
- No passwords, SSH private keys, `ROOTKEEP_PW`, `/etc/config/wireless`, test-AP credentials, Tailscale state, or raw serial/TFTP logs.
- No unmasked board photos or image metadata. The three photos in `docs/images/` have per-unit QR/serial stickers masked, no EXIF/location data, and no full-resolution per-unit label images are committed.
- No prebuilt host executable. The host scripts are plain Python 3 / POSIX `sh` source. The only prebuilt binaries are the vendored, public, device-side handoff helpers (`kit/idu_tool`, `kit/idu_guard`) and the public mainline OpenWrt kernel `kit/owrt_Image` inside `vendor/handoff/`.

Use [docs/09-ARTIFACTS-AND-LINKS.md](docs/09-ARTIFACTS-AND-LINKS.md) to obtain or rebuild the OpenWrt factory image from its public source repository. Use your own private per-unit stock backup for `mtd19` and stage its chunks locally.

---

## License and provenance

GPL-2.0; see [LICENSE](LICENSE). The recovery procedure, helper scripts, handoff flow and Wi-Fi BDF fix were developed for and verified on this AAP321NK_R_3.0 unit. The Wi-Fi script and handoff design originate from the public [AAP321NK-R3.0-Handoff](https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff) project; its pinned public snapshot is vendored under [`vendor/handoff/`](vendor/handoff/PINNED-UPSTREAM.md) with its own [GPL-2.0 license](vendor/handoff/LICENSE). Vendor firmware, Qualcomm board data, BDF files, trademarks and other third-party material remain the property of their respective owners and are not redistributed here. This project is unofficial and unaffiliated with those owners; see the [disclaimer and legal notice](#disclaimer-and-legal-notice).
