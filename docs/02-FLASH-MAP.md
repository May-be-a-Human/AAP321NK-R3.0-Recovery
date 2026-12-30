# 2. Flash map and `mtd19` layout

**MTD numbers are fixed. The strings `rootfs` and `rootfs_1` are not.** Stock labels the *active* slot `rootfs`; mainline labels fixed partitions (`mtd18` = `rootfs`, `mtd19` = `rootfs_1`). Always verify by **mtd index and active slot**, never by label alone.

---

## 2.1 Full NAND map (Linux view on the unit)

Labels below are the **mainline OpenWrt** names observed in `/proc/mtd` on the verified unit. Stock may show the `_1` suffix on the other half of an A/B pair; mtd indices and sizes are fixed. The `mtd19` geometry is exact.

| mtd | Size | Mainline label | What it is | Recovery action |
|---:|---|---|---|---|
| 0 | 1.25 M | `0:SBL1` | signed first-stage loader, verified by PBL | **never touch** |
| 1 | 1.25 M | `0:MIBIB` | partition table | **never touch** |
| 2, 3 | 1 M each | `0:BOOTCONFIG`, `0:BOOTCONFIG1` | U-Boot A/B active-slot configuration | **never touch** |
| 4, 5 | 2 M each | `0:QSEE`, `0:QSEE_1` | TrustZone firmware | **never touch** |
| 6, 7 | 1 M each | `0:DEVCFG`, `0:DEVCFG_1` | signed device config | **never touch** |
| 8, 9 | 1 M each | `0:CDT`, `0:CDT_1` | DDR parameters | **never touch** |
| 10 | 1.25 M | `0:APPSBLENV` | U-Boot environment | **never write from Linux; do not `fw_setenv`/`saveenv`**. Read-only inspection at most. |
| 11 | 2.75 M | `RI` | runtime info | untouched |
| 12, 13 | 1.75 M each | `0:APPSBL`, `0:APPSBL_1` | signed U-Boot A/B | **never touch** |
| 14 | 1.25 M | `0:ART` | Wi-Fi calibration (per-unit) | untouched; never publish |
| 15 | 32 M | `cfg` | UBI `cfg`, stock `/configs`; handoff state | untouched during stock restore |
| 16 | 32 M | `cfg_1` | UBI `cfg_1` (twin) | untouched |
| 17 | 512 K | `0:TRAINING` | DDR training | untouched |
| **18** | **100 MiB** (`0x06400000`) | **`rootfs`** (stock labels it `rootfs_1`) | **mainline OpenWrt, slot A** (`kernel`, `rootfs`, `rootfs_data`) | **untouched by this runbook** |
| **19** | **100 MiB** (`0x06400000`) | **`rootfs_1`** (stock labels it `rootfs`) | **stock OS, active slot B** (`kernel`, `wifi_fw`, `bt_fw`, `ubi_rootfs`, `rootfs_data`) | **only target: erase + write four chunks** |
| 20 | 32 M | `log` | vendor logs / pstore | untouched |
| 21 | 12 M | `extfs` | spare/extfs area | untouched |
| 22 | 170.75 M (`0x0aac0000`) | `user_data` | UBI, mounted `/opt` | untouched during stock restore |

Notes:

- `mtd10` is not part of this procedure. Do not use `fw_setenv` or U-Boot `saveenv`. All U-Boot `setenv` commands in this runbook are RAM-only. This unit's persisted env already contains changes from an earlier experiment and is not factory-pristine; the vendor boot path also saves its own env counters during boot. Do not write, clean, or "normalize" `mtd10`; see [Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end).
- `mtd15` is shared handoff state and only touched by handoff/arming/disarming operations (see [Disarm / rollback](08-DISARM-ROLLBACK.md)), never by the `mtd19` erase/write.
- `mtd22` holds `/opt/iduhandoff`; do not reformat or erase it during recovery.

### Label check

From **stock** (active-slot-B unit):

```text
mtd18: ... "rootfs_1"     <- inactive, mainline OpenWrt
mtd19: ... "rootfs"       <- active stock slot B
```

From **mainline OpenWrt on the same unit**:

```text
mtd18: ... "rootfs"       <- running OpenWrt slot A
mtd19: ... "rootfs_1"     <- stock slot B
```

