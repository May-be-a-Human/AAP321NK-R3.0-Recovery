# Evidence 01 — OpenWrt-side `mtd write` left stock unbootable

Sanitized excerpts from the failed first restore attempt on 2026-12-30. Paths and build-host/user identifiers are replaced with placeholders; no credential, MAC, serial, or per-unit identity fields are copied here.

## A. The OpenWrt-side write itself looked successful

Source: `recovery/mtd19-restore-20261230.log` (local working log, not committed).

```text
Target live mtd19:
  name: rootfs_1
  offset: 194772992 (0xb9c0000)
  size: 104857600 (0x6400000, 800 x 128 KiB PEBs)
  erasesize: 131072
  health before write: good PEBs 800, bad PEBs 0, corrupted PEBs 0

Source candidate:
  <private-stock-backup>\mtd19_rootfs_1.bin
  size: 104857600
  SHA-256: 1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0
  identity: HJL.L91p01 / 24.04.00 / build 20241227

Pre-write live mtd19 SHA-256:
  b380e34384f71981b90bc04bcfb579fbd36b180e15e68867b13b06ef1d623292

Transfer:
  Copied candidate to router over SSH/SCP
  On-router size: 104857600
  On-router SHA-256: 1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0

Write:
  Command: mtd -q write /tmp/mtd19_rootfs_1.bin /dev/mtd19
  mtd_write_rc=0; sync issued
  No other MTD partition was written.

Post-write readback:
  SHA-256 of /dev/mtd19ro:
  1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0
  Exact match with verified candidate.
```

So the image was complete, transferred correctly, and read back from `/dev/mtd19` at the byte level. The failure showed up only when the **stock** boot path tried to use it.

> The working log also contained a preliminary "boot-path note" proposing to edit `mtd10` U-Boot environment values (`bootcmd`, `boot_fail_count`, `sb_flag`) before booting. **That draft plan was never used.** The final recovery made no persistent env write by the operator: it only set RAM-only network variables, wrote the stock slot from U-Boot, verified readback, and reset. The env was already non-pristine from an earlier experiment and the vendor boot path saved its own state after reset; see [Failed attempts §11.5](../11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end) and [Evidence 02](02-uboot-chunk-write-verify.md).

## B. Next boot: stock-side ECC failures and SQUASHFS errors

Source: `recovery/logs/stock-ecc-fail-20261230-024945.log` (local working log, not committed; timestamps and unrelated vendor boot noise omitted).

```text
U-Boot 2016.01 (Apr 25 2024 - 05:29:17 +0000)
Saving Environment to NAND...
ubi0: PEB size: 131072 bytes (128 KiB), LEB size: 126976 bytes
ubi0: good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0
ubi0: user volume: 5, internal volumes: 1, max. volumes count: 128
ubi0: max/mean erase counter: 5/2, WL threshold: 4096, image sequence number: 205873152
...
qpic_nand_read_page_scope_multi_page: ecc failure while reading from d001000
qpic_nand_read_page_scope_multi_page: ecc failure while reading from d8c1000
qpic_nand_read_page_scope_multi_page: ecc failure while reading from d8c1000
[    0.000000] Linux version 5.4.213 (<build-user>@<build-host>) (gcc version 7.5.0 (OpenWrt GCC 7.5.0 unknown)) #0 SMP PREEMPT Tue Nov 26 08:20:58 2024
...
[    7.184889] VFS: Mounted root (squashfs filesystem) readonly on device 31:26.
...
[   10.309566] ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:92160, read only 512 bytes, retry
[   10.330963] ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:92160, read only 512 bytes, retry
[   10.332418] ubi0 error: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:92160, read 512 bytes
[   10.535271] SQUASHFS error: squashfs_read_data failed to read block 0x90bb32
[   10.546336] SQUASHFS error: Unable to read fragment cache entry [90bb32]
[   10.553275] ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:93184, read only 512 bytes, retry
[   10.559963] SQUASHFS error: Unable to read page, block 90bb32, size b5d8
[   10.621939] ubi0 error: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:93184, read 512 bytes
[   10.844217] ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:94208, read only 512 bytes, retry
[   10.881294] ubi0 error: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:94208, read 512 bytes
[   11.084398] ubi0 warning: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:95232, read only 512 bytes, retry
[   11.118782] ubi0 error: ubi_io_read: error -74 (ECC error) while reading 512 bytes from PEB 154:95232, read 512 bytes
[   11.353739] SQUASHFS error: Unable to read fragment cache entry [90bb32]
```

## What this evidence establishes

- The stock image data itself was correct (`mtd -q write` rc=0, post-write readback SHA-256 matched).
- The stock boot path could not read the written UBI data cleanly: ECC errors at PEB 154 (within the stock slot's UBI) and SQUASHFS fragment failure at block `90bb32`.
- The fix was to rewrite the same verified image through the **stock U-Boot** `nand erase`/`nand write` path, not to change the image or the image source. See [Evidence 02](02-uboot-chunk-write-verify.md).
