# Evidence 03 — Clean stock boot and handoff to mainline after the rewrite

Sanitized excerpt from the serial capture immediately after the `reset` command in [Evidence 02](02-uboot-chunk-write-verify.md). Source: `recovery/uboot-capture.log` (local raw capture; not committed). PBL/SBL/QSEE boot-timing lines, mount progress, UBIFS UUIDs, and unrelated vendor output are omitted. Build-host/user identifiers are replaced with placeholders. No MAC, serial, credential, or per-unit identity field is included.

> The local file `recovery/mtd19-stock-clean-boot-20261230.log` also contains earlier failed attempts before this final clean boot; only the successful final segment is excerpted here. A keyword check of this reset segment found zero occurrences of `ecc failure`, `ECC error`, `SQUASHFS error`, `empty MTD`, and `qpic_nand_read_page`.

```text
IPQ5018# reset
resetting ...

... (PBL, SBL1, QSEE, U-Boot banner, and NAND init omitted) ...

current active image partition is image1..
ubi0: attaching mtd1
ubi0: scanning is finished
ubi0: attached mtd1 (name "mtd=0", size 100 MiB)
ubi0: PEB size: 131072 bytes (128 KiB), LEB size: 126976 bytes
ubi0: min./max. I/O unit sizes: 2048/2048, sub-page size 2048
ubi0: VID header offset: 2048 (aligned 2048), data offset: 4096
ubi0: good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0
ubi0: user volume: 5, internal volumes: 1, max. volumes count: 128
ubi0: max/mean erase counter: 5/2, WL threshold: 4096, image sequence number: 205873152
ubi0: available PEBs: 0, total reserved PEBs: 800, PEBs reserved for bad PEB handling: 80
Read 0 bytes from volume kernel to 44000000
Read 0 bytes from volume ubi_rootfs to 46000028
[    0.000000] Linux version 5.4.213 (<build-user>@<build-host>) (gcc version 7.5.0 (OpenWrt GCC 7.5.0 unknown)) #0 SMP PREEMPT Tue Nov 26 08:20:58 2024
[    0.000000] Kernel command line: console=ttyMSM0,115200n8 bootversion=u-boot-2016.01_2402_0420 ubi.mtd=rootfs root=mtd:ubi_rootfs rootfstype=squashfs rootwait maxcpus=1 bootversion=u-boot-2016.01_2402_0420 ubi.mtd=rootfs root=mtd:ubi_rootfs rootfstype=squashfs rootwait swiotlb=1 coherent_pool=2M
[    3.113743] squashfs: version 4.0 (2009/01/31) Phillip Lougher
[    5.388550] mtdsplit: no squashfs found in "rootfs"
[    6.675599] ubi0: attaching mtd19
[    7.103870] ubi0: scanning is finished
[    7.110736] ubi0: attached mtd19 (name "rootfs", size 100 MiB)
[    7.110770] ubi0: PEB size: 131072 bytes (128 KiB), LEB size: 126976 bytes
[    7.115455] ubi0: min./max. I/O unit sizes: 2048/2048, sub-page size 2048
[    7.122369] ubi0: VID header offset: 2048 (aligned 2048), data offset: 4096
[    7.129170] ubi0: good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0
[    7.136032] ubi0: user volume: 5, internal volumes: 1, max. volumes count: 128
[    7.142225] ubi0: max/mean erase counter: 5/2, WL threshold: 4096, image sequence number: 205873152
[    7.149225] ubi0: available PEBs: 64, total reserved PEBs: 736, PEBs reserved for bad PEB handling: 16
[    7.158205] ubi0: background thread "ubi_bgt0d" started, PID 80
[    7.171308] ubi: mtd19 is already attached to ubi0
[    7.186516] VFS: Mounted root (squashfs filesystem) readonly on device 31:26.
...
SOFTWAREVERSION=HJL.L91p01
COPYRIGHT=NOKIA
HOMEOSVERSION=24.04.00
...
[iduhandoff] rc.local RAN
[iduhandoff] /configs visible -> starting keeper
[iduhandoff] running hook
iduhandoff: handing off to mainline in 4s (disarm: touch /configs/handoff.off)
[    0.000000] Linux version 6.18.52 (<ci-runner>) (aarch64-openwrt-linux-musl-gcc (OpenWrt GCC 14.4.0 r0-c2c86ed) 14.4.0, GNU ld (GNU Binutils) 2.46.1) #0 SMP Tue Dec 29 08:43:41 2026
[    0.000000] Kernel command line: console=ttyMSM0,115200n8 earlycon loglevel=7 ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs rootwait swiotlb=1 coherent_pool=2M root=/dev/ubiblock0_1 swiotlb=1 coherent_pool=2M
[    0.468051] squashfs: version 4.0 (2009/01/31) Phillip Lougher
[    0.978480] mtdsplit: no squashfs found in "rootfs"
[    2.340451] ubi0: attaching mtd18
[    3.286627] ubi0: scanning is finished
[    3.341761] ubi0: attached mtd18 (name "rootfs", size 100 MiB)
[    3.341835] ubi0: PEB size: 131072 bytes (128 KiB), LEB size: 126976 bytes
[    3.360237] ubi0: good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0
[    3.367034] ubi0: user volume: 3, internal volumes: 1, max. volumes count: 128
[    3.373278] ubi0: max/mean erase counter: 16/10, WL threshold: 4096, image sequence number: 1828325471
[    3.420596] VFS: Mounted root (squashfs filesystem) readonly on device 254:0.
...
[   12.600114] UBIFS (ubi0:2): UBIFS: mounted UBI device 0, volume 2, name "rootfs_data"
...
```

