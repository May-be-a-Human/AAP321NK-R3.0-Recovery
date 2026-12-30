# Evidence 02 — Stock U-Boot chunked write and CRC32 readback

Sanitized excerpts from the successful recovery on 2026-12-30. The full raw capture also contains a `printenv` dump and per-boot bootloader text; those are intentionally not reproduced here. No MAC, serial, env value, or local path is included.

## A. Lifeline injection sequence (host timestamps)

Source: `recovery/logs/lifeline-stdout-rewrite-20261230-024945.log` (local working log). The final line containing local Windows paths was removed. `SENT` lines are printed by `uboot_lifeline.py` when writing to `work/uboot_cmd.txt`.

```text
[02:50:16] BANNER cue #1
[02:50:18] BANNER cue #2
[02:50:18] SAVING-ENV cue (hold short)
[02:50:21] BANNER cue #3
[02:50:40] BANNER cue #4
[02:50:50] BANNER cue #5
[02:50:52] BANNER cue #6
[02:50:55] SAVING-ENV cue (hold short)
[02:51:10] BANNER cue #7
[02:51:12] SAVING-ENV cue (hold short)
[02:51:31] BANNER cue #8
[02:51:33] SAVING-ENV cue (hold short)
[02:51:35] SAVING-ENV cue (hold short)
[02:51:35] SUCCESS: IPQ5018# seen
[02:51:35] SENT 'printenv': b'printenv\r'
[02:52:10] SENT 'setenv ethact eth0': b'setenv ethact eth0\r'
[02:52:11] SENT 'setenv ipaddr 169.254.155.20': b'setenv ipaddr 169.254.155.20\r'
[02:52:11] SENT 'setenv serverip 169.254.155.203': b'setenv serverip 169.254.155.203\r'
[02:52:11] SENT 'setenv netmask 255.255.0.0': b'setenv netmask 255.255.0.0\r'
[02:52:20] SENT 'tftpboot 0x44000000 mtd19_p1.bin': b'tftpboot 0x44000000 mtd19_p1.bin\r'
[03:02:46] SENT 'tftpboot 0x44000000 mtd19_p1.bin': b'tftpboot 0x44000000 mtd19_p1.bin\r'
[03:07:27] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:07:46] SENT 'nand erase 0x0b9c0000 0x06400000': b'nand erase 0x0b9c0000 0x06400000\r'
[03:10:12] SENT 'nand write 0x44000000 0x0b9c0000 0x1900000': b'nand write 0x44000000 0x0b9c0000 0x1900000\r'
[03:12:34] SENT 'tftpboot 0x44000000 mtd19_p2.bin': b'tftpboot 0x44000000 mtd19_p2.bin\r'
[03:12:45] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:12:46] SENT 'nand write 0x44000000 0x0d2c0000 0x1900000': b'nand write 0x44000000 0x0d2c0000 0x1900000\r'
[03:12:54] SENT 'tftpboot 0x44000000 mtd19_p3.bin': b'tftpboot 0x44000000 mtd19_p3.bin\r'
[03:12:58] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:12:59] SENT 'nand write 0x44000000 0x0ebc0000 0x1900000': b'nand write 0x44000000 0x0ebc0000 0x1900000\r'
[03:13:06] SENT 'tftpboot 0x44000000 mtd19_p4.bin': b'tftpboot 0x44000000 mtd19_p4.bin\r'
[03:13:10] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:13:11] SENT 'nand write 0x44000000 0x104c0000 0x1900000': b'nand write 0x44000000 0x104c0000 0x1900000\r'
[03:13:26] SENT 'nand read 0x44000000 0x0b9c0000 0x1900000': b'nand read 0x44000000 0x0b9c0000 0x1900000\r'
[03:13:27] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:13:28] SENT 'nand read 0x44000000 0x0d2c0000 0x1900000': b'nand read 0x44000000 0x0d2c0000 0x1900000\r'
[03:13:29] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:13:30] SENT 'nand read 0x44000000 0x0ebc0000 0x1900000': b'nand read 0x44000000 0x0ebc0000 0x1900000\r'
[03:13:31] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:13:32] SENT 'nand read 0x44000000 0x104c0000 0x1900000': b'nand read 0x44000000 0x104c0000 0x1900000\r'
[03:13:33] SENT 'crc32 0x44000000 0x1900000': b'crc32 0x44000000 0x1900000\r'
[03:13:43] SENT 'reset': b'reset\r'
[03:19:47] lifeline exit
```

Notes:

