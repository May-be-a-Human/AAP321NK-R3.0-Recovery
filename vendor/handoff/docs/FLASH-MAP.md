# FLASH MAP — what this kit writes, and what it must never touch

NAND layout as Linux sees it on `AAP321NK_R_3.0` while stock is running (active slot **B**).
**mtd indices are fixed; the `rootfs` / `rootfs_1` labels are not consistent between stock and
the mainline handoff DTB** — select by MTD number, never by label alone.

| mtd | size | stock label(s) | what it is | this kit |
|---|---|---|---|---|
| 0 | 1.25 M | `0:SBL1` | signed, verified by PBL | **never** |
| 1 | 1.25 M | `0:MIBIB` | partition table | **never** |
| 2,3 | 1 M | `0:BOOTCONFIG`, `…1` | U-Boot A/B config | **never** |
| 4,5 | 2 M | `0:QSEE_1`, `0:QSEE` | TZ firmware (plaintext ELF on this unit) | **never** (read for RE only) |
| 6,7 | 1 M | `0:DEVCFG`, `…_1` | signed device config | **never** |
| 8,9 | 1 M | `0:CDT`, `…_1` | DDR config | **never** |
| **10** | 1.25 M | `0:APPSBLENV` | U-Boot env (`/etc/fw_env.config` → `0x0 0x40000 0x20000 0x2`) | appends `maxcpus=1` to `bootargs`; original saved in `/configs/bootargs.orig` |
| 11 | 2.75 M | `RI` | runtime info | untouched |
| 12,13 | 1.75 M | `0:APPSBL_1`, `0:APPSBL` | signed U-Boot A/B | **never** |
| 14 | 1.25 M | `0:ART` | wifi calibration | untouched |
| **15** | 32 M | `cfg` | UBI → volume `cfg`, mounted `/configs` | **written**: the hook, `rootkeep.sh`, `rootkeep.pw`, `sysupgrade.tgz`, `handoff.off/fired/ack/ack_seen`, logs; optional `odcpe.conf` |
| 16 | 32 M | `cfg_1` | UBI → `cfg_1` (A/B twin) | untouched |
| 17 | 512 K | `0:TRAINING` | DDR training | untouched |
| **18** | 100 M | `rootfs_1` (while stock is running) | UBI slot A: **mainline OpenWrt** on `AAP321NK_R_3.0` | **flash target** for the initial OpenWrt factory image; see below |
| **19** | 100 M | `rootfs` (while stock is running) | UBI slot B: **Stock OS** (Nokia/Airtel/OpenWrt SNAPSHOT 19.x) | **never written** — active stock boot + untouched rollback |
| 20 | 32 M | `log` | UBI → vendor logs / pstore | read for debugging |
| 21 | 12 M | `extfs` | spare | untouched |
| **22** | 171 M | `user_data` | UBI → mounted `/opt` | **written**: `/opt/iduhandoff/` (the kit) |
| 26…34 | — | `kernel`, `wifi_fw`, … | UBI sub-volumes exposed again as sub-devices | — |

## Rootfs slots — geometry, labels, and the flash target

| mtd | offset | size | erasesize | stock `/proc/mtd` label (stock running, active B) | mainline DTB label | role on `AAP321NK_R_3.0` |
|---|---|---|---|---|---|---|
| **18** | `0x055C0000` | `0x06400000` (**100 MiB**) | `0x20000` | `rootfs_1` | `rootfs` | **Mainline OpenWrt (slot A) — initial flash target** |
| **19** | `0x0B9C0000` | `0x06400000` (**100 MiB**) | `0x20000` | `rootfs` | `rootfs_1` | **Stock OS (slot B) — never write** |

The mainline handoff DTB uses **fixed index labels**: `mtd18` = `rootfs`, `mtd19` = `rootfs_1`.
Stock labels the **active** slot `rootfs` and the inactive slot `rootfs_1`, so while stock is
running the stock labels are reversed relative to the DTB.

**Flashing rules (mandatory):**

1. Flash the matching OpenWrt **factory image into `/dev/mtd18` only** (slot A), following
   [`docs/INSTALL-slotA.md` §1](INSTALL-slotA.md#1--flash-openwrt-into-slot-a-mtd18-only).
2. Before flashing, confirm on stock:
   - `mtd18`: offset `0x55c0000`, size `0x6400000`, erasesize `0x20000`, name `rootfs_1`
   - `mtd19`: offset `0xb9c0000`, size `0x6400000`, erasesize `0x20000`, name `rootfs`
3. If the names/geometry differ, or you are running mainline instead of stock, **stop and do not
   flash**. Never use mainline `sysupgrade` to write the stock slot.
4. **Never write, erase, or `ubidetach` `mtd19` (Stock OS).** Never write any other partition
   during the initial OpenWrt flash.
5. Install the hand-off with `stock/install.sh /tmp A`; it uses `kit/owrt_mem.slotA.dtb`
   (`ubi.mtd=rootfs`) and writes slot `A` to `/opt/iduhandoff/slot`. Never use the legacy slot-B
   DTB (`kit/owrt_mem.dtb`, `ubi.mtd=rootfs_1`) on `AAP321NK_R_3.0`.

The OpenWrt slot (`mtd18`) carries UBI volumes `kernel`, `rootfs` (squashfs, mounted through
`ubiblock`), and `rootfs_data` (UBIFS persistent overlay). The stock slot (`mtd19`) carries the
vendor firmware (`kernel`, `wifi_fw`, `bt_fw`, `ubi_rootfs`, `rootfs_data`); it is read-only at
most and is the untouched rollback path.

> **If `mtd19` (Stock OS) was accidentally overwritten or the unit is stuck in a bootloop:** stop
> all flash writes and use the dedicated
> **[AAP321NK-R3.0-Recovery](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery)** method.
> Do not attempt to restore Stock OS with `mtd write` or `ubiformat` from OpenWrt.

## Notes

* **Nothing signed is ever written.**  The only boot-visible change outside `/configs` and `/opt`
  is the `maxcpus=1` word in the U-Boot environment; with a redundant env (two copies, flag `0x2`)
  and the original value saved on the unit, this is recoverable even if power dies mid-write.
* `handoff.ack` lives in **mtd15**, not in mainline's overlay, because mainline formats its
  overlay with zstd and the vendor's kernel cannot read zstd UBIFS (see `docs/DESIGN.md` §5).
* The kit writes `/configs/rootkeep.pw` (mode 0600) only when `ROOTKEEP_PW` is supplied; it is a
  per-unit secret and must never be copied into the repo or backups shared outside the unit.
* To look inside any of these from the other side:
  `ubiattach -m <mtd>` → `mount -t ubifs ubiN:<volname>` (or `ubiN_0` by id) → **always `umount`
  and `ubidetach` afterwards**, and use `sync` before pulling power.
