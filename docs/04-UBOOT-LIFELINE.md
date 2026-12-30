# 4. U-Boot lifeline and TFTP details

This page explains the serial/TFTP helpers and why the verified procedure only uses a small, fixed set of U-Boot commands.

---

## 4.1 Serial connection

| Setting | Value |
|---|---|
| UART | unit serial console (`ttyMSM0` on the Linux side) |
| Baud | `115200` |
| Format | `8N1`, no flow control |
| Adapter | 3.3 V USB-UART (FTDI/CP2102/CH340-class); GND + TX + RX, common ground; configure 3.3 V logic |
| Board header | **`J15`** (3-pin): **GND** at the `J15` name (top), **TX** middle between `J15` and the white triangle, **RX** at the white triangle mark (bottom) |
| Wiring | Adapter GND ↔ board GND; adapter TXD ↔ board RX; adapter RXD ↔ board TX (TX/RX crossed). Use only TXD/RXD/GND on the adapter; leave adapter 5V/VCC/3V3 unconnected to the board. |
| Voltage warning | Never connect a 5 V TTL adapter or feed voltage into the UART header. Do not connect adapter VCC/5V/3V3 unless the board's UART header is verified to need it. |

Photos: [board J15 header + adapter pins + glitch ground point](../README.md#hardware-connections-and-nand-glitch-point).

**One owner per port.** A COM/serial port can only be opened by one program at a time. `uboot_lifeline.py` opens the port for the whole session; close any terminal emulator, `watch_boot.py`, or previous lifeline instance first. On Windows, check for a stale Python process if opening fails.

The helper takes the port explicitly so no COM number is hardcoded:

```powershell
python tools/uboot_lifeline.py --port <PORT>
python tools/watch_boot.py --port <PORT>
```

`AAP321NK_PORT` is also honored as a default if `--port` is omitted. `--baud`, `--runtime`, `--log-dir`, and `--cmd-file` are configurable; run with `--help` for defaults for your environment.

Outputs default to:

```text
work/logs/uboot-lifeline.log    all serial output for the session
work/logs/uboot-capture.log     captured output after/around prompt handling
work/uboot_cmd.txt              the next U-Boot command step
```

These files are gitignored. They contain environment dumps and potentially per-unit data; do not publish them raw.

---

## 4.2 Glitch cues and what the helper does

Serial output from the unit is parsed in a rolling tail of recent text.

| Cue | Match text | Meaning | Action |
|---|---|---|---|
| **RED** | `U-Boot 2016.01` | early boot stage; stock U-Boot banner | Brief **U2 pin 2** (DO, next to the white dot) → **gold-coated ground ring** short (~1 s), release. |
| **ORANGE** | `Saving Environment to NAND` | U-Boot is saving its own env during boot | Short **U2 pin 2** → **gold-coated ground ring** through the `Erasing NAND...`/`Writing to NAND...` block (~3–5 s), release after. |
| **GREEN** | `IPQ5018#` | U-Boot command prompt reached | **Stop shorting. Do not power off.** |
| Miss | `NOKIA >` | vendor U-Boot menu/failsafe prompt, not the target `IPQ5018#` prompt | Power-cycle and try again; do not type at `NOKIA >`. |
| Timeout | `Timeout waiting for command` after capture | prompt was lost | Let it reset/power-cycle and catch the next boot. |

Notes:

- **Physical glitch:** briefly short **U2 pin 2 (DO, the pin next to the white dot on U2)** to the **gold-coated screw hole/ground ring** just above U2 with fine tweezers/a probe, only on RED/ORANGE, and release as directed; never hold it continuously and never ground pins 1, 3–8. Keep the mains power connected during the procedure, and avoid touching power rails. Exact board landmarks: [U2 pin 2 and gold ground ring photo](../README.md#hardware-connections-and-nand-glitch-point).
- Both RED and ORANGE may appear on the same boot; it is normal for the serial log to show several boots before success (eight banner cues in the verified session).
- The lifeline never grounds anything electrically; the operator does the physical glitch.
- If the miss produces the vendor `NOKIA >` menu/prompt (`>>>> system will reset if no any command for over 10s <<<<`), **do not type there** — it is not the U-Boot shell. Power-cycle and repeat the glitch; see [Failed attempts §11.4](11-FAILED-ATTEMPTS.md#114-serial-stop-attempt-reached-the-nokia--menu).
- `watch_boot.py` is **read-only** and only displays/beeps the same cues. It is useful for learning timing, but it cannot inject commands and it must be closed before starting `uboot_lifeline.py`.
- The unit's own stock U-Boot prints `Saving Environment to NAND...` during boot (including the `**** BOOT FAIL 4 TIMES****` path after the final reset). That is the stock bootloader's behavior, not a command from this kit. Do not intentionally run `saveenv` yourself.

---

## 4.3 What the lifeline sends automatically

When `IPQ5018#` is first seen, `uboot_lifeline.py`:

1. turns GREEN and marks the prompt captured;
2. sends `printenv` after 0.15 s;
3. when the prompt is idle at the end of the buffer and nothing was sent for 1.2 s, sends `setenv bootdelay 1` as a keepalive.

Why `setenv bootdelay 1` and not Enter? On this Nokia U-Boot, a bare CR at an idle prompt can re-run the previous command. `setenv bootdelay 1` is harmless and RAM-only, so the keepalive does not repeat `nand write` or another dangerous command. Do not change this behavior.

When you edit the command file (`work/uboot_cmd.txt` by default), the lifeline notices the modification time change, waits 0.15 s for the write to finish, reads all non-empty lines, and sends them one after another with 0.3 s between lines. It does not inspect comments. **Every non-empty line is sent as a command**, so:

- put **one command** (or the four safe network `setenv` lines of runbook Step 6) in the file;
- do not add comments or headings to the file;
- wait until the command has finished and `IPQ5018#` is back before writing the next step;
- never copy `uboot-commands.md` into `uboot_cmd.txt`.

This 0.3 s line spacing is safe for the network `setenv` block and known tested single commands, but not for sending a slow `nand erase` and the following `nand write` together. The verified session waited for erase/TFTP/NAND completion between steps (in some cases minutes) and only then wrote the next command.

---

## 4.4 U-Boot command set used by this recovery

Only these commands are used:

```text
printenv
setenv ethact eth0
setenv ipaddr 169.254.155.20
setenv serverip 169.254.155.203
setenv netmask 255.255.0.0
setenv bootdelay 1                       (lifeline keepalive only)
tftpboot 0x44000000 mtd19_pN.bin
crc32 0x44000000 0x1900000
nand erase 0x0b9c0000 0x06400000
nand write 0x44000000 <chunk_offset> 0x1900000
nand read 0x44000000 <chunk_offset> 0x1900000
reset
```

### Why these addresses and lengths

- `0x44000000` is below `fdt_high=0x4A400000` and the U-Boot control FDT at `0x4a9d4004`. A single 100 MiB load would extend past those; keep chunks at `0x1900000` (25 MiB).
- The Ethernet cable must be on the router **WAN** port for TFTP; see [Ethernet port switching](12-PORT-SWITCHING.md).
- A 25 MiB chunk loaded at `0x44000000` spans `0x44000000`–`0x45900000`, leaving plenty of headroom below `0x4A400000`.
- `0x1900000` = `26,214,400` bytes. U-Boot accepts both `0x1900000` and `0x01900000`; this repo uses the exact string from the verified transcript.
- `nand erase 0x0b9c0000 0x06400000` erases exactly the 100 MiB `mtd19` range.
- `nand write` is issued once per 25 MiB chunk at the matching offset, and `nand read` reads each back to the same RAM address for CRC32 comparison.

### Prohibited commands

Never send any of these in this procedure:

```text
saveenv
setenv ethact eth1                    (observed link failure in an earlier session)
nand erase.part <anything other than the exact mtd19 range above>
nand erase / nand write on any other range
mm / mw / nm / cp to arbitrary RAM used by U-Boot (not needed)
setenv bootcmd ... / setenv bootargs ... / setenv mtdparts ... / setenv mtdids ...
setenv boot_fail_count ... / setenv sb_flag ... / any env "cleanup"
fw_setenv ...                         (Linux; forbidden on this layout)
```

All network `setenv` changes are **RAM-only**, and the final recovery issued **no** persistent environment write. That does not mean `mtd10` is factory-pristine: the unit's live environment already carried changes from an earlier experimental `saveenv` (a custom `bootcmd`, duplicated `bootargs`, `boot_fail_count=4`, `sb_flag=114`), and after the final `reset` the vendor boot path saved its own state (`boot_fail_count` became 5). The stock boot still succeeded. Do not try to restore or "normalize" the environment; see [Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end).

---

## 4.5 TFTP server behavior and Windows routing

`tools/tftp_serve.py` is a small read-only RFC 1350 server:

- RRQ only; WRQ receives `ERROR 2 (access violation / read-only)`.
- Serves files by safe basename from the required `<root>` directory.
- Supports `blksize` (up to 1468 bytes, matching U-Boot), `tsize` and `timeout`.
- Logs each request and roughly every 10% of transfer progress.

Run it:

```powershell
python tools/tftp_serve.py dist/mtd19-chunks --bind 0.0.0.0 --port 69 `
    --local-ip 169.254.155.203 --ifindex <N>
```

**Preconditions for any TFTP attempt:** wired cable on the router **WAN** port; the wired NIC `Up` with static `169.254.155.203/16` and no gateway; U-Boot at `IPQ5018#` with RAM-only `ethact=eth0`, `ipaddr=169.254.155.20`, `serverip=169.254.155.203`, `netmask=255.255.0.0`; laptop Wi-Fi untouched. The observed failure from `ethact=eth1` / LAN-side TFTP was `Link status/Get speed/Get duplex not mapped` followed by `eth0  Down Speed :10 Half duplex` (see [Failed attempts §11.2](11-FAILED-ATTEMPTS.md#112-u-boot-ethacteth1-and-lan-side-tftp)). In the final rewrite the very first chunk-1 `tftpboot` also returned `eth0 Down`; after checking the link, a retry returned `eth0 up Speed :1000 Full duplex` and succeeded. **Never issue `nand erase` or `nand write` until a TFTP attempt shows the expected byte count and matching CRC32.**

Why `--local-ip` and `--ifindex`? Windows can have a Tailscale or VPN route covering `169.254.0.0/16`. The initial RRQ reaches the server, but the server's UDP reply (from an ephemeral port) can be routed out the VPN adapter and never reach U-Boot. `--ifindex` sets `IP_UNICAST_IF` on the per-transfer socket so replies leave the wired Ethernet adapter; `--local-ip` binds the reply socket to the laptop's link-local static address. Both are optional off Windows or when no conflicting route exists; they are a preventive safeguard, not a proven field failure in the final recovery.

Find the Windows interface index (run only while the wired NIC has `169.254.155.203`):

```powershell
Get-NetIPAddress -AddressFamily IPv4 -IPAddress 169.254.155.203 |
    Select-Object InterfaceAlias, InterfaceIndex
```

The server terminal shows lines like:

```text
RRQ from 169.254.155.20:xxxx for 'mtd19_p1.bin' mode=octet opts={'timeout': '5', 'blksize': '1468'}
... 26214400/26214400 bytes (100%), block 17858
... done sending mtd19_p1.bin (26214400 bytes, 17858 blocks)
```

If you see the RRQ repeated with no progress, routing/firewall or the wrong NIC is the likely issue. Stop and fix before erasing anything.

---

## 4.6 Log files and privacy

- `work/logs/uboot-lifeline.log` contains all serial text for the whole session. `work/logs/uboot-capture.log` contains the capture from the prompt onward (including `printenv` and commands/responses).
- TFTP server output is printed to its terminal; redirect it to a private `work/logs/tftp.log` if you need a record.
- Raw logs can include unit MACs, serials, board identifiers, and Windows paths. Keep them private. [Verification evidence](10-EVIDENCE.md) contains only manually curated, sanitized excerpts.
- If sharing a failure, replace private values with placeholders such as `<unit-mac>`, `<serial>`, `<host-path>`, and `<unit-ip>`.

Next: [Handoff verification](05-HANDOFF-VERIFY.md).