- The prompt was caught at the **8th** banner cue after repeated glitch attempts; both banner and saving-env cues appeared several times during the session.
- `tftpboot ... mtd19_p1.bin` was sent twice. The first attempt (02:52:20) returned immediately with `eth0 Down Speed :10 Half duplex` and no transfer; the command was re-issued at 03:02:46 and succeeded. The successful transfer is the one shown in section B.
- The command-file steps were one at a time; gaps between lines are waiting time for TFTP, erase, write, and readback to complete. The lifeline's keepalive (`setenv bootdelay 1`) is RAM-only and is not listed line-by-line.

## B. U-Boot console output (sanitized command/result pairs)

Source: `recovery/uboot-capture.log` (local raw capture). The prompt is `IPQ5018#`. Erase progress lines (0%..100%), keepalive echoes, network negotiation lines, and `printenv` output are omitted. The first chunk-1 attempt failed before any transfer (see the note above); the excerpt below starts with the successful retry.

```text
IPQ5018# tftpboot 0x44000000 mtd19_p1.bin
eth0 up Speed :1000 Full duplex
Using eth0 device
TFTP from server 169.254.155.203; our IP address is 169.254.155.20
Filename 'mtd19_p1.bin'.
Load address: 0x44000000
Loading: ... (TFTP progress)
Bytes transferred = 26214400 (1900000 hex)
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> e676bccc
IPQ5018# nand erase 0x0b9c0000 0x06400000
NAND erase: device 0 offset 0xb9c0000, size 0x6400000
Erasing at 0xb9c0000 --   0% complete.
...
Erasing at 0x11da0000 -- 100% complete.
IPQ5018# nand write 0x44000000 0x0b9c0000 0x1900000
NAND write: device 0 offset 0xb9c0000, size 0x1900000
 26214400 bytes written: OK
IPQ5018# tftpboot 0x44000000 mtd19_p2.bin
...
Bytes transferred = 26214400 (1900000 hex)
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> 1a2a998d
IPQ5018# nand write 0x44000000 0x0d2c0000 0x1900000
NAND write: device 0 offset 0xd2c0000, size 0x1900000
 26214400 bytes written: OK
IPQ5018# tftpboot 0x44000000 mtd19_p3.bin
...
Bytes transferred = 26214400 (1900000 hex)
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> 1a4e3d84
IPQ5018# nand write 0x44000000 0x0ebc0000 0x1900000
NAND write: device 0 offset 0xebc0000, size 0x1900000
 26214400 bytes written: OK
IPQ5018# tftpboot 0x44000000 mtd19_p4.bin
...
Bytes transferred = 26214400 (1900000 hex)
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> fe77069d
IPQ5018# nand write 0x44000000 0x104c0000 0x1900000
NAND write: device 0 offset 0x104c0000, size 0x1900000
 26214400 bytes written: OK

IPQ5018# nand read 0x44000000 0x0b9c0000 0x1900000
NAND read: device 0 offset 0xb9c0000, size 0x1900000
 26214400 bytes read: OK
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> e676bccc
IPQ5018# nand read 0x44000000 0x0d2c0000 0x1900000
NAND read: device 0 offset 0xd2c0000, size 0x1900000
 26214400 bytes read: OK
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> 1a2a998d
IPQ5018# nand read 0x44000000 0x0ebc0000 0x1900000
NAND read: device 0 offset 0xebc0000, size 0x1900000
 26214400 bytes read: OK
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> 1a4e3d84
IPQ5018# nand read 0x44000000 0x104c0000 0x1900000
NAND read: device 0 offset 0x104c0000, size 0x1900000
 26214400 bytes read: OK
IPQ5018# crc32 0x44000000 0x1900000
crc32 for 44000000 ... 458fffff ==> fe77069d
```

The next command sent was `reset`. Results of the boot are in [Evidence 03](03-stock-clean-boot-handoff.md).

## Result summary

| Chunk | NAND offset | TFTP | RAM CRC32 | Write | Readback | Readback CRC32 |
|---:|---|---|---|---|---|---|
| 1 | `0x0b9c0000` | 26,214,400 bytes | `e676bccc` | OK | OK | `e676bccc` |
| 2 | `0x0d2c0000` | 26,214,400 bytes | `1a2a998d` | OK | OK | `1a2a998d` |
| 3 | `0x0ebc0000` | 26,214,400 bytes | `1a4e3d84` | OK | OK | `1a4e3d84` |
| 4 | `0x104c0000` | 26,214,400 bytes | `fe77069d` | OK | OK | `fe77069d` |

Every expected checksum in the plan (`recovery/mtd19-uboot-rewrite-plan.json`) matched.
