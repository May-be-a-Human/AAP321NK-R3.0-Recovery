# 1. Prerequisites and Go/No-Go preflight

**Applies to:** Airtel/Nokia `AAP321NK` (`IPQ5018` + `QCN6122`), specifically the **`AAP321NK_R_3.0` active-slot-B layout**:

| Partition | Stock label (when stock runs) | Mainline label | Contents |
|---|---|---|---|
| `mtd18` | `rootfs_1` | `rootfs` | mainline OpenWrt, slot A — **do not write** |
| `mtd19` | `rootfs` | `rootfs_1` | stock OS, active slot B — **only recovery target** |

If your unit's **stock** `/proc/mtd` shows `mtd18` as `rootfs` and `mtd19` as `rootfs_1`, it is active-slot-A. **Stop** — this runbook is not for that layout. If you cannot determine the active stock slot with confidence, stop.

---

## 1.1 Bench hardware

- [ ] Target AAP321NK_R_3.0 unit and its mains PSU.
- [ ] **3.3 V USB-to-UART adapter** (FTDI/CP2102/CH340-class) with GND, TX and RX leads and jumper wires to the board's UART header. Configure the adapter for **3.3 V logic**; do not use a 5 V TTL adapter. Common ground is required: adapter GND to board GND, adapter TX to board RX, adapter RX to board TX. On this board the UART header is **J15**: **GND** is the pin at the `J15` name, **TX** is the middle pin between `J15` and the white triangle, and **RX** is the pin at the white triangle mark. Leave adapter VCC/5V/3V3 unconnected to the board. Photos: [README § Hardware connections](../README.md#hardware-connections-and-nand-glitch-point) and [UART serial connection](04-UBOOT-LIFELINE.md#41-serial-connection).
- [ ] Laptop with a **wired Ethernet adapter** (USB or built-in NIC). Wi-Fi stays connected and untouched.
- [ ] One Ethernet cable long enough to reach the router. It is connected **directly** between the laptop's wired NIC and the router: first to a router **LAN** port for initial/post-recovery SSH, then moved to the router **WAN** port for U-Boot TFTP, then back to **LAN** after boot. (The recovery link did not work on the LAN port at U-Boot; U-Boot reported `eth0 Down` until the cable was moved to WAN. An earlier `ethact=eth1` attempt also failed with `eth0 Down`/`Link status/Get speed/Get duplex not mapped`; use `ethact=eth0` and WAN.) Full sequence: [Ethernet port switching](12-PORT-SWITCHING.md).
- [ ] Stable mains power; avoid extension leads that can be bumped. Do not connect anything that could back-feed the board while power-cycling.
- [ ] Grounding probe or fine tweezers for the NAND pin-2 glitch, plus the **gold-coated screw hole / ground ring** just above **U2** as the ground point, and a steady hand rest. See the [board photo](../README.md#hardware-connections-and-nand-glitch-point).
- [ ] ESD precautions: ESD strap/mat or touch a grounded metal surface before handling the board; avoid touching NAND pins 1, 3–8 or any power rail.
- [ ] Optional: a phone/paper checklist for the warning cues and port state, so commands are never typed blind.

### NAND glitch safety

The target NAND is a **Winbond W25N04KWZEIR** serial NAND (SPI NAND, 512 MiB). The tested glitch is **U2 pin 2 (DO, data out) to the gold-coated screw hole/ground ring only, briefly, at the U-Boot cues**. On this board **U2** is in the bottom-right corner; **pin 2 is the pin next to the white dot on U2** (marked `pin 2` in the [board photo](../README.md#hardware-connections-and-nand-glitch-point)). The **gold-coated screw hole/ground ring** is just above U2 (marked `GND/ground ring`).

- [ ] **Locate U2 pin 2 using the white dot and the photo** and verify the pinout against the exact chip/board before applying power. Do not guess from the package orientation alone.
- [ ] Use the **gold-coated screw hole/ground ring** above U2 — not a random shield or adjacent pin.
- [ ] **Never short pin 8 (VCC), pin 6 (CLK), or any supply rail to ground.** Never bridge U2 pin 2 to a neighboring pin.
- [ ] Use short, controlled contacts. Do not hold pin 2 grounded continuously and do not leave the probe resting on the chip.
- [ ] Glitch only at **RED** (`U-Boot 2016.01`) or **ORANGE** (`Saving Environment to NAND`), as cued by the lifeline. At **GREEN** (`IPQ5018#`), stop shorting and keep the unit powered.

**No glitch is needed after recovery.** It is only used to reach the U-Boot prompt when the stock boot path cannot be used normally.

---

## 1.2 Host software

- [ ] **Field-verified host:** Windows 10/11 with desktop Python 3.9+ (tested with Python 3.15.2), PowerShell, and the built-in OpenSSH client (`ssh`, `scp`). The helper GUIs use `tkinter` and `winsound`; `tkinter` is included with python.org Windows builds.
- [ ] `pyserial`:
  ```powershell
  python -m pip install pyserial
  ```
- [ ] Optional: Git for cloning and checksum verification. Optional: a browser with access to GitHub if you need to download the OpenWrt factory build artifact; the pinned handoff kit and verified mainline `owrt_Image` are already vendored in `vendor/handoff/` (see [its provenance note](../vendor/handoff/PINNED-UPSTREAM.md)), and none of these are required for the `mtd19` restore itself.
- [ ] On Linux/macOS, Python 3.9+ with `python3-tk`/Tk and `pyserial` also works for the TFTP/split helpers; the lifeline GUI runs but Windows beeps are not available. Use the correct serial device such as `/dev/ttyUSB0` instead of `COMx`. The PowerShell network commands in this kit are the field-verified Windows procedure; if you use Linux/macOS, adapt the IP/DHCP commands for that OS and verify each step before proceeding.
- [ ] A POSIX `sh` (inside the unit's OpenWrt) for the manual `tools/wifi-bdf-fix.sh` fallback on **previous builds** (including the vendored pre-v1.1 `r0-c2c86ed` kernel). Release v1.1+ (`r0-ee41c9d`+) images run their built-in `S09aap321nk-wifi-bdf` automatically, so no manual BDF copy is needed there. Nothing needs to be installed from the internet on the router; the script uses the router's existing `ubiattach`/`mount`/`md5sum` tools.

Check Python, GUI and serial support:

```powershell
python --version
python -c "import serial, tkinter; print('pyserial', serial.__version__, 'tk ok')"
ssh -V
```

---

## 1.3 Network setup on the laptop

Use the **wired Ethernet adapter only** for router recovery traffic. Do not change, bridge, disable or disconnect Wi-Fi.

### Port-switching overview — read before touching the cable

The same wired cable visits two router ports in this order. Full commands and pass/fail checks are in [Ethernet port switching](12-PORT-SWITCHING.md).

| Moment | Router port | Host wired IPv4 | Why / check |
|---|---|---|---|
| Initial preflight (if LAN access is available) | **LAN** | DHCP or LAN static | Read `/proc/mtd`, record `<unit-ip>`; verify slot layout. |
| **Switch 1 — before Step 2/U-Boot/TFTP** | **WAN** | `169.254.155.203/16`, no gateway | Move cable **LAN → WAN**; U-Boot must report `eth0 up` and `Using eth0 device`. |
| U-Boot TFTP, erase, write, readback, `reset`, stock boot/handoff | **WAN** | Static link-local | Leave cable on WAN; do not move it during reset/boot. Serial proves stock/handoff. |
| **Switch 2 — after mainline/stock is up, before SSH checks** | **LAN** | DHCP (or original LAN static) | Move cable **WAN → LAN**; remove `169.254.155.203`; confirm `<laptop-lan-ip>/24`, ping and SSH to `<unit-ip>`. |
| Handoff verification, Wi-Fi BDF fix, Wi-Fi reboot | **LAN** | LAN DHCP/static | Cable stays on LAN; no port move for the Wi-Fi reboot. |

If you start from a serial-only console without LAN access, skip the initial LAN check: connect the cable to **WAN** before U-Boot, and make the single **WAN → LAN** switch after boot. In all cases laptop Wi-Fi is never changed.

### U-Boot phase (before power-on; cable on router **WAN**)

After moving the wired cable from the router **LAN** port to the router **WAN** port, set a static IPv4 address on the wired NIC only, with **no default gateway** and no DNS:

```powershell
# Replace "Ethernet" with your wired adapter's InterfaceAlias if different.
$if = "Ethernet"

# Disable DHCP and clear stale IPv4 addresses on the wired NIC only.
Set-NetIPInterface -InterfaceAlias $if -AddressFamily IPv4 -Dhcp Disabled
Get-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Remove-NetIPAddress -Confirm:$false
New-NetIPAddress -InterfaceAlias $if -IPAddress 169.254.155.203 -PrefixLength 16
```

Verify the adapter, address, default gateway and interface index (needed for TFTP if Tailscale or another VPN has a `169.254.0.0/16` route):

```powershell
Get-NetAdapter -Name $if | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration -InterfaceAlias $if |
    Select-Object InterfaceAlias, IPv4Address, IPv4DefaultGateway
Get-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength
```

Expected: wired adapter `Up`, IPv4 `169.254.155.203/16`, **no default gateway** on that interface. If Windows rejects `New-NetIPAddress` because another address is still present, remove that address on the wired NIC first; never change the Wi-Fi adapter.

Values used in this recovery:

| Side | Address |
|---|---|
| Laptop wired Ethernet | `169.254.155.203/16` |
| U-Boot (RAM only) | `169.254.155.20/16`, MAC/PHY on `eth0` |
| U-Boot TFTP server IP | `169.254.155.203` |

If Tailscale's `169.254.0.0/16` route intercepts replies, pass `--local-ip 169.254.155.203 --ifindex <Ethernet InterfaceIndex>` to `tools/tftp_serve.py` (Windows). The `--ifindex` option uses `IP_UNICAST_IF` on the per-transfer UDP socket.

Windows Firewall: allow Python (or inbound **UDP 69**, Private profile) when prompted, or add a rule for the Private profile:

```powershell
New-NetFirewallRule -DisplayName "AAP321NK TFTP UDP 69" -Direction Inbound `
    -Protocol UDP -LocalPort 69 -Action Allow -Profile Private
```

Do not disable the firewall globally. Remove the rule when finished if you no longer need it.

### After the router boots (cable on router **LAN**)

Wait until serial shows stock has finished booting and, if armed, handed off to mainline (2–3 minutes). Only then move the Ethernet cable from router **WAN** to a router **LAN** port. For SSH/LuCI, either use DHCP on the wired NIC or restore a static address on the router's LAN subnet. The verified unit's mainline OpenWrt came up at `192.168.1.1`; the laptop's wired adapter obtained a DHCP lease on that subnet (placeholder `<laptop-lan-ip>/24`). Use the actual mainline address configured in your image/overlay. If the handoff is disarmed, use the stock OS LAN address instead.

Verified wired-adapter restore to DHCP after moving the cable to LAN:

```powershell
$if = "Ethernet"
Remove-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 `
    -IPAddress 169.254.155.203 -Confirm:$false -ErrorAction SilentlyContinue
Set-NetIPInterface -InterfaceAlias $if -AddressFamily IPv4 -Dhcp Enabled
ipconfig /renew $if
Get-NetIPConfiguration -InterfaceAlias $if

# Verify reachability before SSH; mainline was 192.168.1.1 on the verified unit.
ping <unit-ip>
Test-NetConnection <unit-ip> -Port 22
```

If your wired NIC originally had a static LAN address, restore that exact address/prefix/gateway/DNS instead of DHCP. If SSH still fails, check that the cable is on LAN (not WAN) and that the wired NIC has a LAN address; do not modify or disconnect Wi-Fi to fix it.

---

## 1.4 Files and private material

| Item | Needed for | Public? |
|---|---|---|
| This repository (`aap321nk-recovery`): `README.md`, `docs/01`–`12`, `tools/*`, `SHA256SUMS`, `LICENSE` | scripts, runbook, port-switch and dead-end guidance, checksums | Yes |
| `vendor/handoff/` | offline pinned handoff snapshot (`owrt_Image`, slot-A/slot-B DTBs, install/verify scripts and device helpers) | Yes — public upstream files, no per-unit identity or credentials |
| Complete raw **`mtd19`** stock backup from the unit (`104,857,600` bytes) | source image for U-Boot rewrite | **No — per-unit vendor firmware; contains embedded keys/certificates and password hashes** |
| `dist/mtd19-chunks/mtd19_p1..p4.bin`, `rewrite-plan.json`, `uboot-commands.md` (generated locally) | TFTP chunks and command checklist | No — generated from private backup; gitignored |
| Host Python 3.9+ with `pyserial`/`tkinter`; OpenSSH `ssh`/`scp`; optional Git | tools, GUI lifeline, SSH/scp checks | Public software |
| `tools/split_mtd19.py` | verify/split backup and regenerate plan | Yes (in this repo) |
| `tools/check_hashes.py` | verify repository files | Yes (in this repo) |
| `tools/tftp_serve.py` | read-only TFTP server on wired WAN link | Yes (in this repo) |
| `tools/uboot_lifeline.py`, `tools/watch_boot.py` | serial cue/command lifeline and read-only cue watcher | Yes (in this repo) |
| `tools/wifi-bdf-fix.sh` | manual vendor BDF recovery on mainline side for previous builds / fallback (Release v1.1+ installs BDFs automatically at first boot) | Yes (in this repo) |
| Mainline OpenWrt root SSH credential / key | post-recovery verification and Wi-Fi fix | **No** |
| Per-unit `ROOTKEEP_PW` (only if handoff reinstall is ever required) | stock root keeper setup | **No** |
| Handoff kit vendored at [`vendor/handoff/`](../vendor/handoff/PINNED-UPSTREAM.md) (pinned commit plus verified `owrt_Image`) | **only** if handoff verification fails and reinstall is needed; not needed for the verified recovery | Public |
| OpenWrt build artifact/repo ([Artifacts and links](09-ARTIFACTS-AND-LINKS.md)) | **only** for rebuilding/reinstalling mainline; not needed for `mtd19` restore | Public (artifact requires GitHub auth) |
| Private raw serial/TFTP/SSH logs | troubleshooting record | **No — keep private and sanitize** |

The verified recovery used a full 100 MiB backup with:

```text
Size:    104,857,600 bytes (0x06400000)
SHA-256: 1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0
CRC32:   1f6c3502
Profile: AAP321NK_R_3.0, SOFTWAREVERSION HJL.L91p01, HOMEOSVERSION 24.04.00
```

A different unit or firmware will have a different raw-image hash (UBI metadata/erase counters and per-unit data differ). That is acceptable **only if** you have your own complete 100 MiB raw `mtd19` backup and you regenerate the plan with `--new-image`. Never flash a stock image from a different unit or firmware build.

Check your image without writing anything:

```powershell
python tools/split_mtd19.py check <private-mtd19-backup.bin>
```

`check` exits `0` when the image matches the field-verified baseline, `2` when the size is right but the SHA-256 differs (`Baseline: NO MATCH`), and `1` on a hard error (missing file, wrong size). A `NO MATCH` is expected for a different unit/firmware; confirm it is really your complete raw 100 MiB `mtd19` dump before using `--new-image`.

Do not store the private backup, generated chunks, raw logs, or per-unit credentials in this repository or any public cloud share. The raw `mtd19` image is deliberately not committed because it contains embedded vendor keys/certificates and password hashes; only the public handoff snapshot and host-side recovery tools are included. Generate chunks into the gitignored `dist/mtd19-chunks/` directory.

---

## 1.5 Go/No-Go checklist

Proceed only if **every** box is checked:

- [ ] Unit is AAP321NK_R_3.0 with **stock on active slot B (`mtd19`)** and OpenWrt in slot A (`mtd18`).
- [ ] I have a complete `104,857,600`-byte raw `mtd19` backup from this unit (or the field-verified backup), and its size/hash are recorded privately.
- [ ] If the image differs from the verified baseline, I understand `mtd19` layout is unchanged but the chunk checksums will differ, and I will generate a new plan with `--new-image`.
- [ ] I will write **only `mtd19`**, from **stock U-Boot**, using the 4 × 25 MiB chunk commands.
- [ ] I will not touch `mtd2`/`mtd3`, `mtd10`, `mtd15`, `mtd18`, `mtd22`, or any signed partition. I understand `mtd10` may already contain persisted changes from an earlier failed `saveenv` experiment and I will **not** try to clean/normalize it.
- [ ] I will not run `saveenv` or `fw_setenv`; network changes stay in RAM. I will not use the abandoned `mtd10` draft (`bootcmd=bootipq`, `boot_fail_count=0`, `sb_flag=114`).
- [ ] Serial port `<PORT>` is not open in any other program.
- [ ] I have read [Port switching](12-PORT-SWITCHING.md) and know the exact two cable moves: **LAN → WAN** before U-Boot/TFTP, **WAN → LAN** only after mainline/stock has booted. At U-Boot the cable is on the router **WAN** port and `ethact=eth0`.
- [ ] Laptop wired Ethernet is `169.254.155.203/16` with no default gateway for U-Boot; Wi-Fi is untouched. I know how to restore wired DHCP/LAN after boot.
- [ ] TFTP server is serving exactly the generated chunk directory and logs show the expected server path.
- [ ] I will stop before erase/write if TFTP reports a down link, wrong byte count, or CRC mismatch, and will not use the LAN port or `ethact=eth1` for U-Boot TFTP.
- [ ] Bench is stable, **U2 pin 2 (next to the white dot)** and the **gold-coated screw hole/ground ring** are located, and I can apply/release the pin-2 ground glitch safely at RED/ORANGE cues.
- [ ] I will stop immediately on any unexpected output instead of trying a different partition or writer.
- [ ] I will keep logs/backups private and sanitize before sharing.

**No-Go if:** you are unsure of the active slot; you do not have a valid 100 MiB raw backup; you cannot identify NAND pin 2 safely; the unit already boots stock and handoff correctly; or you are tempted to "just try" `mtd write`/`ubiformat` from OpenWrt again.

---

## 1.6 Time, risk and rollback expectations

- **Time:** roughly 20–45 minutes once the U-Boot prompt is caught (four TFTP transfers plus erase/write/readback). Reaching the prompt may take several power cycles.
- **Destructive window:** `nand erase 0x0b9c0000 0x06400000` erases the full 100 MiB stock slot. Until all four chunks are written and verified, the unit cannot boot stock. Keep power stable during erase/write.
- **What is never at risk from this runbook:** `mtd18` OpenWrt, signed boot chain, `BOOTCONFIG`, calibration, `cfg`, and `user_data`; none are addressed by the erase/write offsets.
- **Abort path:** stop sending commands, keep the unit powered at the `IPQ5018#` prompt, and re-check the plan/offsets/TFTP before continuing. A cold boot can be used to catch the prompt again.

Next: [Flash map](02-FLASH-MAP.md).