## What this establishes

| Claim | Evidence in excerpt |
|---|---|
| U-Boot selected the stock slot (image1) | `current active image partition is image1..` |
| Stock U-Boot attached a healthy 100 MiB UBI with all 800 PEBs | `ubi0: good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0`, `image sequence number: 205873152` |
| Stock kernel ran and mounted its squashfs root | `Linux version 5.4.213`, `VFS: Mounted root (squashfs filesystem) readonly on device 31:26.` |
| Stock kernel attached `mtd19` UBI cleanly | `ubi0: attached mtd19 (name "rootfs", size 100 MiB)` with `800 good / 0 bad / 0 corrupt PEBs` |
| Vendor identity matched the expected profile | `SOFTWAREVERSION=HJL.L91p01`, `HOMEOSVERSION=24.04.00` |
| Handoff hook ran and switched to mainline from slot A | `iduhandoff: handing off to mainline in 4s`, then Linux `6.18.52` (`r0-c2c86ed`), `ubi.mtd=rootfs` → `ubi0: attached mtd18 (name "rootfs", size 100 MiB)` |
| Mainline overlay mounted | `UBIFS (ubi0:2): ... name "rootfs_data"` |

## Harmless lines that also appear on this healthy boot

A reader comparing a new log to this one should not mistake these for failures; they were present in the verified clean boot:

- `Read 0 bytes from volume kernel to 44000000` / `Read 0 bytes from volume ubi_rootfs to 46000028` — U-Boot messages before the stock kernel starts.
- `ERR: get factory_reset_flag but failed 0 times ...` through `timeout, assigned as 0` — vendor init noise.
- `MSG: mount -t squashfs -root /dev/ubiblock18_3 /tmp/backup_rootfs failed` — vendor boot-time backup mount attempt; it detaches `ubi18` and continues to the handoff.
- `check access for rdinit=/init failed: -2, ignoring` — mainline kernel message, present on the verified healthy mainline boot.

The actual failure signatures from the broken state were `qpic_nand_read_page_scope_multi_page: ecc failure`, `ubi_io_read: error -74 (ECC error)`, `SQUASHFS error`, and `ubi0: empty MTD device detected`. None appear in this reset segment.