Both views describe the same physical partitions. The recovery writer is **U-Boot**, which addresses NAND by raw offset, not by Linux label.

---

## 2.2 Exact `mtd19` geometry

| Field | Value |
|---|---|
| MTD index | `19` |
| NAND byte offset | `0x0B9C0000` (`194,772,992`) |
| Size | `0x06400000` (`104,857,600` bytes = 100 MiB) |
| Erase block size | `0x00020000` (128 KiB); 800 PEBs |
| End (exclusive) | `0x11DC0000` (`299,630,592`) |
| Recovery chunk size | `0x01900000` (`26,214,400` bytes = 25 MiB) |
| Number of chunks | 4 (`4 × 0x01900000 = 0x06400000`) |
| U-Boot TFTP/RAM load address | `0x44000000` |
| RAM load span per chunk | `0x44000000`–`0x45900000` (below `fdt_high=0x4A400000` and `fdtcontroladdr=4a9d4004`) |
| U-Boot length argument | `0x1900000` (same value as `0x01900000`) |

Why chunks instead of one 100 MiB load? A single image loaded at `0x44000000` would extend past the U-Boot FDT/env area (`fdt_high=0x4A400000`, `fdtcontroladdr=4a9d4004`). 25 MiB per transfer keeps the load buffer and TFTP transfer comfortably below those limits.

### Chunk and NAND offset table

| Chunk | TFTP file | Load address | Length | NAND offset | Size | Field-verified CRC32 | Field-verified SHA-256 |
|---:|---|---|---|---|---|---|---|
| 1 | `mtd19_p1.bin` | `0x44000000` | `0x1900000` | `0x0b9c0000` | `0x01900000` | `e676bccc` | `4f7a33ea40e4440e3747d814c8f044a705e02be17c1c71c6fc4db2c743806144` |
| 2 | `mtd19_p2.bin` | `0x44000000` | `0x1900000` | `0x0d2c0000` | `0x01900000` | `1a2a998d` | `a80d35299e6be8c9829def618a34e233d8ded77910b9eb83e6d658c28d4bd3c9` |
| 3 | `mtd19_p3.bin` | `0x44000000` | `0x1900000` | `0x0ebc0000` | `0x01900000` | `1a4e3d84` | `131e42d634f68181ef034e10fe43c7a7edb2abbf1ce1c4a5d4768c7644c7b0f4` |
| 4 | `mtd19_p4.bin` | `0x44000000` | `0x1900000` | `0x104c0000` | `0x01900000` | `fe77069d` | `8e40ee3fea62eb9e17be84e23a940ae8a815a606b24c000a789b9361a60a4373` |

Whole verified image:

| Field | Value |
|---|---|
| Size | `104,857,600` bytes (`0x06400000`) |
| SHA-256 | `1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0` |
| CRC32 | `1f6c3502` |
| Concatenation check | `mtd19_p1.bin || mtd19_p2.bin || mtd19_p3.bin || mtd19_p4.bin` reproduces the image SHA-256 and CRC32 exactly |

For **your own** raw `mtd19` backup, the offsets/sizes are identical, but the CRC32/SHA-256 values will depend on your backup. Generate and verify a plan from your own backup; never mix chunk files from two different images or plans.

---

## 2.3 NAND-write commands and their exact footprint

The only destructive U-Boot commands are:

```text
nand erase 0x0b9c0000 0x06400000
nand write 0x44000000 0x0b9c0000 0x1900000
nand write 0x44000000 0x0d2c0000 0x1900000
nand write 0x44000000 0x0ebc0000 0x1900000
nand write 0x44000000 0x104c0000 0x1900000
```

Before executing the erase, confirm the U-Boot output line:

```text
NAND erase: device 0 offset 0xb9c0000, size 0x6400000
```

Before each write, confirm the expected line, for example:

```text
NAND write: device 0 offset 0xb9c0000, size 0x1900000
```

and the completion line:

```text
 26214400 bytes written: OK
```

If U-Boot prints any offset/size other than the table above, **stop**. Do not continue with a mismatched command.

Next: [Stock recovery runbook](03-STOCK-RECOVERY-RUNBOOK.md).
