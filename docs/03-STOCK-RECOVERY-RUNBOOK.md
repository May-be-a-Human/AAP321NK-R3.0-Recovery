# 3. Stock recovery runbook — restore active slot B (`mtd19`) through stock U-Boot

This is the exact recovery path that worked on `AAP321NK_R_3.0`. It writes **only `mtd19`** and leaves `mtd18` (OpenWrt), `mtd15` (`cfg`), `mtd22` (`user_data`) and every signed partition untouched.

**Do not start unless the [Go/No-Go checklist](01-PREREQUISITES.md#15-gono-go-checklist) is complete.** Read the whole runbook once before touching the hardware.

> **Key rule:** one U-Boot command step at a time. `uboot_lifeline.py` sends *every non-empty line* in `work/uboot_cmd.txt`. Never put more than one step in that file, and never paste `uboot-commands.md` into it.
>
> **Cable/port state:** the single wired Ethernet cable starts on a router **LAN** port for the Step 0 preflight, moves to the router **WAN** port in Step 2 for all U-Boot/TFTP work, stays on **WAN** through the `reset` in Step 10, and moves back to a router **LAN** port in Step 11.0 (Switch 2) before SSH checks. Leave laptop Wi-Fi untouched throughout. Every move, host-IP change and expected check is spelled out in [Ethernet port switching](12-PORT-SWITCHING.md). Before improvising, read [Failed attempts and dead ends](11-FAILED-ATTEMPTS.md).

---

## Step 0 — Identify the target and protect the OpenWrt side

**Cable state for this step:** wired cable on a router **LAN** port; laptop wired NIC on the router LAN (DHCP or static). Do not change or disconnect laptop Wi-Fi. If the unit is reachable only over serial and has no working LAN access, skip the SSH check here and start at Step 2 with the cable on **WAN**; in that case the only physical port move in the whole procedure is the later **WAN → LAN** switch in Step 11.0.

On this unit layout:

- `mtd18` = mainline OpenWrt, slot A — **do not write**.
- `mtd19` = stock OS, active slot B — **the only partition this runbook erases/writes**.
- The NAND write targets only byte range `0x0B9C0000`–`0x11DC0000`. `mtd18` ends at `0x0B9C0000`; `mtd19` ends where `mtd20` begins (not written).

If you are currently in mainline OpenWrt, you can confirm the mainline view over router-LAN SSH without writing anything (`<unit-ip>` is the mainline LAN address, `192.168.1.1` on the verified unit):

```powershell
ssh -o UserKnownHostsFile="$env:TEMP\aap321nk_known_hosts" root@<unit-ip> 'uname -srm; grep -E "mtd(15|18|19|22):" /proc/mtd'
```

Expected mainline labels on this unit:

```text
Linux 6.18.52 aarch64
mtd15: ... "cfg"
mtd18: ... "rootfs"       (OpenWrt slot A)
mtd19: ... "rootfs_1"     (stock slot B)
mtd22: ... "user_data"
```

Do not attempt the restore with `mtd write`, `ubiformat`, `flash_erase`, or any other writer from Linux. The OpenWrt-side `mtd -q write` failure is documented in [Failed attempts §11.1](11-FAILED-ATTEMPTS.md#111-openwrt-side-mtd-write-to-mtd19).

Close the SSH session before moving the cable. Next is **Switch 1 (LAN → WAN)** in Step 2. If you inspect the U-Boot environment later and see non-default values (for example a custom `bootcmd`, `boot_fail_count`, `sb_flag`, or duplicated `bootargs`), **do not try to clean them up**; see [Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end).

---

## Step 1 — Verify and split the private stock backup

Keep the private backup and generated chunks **outside Git** (under a private directory; this repo's `dist/` and `work/` directories are gitignored).

```powershell
New-Item -ItemType Directory -Force -Path work, dist | Out-Null

# Read-only hash check against the field-verified baseline
python tools/split_mtd19.py check <private-mtd19-backup.bin>
```

For the field-verified stock backup, expect:

```text
Size:    104857600 bytes (expected)
SHA-256: 1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0
CRC32:   1f6c3502
Baseline: MATCH
```

If your backup is the **unit's own complete 100 MiB raw `mtd19` dump** and has a different hash (`check` then prints `Baseline: NO MATCH` and exits `2`), that is expected for another unit/firmware. Do **not** use `--new-image` on a truncated, resized, merged, compressed, or foreign image. If you are certain it is your own raw `mtd19` dump, generate a plan from its checksums:

```powershell
# Only for a different, complete 104857600-byte raw dump from this unit:
python tools/split_mtd19.py split <private-mtd19-backup.bin> dist/mtd19-chunks --new-image
```

For the exact verified backup, omit `--new-image`:

```powershell
python tools/split_mtd19.py split <private-mtd19-backup.bin> dist/mtd19-chunks
```

Expected for the field-verified baseline:

```text
Wrote 4 chunks to dist\mtd19-chunks
  mtd19_p1.bin  off=0x0b9c0000  CRC32=e676bccc  SHA-256=4f7a33ea40e4440e3747d814c8f044a705e02be17c1c71c6fc4db2c743806144
  mtd19_p2.bin  off=0x0d2c0000  CRC32=1a2a998d  SHA-256=a80d35299e6be8c9829def618a34e233d8ded77910b9eb83e6d658c28d4bd3c9
  mtd19_p3.bin  off=0x0ebc0000  CRC32=1a4e3d84  SHA-256=131e42d634f68181ef034e10fe43c7a7edb2abbf1ce1c4a5d4768c7644c7b0f4
  mtd19_p4.bin  off=0x104c0000  CRC32=fe77069d  SHA-256=8e40ee3fea62eb9e17be84e23a940ae8a815a606b24c000a789b9361a60a4373
```

Verify the generated chunks and inspect the plan:

```powershell
python tools/split_mtd19.py verify dist/mtd19-chunks/rewrite-plan.json
Get-ChildItem dist/mtd19-chunks
```

The verifier must print `[ok]` for all four chunks and for the merged image. Record the generated `uboot-commands.md` for reference, but **send only one step at a time** in Step 6 onward.

Expected files in `dist/mtd19-chunks`:

```text
mtd19_p1.bin
mtd19_p2.bin
mtd19_p3.bin
mtd19_p4.bin
rewrite-plan.json
uboot-commands.md
```

---

## Step 2 — Switch 1 (LAN → WAN): wire the laptop for U-Boot (Wi-Fi untouched)

Do this **after** any LAN-side preflight/backup and **before** starting the TFTP server or lifeline. Full rationale and the matching post-boot switch are in [Ethernet port switching](12-PORT-SWITCHING.md).

1. Close any active SSH session to the router. Leave laptop **Wi-Fi** connected and unchanged — do not disconnect, disable, bridge, or change its address/DNS.
2. Unplug the wired Ethernet cable from the router **LAN** port and plug it directly into the router **WAN** port. Click it in at both ends. (If you had no LAN preflight, simply connect the cable to the **WAN** port now.)
3. On Windows, put **only the wired NIC** on static `169.254.155.203/16` with **no default gateway** and no DNS. Replace `"<Ethernet>"` with your wired adapter's actual alias (check with `Get-NetAdapter`):

```powershell
$if = "<Ethernet>"

# Wired NIC only — never touch the Wi-Fi adapter.
Set-NetIPInterface -InterfaceAlias $if -AddressFamily IPv4 -Dhcp Disabled
Get-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Remove-NetIPAddress -Confirm:$false
New-NetIPAddress -InterfaceAlias $if -IPAddress 169.254.155.203 -PrefixLength 16

# Verify link is up, address is correct, and the wired NIC has no gateway.
Get-NetAdapter -Name $if | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration -InterfaceAlias $if |
    Select-Object InterfaceAlias, IPv4Address, IPv4DefaultGateway
Get-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength
```

4. Expected: adapter `Status` is `Up`; IPv4 is `169.254.155.203/16`; `IPv4DefaultGateway` is blank. If `New-NetIPAddress` says an address already exists, remove the old address on the **wired** NIC in step 3 (or Windows Settings) and retry; never change Wi-Fi. Note `InterfaceIndex` — if a VPN/Tailscale `169.254.0.0/16` route exists, you will pass it as `<N>` to the TFTP server.
5. Make sure nothing else is bound to UDP 69. When Windows Firewall prompts for Python, allow it on **Private** networks (or pre-create the rule shown in Step 3).

**Stop condition:** if the wired adapter does not show `Up` / `169.254.155.203` with no gateway, fix that before continuing. Do not move the cable again while U-Boot is at the prompt or while any TFTP, erase, write, or readback is in progress.

---

## Step 3 — Start the read-only TFTP server

Open a new terminal at the repository root and run:

```powershell
# Without a conflicting 169.254.0.0/16 route:
python tools/tftp_serve.py dist/mtd19-chunks --bind 0.0.0.0 --port 69

# Recommended on Windows when Tailscale/VPN may steal replies (use your NIC index):
python tools/tftp_serve.py dist/mtd19-chunks --bind 0.0.0.0 --port 69 `
    --local-ip 169.254.155.203 --ifindex <N>
```

If Windows Firewall blocks the server, allow Python on Private networks or create a temporary rule (remove it in Step 11.4):

```powershell
New-NetFirewallRule -DisplayName "AAP321NK TFTP UDP 69" -Direction Inbound `
    -Action Allow -Protocol UDP -LocalPort 69 -Profile Private
```

Expected startup line:

```text
serving <repo>\dist\mtd19-chunks on UDP 0.0.0.0:69 local_ip=169.254.155.203 ifindex=<N>
read-only: serve files by basename only; press Ctrl+C to stop
```

Leave this terminal running. It serves only files in `dist/mtd19-chunks` by basename and refuses uploads.

> The TFTP server is **read-only** and never writes NAND. All NAND writes are typed by the lifeline into stock U-Boot in Step 7 onward.

---

## Step 4 — Start the U-Boot lifeline

In a **second** terminal at the repository root:

```powershell
python tools/uboot_lifeline.py --port <PORT>
```

- `<PORT>` is the serial adapter's port, for example `COM7` or `/dev/ttyUSB0`. Use `--port`; do not edit the script.
- Confirm the title bar shows the correct port and baud `115200`.
- The GUI says **"Waiting for next boot ..."**.
- If it cannot open the port, close any other serial program and fix that before continuing. **Never run `watch_boot.py` and `uboot_lifeline.py` on the same port at the same time.**

`uboot_lifeline.py` opens the port, shows colored cues, and once `IPQ5018#` is seen it types `printenv`, then keeps the prompt alive with the RAM-only command `setenv bootdelay 1`. Seeing repeated `setenv bootdelay 1` lines later is normal.

---

## Step 5 — Cold boot and catch the U-Boot prompt with the NAND cue

Have the NAND ground probe ready and your hand steady. The short is **U2 pin 2 — the pin next to the white dot on U2, bottom-right corner — to the gold-coated screw hole/ground ring just above U2**. See the [board photos and pin map](../README.md#hardware-connections-and-nand-glitch-point).

1. Power the router on (cold boot). The lifeline window is topmost.
2. Watch for the cues and serial log:

| Cue | Trigger text | Operator action |
|---|---|---|
| **RED** | `U-Boot 2016.01` banner | Briefly short **U2 pin 2** (next to the white dot) to the **gold-coated ground ring**, about 1 second, then release. |
| **ORANGE** | `Saving Environment to NAND` | Short **U2 pin 2** to the **gold-coated ground ring** again and hold through the `Erasing NAND...` / `Writing to NAND...` lines (~3–5 s), then release. |
| **GREEN** | `IPQ5018#` prompt | **Stop shorting. Do not power off.** Leave the router powered. |

3. If the glitch misses — for example you see `NOKIA >`, the stock OS starts booting, or the prompt times out — power-cycle and try again. **Do not type at `NOKIA >`**; it is a vendor failsafe prompt, not the U-Boot shell (see [Failed attempts §11.4](11-FAILED-ATTEMPTS.md#114-serial-stop-attempt-reached-the-nokia--menu)). In the field-verified recovery it took **eight banner cues** before `IPQ5018#` was caught, so repeated attempts are normal.
4. On success, the window turns **GREEN**, the script sends `printenv`, and the capture log fills with the U-Boot environment and then repeated `setenv bootdelay 1` keepalives from the prompt.
5. Wait until the `printenv` output has finished and you can see the `IPQ5018#` prompt at the end of the capture. **Do not edit or "fix" `bootcmd`, `bootargs`, `boot_fail_count`, `sb_flag`, `mtdparts`, `mtdids`, or any other environment variable.** They may already contain changes from an earlier experiment; this procedure leaves them alone. The only environment changes it makes are the four RAM-only network variables in Step 6, plus the lifeline's `setenv bootdelay 1` keepalive.

If you need a second opinion on the cues, `python tools/watch_boot.py --port <PORT>` is a read-only cue watcher. It sends nothing to the router, but it owns the serial port while open: **close it before starting `uboot_lifeline.py`**, and do not run both.

At this point you have a live stock `IPQ5018#` prompt. Keep the router powered and do not close the lifeline.

---

## Step 6 — Set RAM-only U-Boot network variables

The lifeline watches `work/uboot_cmd.txt` (not `uboot-commands.md`). Every non-empty line in that file is sent, 0.3 seconds apart. For this step, replace the entire contents of `work/uboot_cmd.txt` with **only** these four lines:

```text
setenv ethact eth0
setenv ipaddr 169.254.155.20
setenv serverip 169.254.155.203
setenv netmask 255.255.0.0
```

The router address is `169.254.155.20`; the laptop/TFTP server is `169.254.155.203`.

Save the file and wait. The lifeline prints `SENT ...` lines for each command. Wait for `IPQ5018#` to return and for the keepalive traffic to resume.

Verify the variables are present (optional, single command in `work/uboot_cmd.txt`):

```text
printenv
```

Expected values among the environment output:

```text
ethact=eth0
ipaddr=169.254.155.20
serverip=169.254.155.203
netmask=255.255.0.0
```

Do **not** run `saveenv`. These settings exist only in RAM; a reset clears them. That is intentional. Do not use `ethact=eth1` or `setenv bootcmd/bootargs/mtdparts/mtdids/boot_fail_count/sb_flag` — see [Failed attempts §11.2](11-FAILED-ATTEMPTS.md#112-u-boot-ethacteth1-and-lan-side-tftp) and [§11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end).

Check the TFTP terminal after the next step; it should show an RRQ from `169.254.155.20` for `mtd19_p1.bin`. The cable must still be on the router **WAN** port and the wired NIC must still be `Up` at `169.254.155.203/16` with no gateway.

---

## Step 7 — Chunk 1: TFTP, CRC check, erase `mtd19`, write

Do each substep separately: replace the whole contents of `work/uboot_cmd.txt` with the one command shown, wait for the prompt to return, then move to the next substep. Keep the cable on router **WAN** for the entire step; do not change the wired NIC settings.

### 7.1 Load chunk 1 into RAM

```text
tftpboot 0x44000000 mtd19_p1.bin
```

Expected U-Boot output (abridged):

```text
eth0 up Speed :1000 Full duplex
Using eth0 device
TFTP from server 169.254.155.203; our IP address is 169.254.155.20
Filename 'mtd19_p1.bin'.
Load address: 0x44000000
Loading: ...
Bytes transferred = 26214400 (1900000 hex)
```

**Observed in the verified session:** the very first `tftpboot` for chunk 1 returned `eth0  Down Speed :10 Half duplex` / `Link status/Get speed/Get duplex not mapped` and transferred nothing; no erase or write was issued. Checking the WAN link and re-issuing only `tftpboot` later gave `eth0 up Speed :1000 Full duplex`, `Using eth0 device`, and the expected byte count. This is why every attempt must pass all checks before `nand erase`.

If it reports `eth0 Down`, `Link status/Get speed/Get duplex not mapped`, times out, prints `File not found`, or transfers a different byte count, **stop before erasing** and fix the link/TFTP server. Confirm the cable is on the router **WAN** port, the wired NIC reports `Up` at `169.254.155.203/16`, and U-Boot has `ethact=eth0`. Retry only `tftpboot`, then `crc32`. See [Troubleshooting](07-TROUBLESHOOTING.md) and [Failed attempts §11.3](11-FAILED-ATTEMPTS.md#113-first-chunk-1-tftp-attempt-in-the-final-rewrite).

### 7.2 Verify chunk 1 CRC32 in RAM

```text
crc32 0x44000000 0x1900000
```

For the field-verified image, expect exactly:

```text
crc32 for 44000000 ... 458fffff ==> e676bccc
```

For your own `--new-image` plan, use the CRC32 from `rewrite-plan.json` / `uboot-commands.md` instead.

**Do not erase if the CRC differs.** Re-run 7.1 (`tftpboot`): a corrupted TFTP transfer is the likely cause. If it still differs, stop.

### 7.3 Erase `mtd19` once

```text
nand erase 0x0b9c0000 0x06400000
```

Expected:

```text
NAND erase: device 0 offset 0xb9c0000, size 0x6400000
Erasing at 0xb9c0000 --   0% complete. ... OK
```

Wait until the full erase completes and `IPQ5018#` returns. Check the printed offset and size match exactly. This is the only erase command in the procedure.

**Do not power off during the erase.**

### 7.4 Write chunk 1 to `mtd19`

```text
nand write 0x44000000 0x0b9c0000 0x1900000
```

Expected:

```text
NAND write: device 0 offset 0xb9c0000, size 0x1900000
 26214400 bytes written: OK
```

Wait for the prompt. If it does not print `OK`, stop and read [Troubleshooting](07-TROUBLESHOOTING.md).

---

## Step 8 — Chunks 2–4: TFTP, CRC check, write (no erase)

For each remaining chunk, send `tftpboot`, wait, send `crc32`, verify the expected value, wait, then send `nand write`, wait for `OK`.

| Chunk | 1. TFTP command | 2. Check command | Expected CRC32 | 3. Write command |
|---:|---|---|---|---|
| 2 | `tftpboot 0x44000000 mtd19_p2.bin` | `crc32 0x44000000 0x1900000` | `1a2a998d` | `nand write 0x44000000 0x0d2c0000 0x1900000` |
| 3 | `tftpboot 0x44000000 mtd19_p3.bin` | `crc32 0x44000000 0x1900000` | `1a4e3d84` | `nand write 0x44000000 0x0ebc0000 0x1900000` |
| 4 | `tftpboot 0x44000000 mtd19_p4.bin` | `crc32 0x44000000 0x1900000` | `fe77069d` | `nand write 0x44000000 0x104c0000 0x1900000` |

For each of chunks 2–4, confirm:

- TFTP prints `Bytes transferred = 26214400 (1900000 hex)`.
- The `crc32` output matches the table exactly.
- `nand write` prints `26214400 bytes written: OK`.

If a TFTP load or CRC check fails, **do not issue `nand write` for that chunk**; repeat its `tftpboot` and CRC check. If you accidentally wrote a chunk whose CRC did not match the plan, do not patch around it: re-erase `mtd19` with the same erase command and restart from chunk 1.

Do not erase again between chunks 2–4. Do not use `nand write` at any other offset.

---

## Step 9 — Read back all four chunks and verify CRC32

After all four writes print `OK`, verify what is actually on NAND. For each chunk, send `nand read` (one step), wait for `bytes read: OK`, then send `crc32` (one step), wait, and compare with the expected CRC32.

| Chunk | Read-back command | Expected read message | Expected CRC32 |
|---:|---|---|---|
| 1 | `nand read 0x44000000 0x0b9c0000 0x1900000` | `26214400 bytes read: OK` | `e676bccc` |
| 2 | `nand read 0x44000000 0x0d2c0000 0x1900000` | `26214400 bytes read: OK` | `1a2a998d` |
| 3 | `nand read 0x44000000 0x0ebc0000 0x1900000` | `26214400 bytes read: OK` | `1a4e3d84` |
| 4 | `nand read 0x44000000 0x104c0000 0x1900000` | `26214400 bytes read: OK` | `fe77069d` |

After each read, send:

```text
crc32 0x44000000 0x1900000
```

For the verified image, the four readback outputs must be exactly:

```text
crc32 for 44000000 ... 458fffff ==> e676bccc
crc32 for 44000000 ... 458fffff ==> 1a2a998d
crc32 for 44000000 ... 458fffff ==> 1a4e3d84
crc32 for 44000000 ... 458fffff ==> fe77069d
```

**Only when all four readback CRCs match** should you proceed. If one fails:

1. Do not reset yet.
2. Re-run the full erase (`nand erase 0x0b9c0000 0x06400000`) and rewrite all four chunks from Step 7/8.
3. Re-run these readback checks.
4. If a readback still fails or U-Boot reports NAND errors, stop and keep the prompt alive; see [Troubleshooting](07-TROUBLESHOOTING.md).

---

## Step 10 — Reset and let the unit boot

Replace the whole contents of `work/uboot_cmd.txt` with:

```text
reset
```

Wait. U-Boot prints `resetting ...` and reboots. The lifeline keeps logging the serial console. Do not power-cycle during the reset; let it boot untouched.

**Leave the Ethernet cable on router WAN and the wired NIC static during this entire step.** Do not unplug or move the cable while the unit resets or boots; this phase needs no Ethernet and moving it only adds a variable. Only switch to LAN after serial shows the target OS is up (Step 11.0, Switch 2).

Expected sequence (this is what happened on the verified unit):

1. U-Boot banner and NAND init.
2. `current active image partition is image1..` (`mtd19` / image1).
   - If your env carries the earlier `boot_fail_count=4`, the vendor boot path will print `**** BOOT FAIL 4 TIMES****` and its own `Saving Environment to NAND...` / `Writing to NAND... OK` lines here. That is the **stock bootloader's own logic**, not a command from this kit; the verified recovery allowed it to proceed and stock booted cleanly. Never type `saveenv` yourself and never interrupt it.
3. U-Boot attaches `mtd=0` (100 MiB UBI, stock's internal view of `mtd19`):
   ```text
   good PEBs: 800, bad PEBs: 0, corrupted PEBs: 0
   image sequence number: 205873152
   ```
4. Stock kernel boots: `Linux version 5.4.213 ...`.
5. Stock UBI attaches to `mtd19` (`ubi0`) with `800 good / 0 bad / 0 corrupt PEBs`; `IMAGEVERSION`/`SOFTWAREVERSION` identify `HJL.L91p01`, `HOMEOSVERSION=24.04.00`.
6. No `ecc failure` / UBI `ECC error`, no `empty MTD device detected`, and no `SQUASHFS error`.

   Expected harmless lines that also appear on the verified clean boot: `Read 0 bytes from volume kernel` / `Read 0 bytes from volume ubi_rootfs` (U-Boot, before UBI attaches), the vendor `get factory_reset_flag but failed ...` countdown, and `mount -t squashfs ... /tmp/backup_rootfs failed`. Do not treat those as recovery failures.

If the handoff is **armed** (no `/configs/handoff.off` on `cfg`), the stock boot then runs the handoff hook:

```text
[iduhandoff] /configs visible -> starting keeper
[iduhandoff] running hook
iduhandoff: handing off to mainline in 4s (disarm: touch /configs/handoff.off)
```

and boots mainline OpenWrt (`Linux 6.18.52 aarch64`) from `mtd18`. Allow 2–3 minutes for stock → handoff → mainline.

If the handoff is **disarmed**, the unit stays in the stock OS. That is safe and expected if `/configs/handoff.off` exists; see [Disarm / rollback](08-DISARM-ROLLBACK.md) to re-arm.

---

## Step 11 — Post-recovery verification

### 11.0 Switch 2 — WAN → LAN (only after the target OS is up)

Serial (Step 10) must show either mainline OpenWrt running (handoff armed) or stock OpenWrt finished booting (handoff disarmed). Do not switch earlier.

1. Leave laptop **Wi-Fi** untouched.
2. Unplug the Ethernet cable from the router **WAN** port and plug it into any router **LAN** port.
3. On Windows, remove the link-local static address from the wired NIC only and restore DHCP (or your original LAN static settings):

   ```powershell
   $if = "<Ethernet>"
   Remove-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 `
       -IPAddress 169.254.155.203 -Confirm:$false -ErrorAction SilentlyContinue
   Set-NetIPInterface -InterfaceAlias $if -AddressFamily IPv4 -Dhcp Enabled
   ipconfig /renew $if

   Get-NetAdapter -Name $if | Format-Table Name, Status, LinkSpeed
   Get-NetIPConfiguration -InterfaceAlias $if
   ping <unit-ip>
   Test-NetConnection <unit-ip> -Port 22
   ```

   Expected on the verified unit: wired NIC `Up`, IPv4 `<laptop-lan-ip>/24` (not `169.254.x.x`), mainline reachable at `192.168.1.1`, TCP 22 open. If the NIC was originally static on the router LAN, restore that address/prefix/gateway/DNS instead of DHCP.

**If ping/SSH fails after Switch 2:** confirm the cable is on a **LAN** port (not WAN), the wired NIC has a LAN-subnet address (not `169.254.155.203`), and the unit really finished booting per serial. If laptop Wi-Fi is also on `192.168.1.0/24`, use `Find-NetRoute -RemoteIPAddress <unit-ip>` to see which interface wins and adjust only the wired NIC's metric — never disconnect/change Wi-Fi. Full commands: [Ethernet port switching §12.4](12-PORT-SWITCHING.md#124-switch-2--wan--lan-before-sshhandoff-wi-fi-checks).

### 11.1 Serial / stock boot

In `work/logs/uboot-capture.log` (or the serial console), confirm:

- [ ] Four writes each printed `26214400 bytes written: OK`.
- [ ] Four readbacks each printed `26214400 bytes read: OK` and the matching CRC32.
- [ ] Stock U-Boot did not report ECC failures or an empty MTD.
- [ ] Stock kernel booted (`Linux version 5.4.213`) and stock userspace came up cleanly without SQUASHFS errors.
- [ ] UBI reports `800 good PEBs, 0 bad PEBs, 0 corrupted PEBs` on `mtd19`.
- [ ] If armed, handoff transitioned to mainline OpenWrt.

### 11.2 Mainline handoff (if armed)

**Only after Switch 2 above** (cable on router LAN, wired NIC on LAN DHCP/static, ping and TCP 22 verified), SSH to mainline. Full commands and expected values are in [Handoff verification](05-HANDOFF-VERIFY.md#52-verify-the-running-handoff-from-mainline-openwrt). Minimum checks:

```powershell
ssh -o UserKnownHostsFile="$env:TEMP\aap321nk_known_hosts" root@<unit-ip> '
  uname -srm
  cat /sys/devices/system/cpu/online
  cat /opt/iduhandoff/slot
  sha256sum /opt/iduhandoff/owrt_mem.dtb
'
# Linux 6.18.52 aarch64
# 0-1
# A
# 4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4  /opt/iduhandoff/owrt_mem.dtb
```

If the handoff is disarmed, use the stock OS LAN address and credentials instead; the unit stays in stock by design ([Disarm / rollback](08-DISARM-ROLLBACK.md)).

### 11.3 Wi-Fi BDF (if not already fixed)

Keep the cable on **LAN**; there is no further port switch. **Release v1.1+ (`r0-ee41c9d`+):** `S09aap321nk-wifi-bdf` installs the vendor BDFs automatically at first boot; verify both `board.bin` files exist, both `board-2.bin` paths are absent, both `/etc/aap321nk-wifi-bdf.done` and `/etc/aap321nk-wifi-defaults-done` exist, and the radios show full TX power — no manual script/reboot needed. **Previous builds (including the vendored `r0-c2c86ed` kernel):** if both radios are present at 30 dBm already, nothing to do; otherwise follow [Wi-Fi BDF fix](06-WIFI-BDF-FIX.md). The `reboot` at the end of that manual fix is performed with the cable still on LAN and the wired NIC on DHCP; no WAN move is needed.

### 11.4 Host cleanup

- [ ] Close/stop `uboot_lifeline.py` (or let it exit) and the TFTP server.
- [ ] Remove the temporary static `169.254.155.203` address/firewall rule if you added one:
  ```powershell
  $if = "<Ethernet>"
  Remove-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 `
      -IPAddress 169.254.155.203 -Confirm:$false -ErrorAction SilentlyContinue
  Set-NetIPInterface -InterfaceAlias $if -AddressFamily IPv4 -Dhcp Enabled
  Remove-NetFirewallRule -DisplayName "AAP321NK TFTP UDP 69" -ErrorAction SilentlyContinue
  ```
- [ ] Verify Wi-Fi is still connected/configured exactly as before (it was never changed).
- [ ] Keep the private stock backup, `dist/` chunks, and raw logs **private**. Sanitize before sharing; only curated evidence belongs in this repo.

---

## What not to do after recovery

- Do **not** run `sysupgrade`, `firstboot`, or `jffs2reset` from mainline OpenWrt on this unit; see the mainline repository's guard notes.
- Do **not** write `mtd19` from OpenWrt again.
- Do **not** run `fw_setenv` or `saveenv`; do not "clean up" `mtd10` or `BOOTCONFIG`. The unit's env is not factory-pristine and recovery does not require it to be ([Failed attempts §11.5](11-FAILED-ATTEMPTS.md#115-experimental-saveenv--custom-bootcmd--the-most-damaging-dead-end)).
- Do **not** use the slot-B DTB or install argument `B` on this active-slot-B unit.
- Do **not** move the cable back to WAN for the Wi-Fi reboot or any post-recovery SSH work.
- Do **not** commit private backups, credentials, or raw logs.

Next: [U-Boot lifeline details](04-UBOOT-LIFELINE.md).
