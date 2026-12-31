# 12. Ethernet port switching — every WAN/LAN move in order

The recovery uses **one wired Ethernet cable** between the laptop and the router, and that cable is on different router ports at different phases. This page lists every port-switching moment, the host network state required at that moment, and the check that proves the phase worked. Keep laptop **Wi-Fi untouched** throughout — do not disconnect, disable, or change it to make any step work.

**Terminology used below**

- `<Ethernet>` = the wired NIC's Windows interface alias (for example `Ethernet` or `Ethernet 2`); replace it with your actual alias.
- `<unit-ip>` = the router's LAN address for the OS you are reaching (mainline on the verified unit: `192.168.1.1`).
- `<laptop-lan-ip>` = the IPv4 address the wired NIC gets on the router LAN (verified unit used DHCP; do not publish your actual address).

If you started from a **serial/console-only** state with the cable already on router **WAN** (no LAN preflight), skip the initial LAN check and the LAN → WAN move: set the laptop's static link-local address as in §12.2 steps 4–5 and continue, with the cable staying on WAN through boot. In that case the only physical port move is the later **WAN → LAN** Switch 2. If you started with LAN access for preflight, you will make exactly **two physical router-port moves**: LAN → WAN before U-Boot, then WAN → LAN after the unit has booted. The Wi-Fi BDF reboot later does **not** need a port move.

---

## 12.1 Port-state map

| Phase | Router Ethernet port | Laptop wired IPv4 | What to verify | Expected result |
|---|---|---|---|---|
| **A. Initial preflight** (mainline or stock reachable over LAN) | **LAN** | DHCP or static on router LAN | `ssh root@<unit-ip> 'uname -rm; grep -E "mtd(15\|18\|19\|22):" /proc/mtd'` | Mainline `6.18.52 aarch64` (or stock `5.4.213 armv7l` if disarmed); expected MTD labels. Record `<unit-ip>`. |
| **B. Switch 1 — LAN → WAN** (before Step 2/3/4, before TFTP) | **WAN** | Static `169.254.155.203/16`, **no gateway** | `Get-NetIPConfiguration -InterfaceAlias "<Ethernet>"`; U-Boot later prints link | Link up on wired NIC; U-Boot phase must use WAN, never LAN. |
| **C. U-Boot prompt + TFTP + NAND write + readback** | **WAN** (do not move) | Static `169.254.155.203/16` | U-Boot `tftpboot` output: `eth0 up Speed :1000 Full duplex`, `Using eth0 device`, `Bytes transferred = 26214400 (1900000 hex)`, matching `crc32` | All four chunks load, write `OK`, and readback CRC32 match. |
| **D. Reset, stock boot, handoff** | **WAN** (leave it there) | Static (unused during boot) | Serial log only: stock Linux boots cleanly, then `iduhandoff` hands off (if armed) | Stock boot clean; mainline reaches login prompt/SSH-ready state, or disarmed unit stays in stock. **Do not switch yet.** |
| **E. Switch 2 — WAN → LAN** (after mainline/stock is up, before SSH verification) | **LAN** | Remove static; restore DHCP (or original LAN settings) | `Get-NetIPConfiguration -InterfaceAlias "<Ethernet>"`; `ping <unit-ip>`; `Test-NetConnection <unit-ip> -Port 22` | Wired NIC has `<laptop-lan-ip>/24` (not `169.254.x.x`); SSH reachable at `<unit-ip>`. |
| **F. Handoff verification + Wi-Fi BDF fix + Wi-Fi reboot** | **LAN** (stays) | DHCP or LAN static | `ssh root@<unit-ip> ...` after boot/handoff returns | Live mainline checks pass; BDF files installed; after reboot both radios at 30 dBm. **No port move for this reboot.** |
| **G. Cleanup** | LAN or normal network | Return wired NIC to its original network/DHCP if desired | `Get-NetAdapter -Name "<Ethernet>"`; normal connectivity | Firewall rule removed if temporary; Wi-Fi never changed. |

**Verified field result:** the wired NIC used `169.254.155.203/16` on WAN for U-Boot and DHCP on LAN for mainline (`192.168.1.1`), with laptop Wi-Fi left untouched. The first p1 TFTP attempt on WAN returned `eth0 Down Speed :10 Half duplex`; a retry later returned `eth0 up Speed :1000 Full duplex` and succeeded. No erase/write was issued while the link was down.

---

## 12.2 Switch 1 — LAN → WAN before U-Boot/TFTP

Do this **after** any LAN-side preflight/backup and **before** starting the TFTP/lifeline phase in [the runbook](03-STOCK-RECOVERY-RUNBOOK.md#step-2--switch-1-lan--wan-wire-the-laptop-for-u-boot-wi-fi-untouched).

1. Close any active SSH session to the router (it will drop anyway once you move the cable).
2. Leave laptop Wi-Fi exactly as it is.
3. Unplug the wired Ethernet cable from the router **LAN** port (if that is where it was) and plug it into the router **WAN** port. The cable must be clicked in at both ends.
4. On Windows, put **only the wired NIC** on static link-local addressing with no default gateway:

   ```powershell
   $if = "<Ethernet>"

   # Disable DHCP on the wired NIC only; do not touch Wi-Fi.
   Set-NetIPInterface -InterfaceAlias $if -AddressFamily IPv4 -Dhcp Disabled

   # Remove any stale IPv4 address on the wired NIC.
   Get-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 -ErrorAction SilentlyContinue |
       Remove-NetIPAddress -Confirm:$false

   # Add the verified recovery-link address (no gateway).
   New-NetIPAddress -InterfaceAlias $if -IPAddress 169.254.155.203 -PrefixLength 16

   # Verify address, link state, and absence of a default gateway.
   Get-NetAdapter -Name $if | Format-Table Name, Status, LinkSpeed
   Get-NetIPConfiguration -InterfaceAlias $if |
       Select-Object InterfaceAlias, IPv4Address, IPv4DefaultGateway
   ```

   Expected: wired adapter `Status` is `Up`; IPv4 address is `169.254.155.203` with prefix `/16`; `IPv4DefaultGateway` is blank. If Windows already has another address on that adapter, remove it before adding the static one; do not change the Wi-Fi adapter.

5. Record the wired adapter's `InterfaceIndex` for the TFTP server if needed:

   ```powershell
   Get-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 |
       Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength
   ```

6. Start the TFTP server and lifeline as described in runbook Steps 3–4. **Do not move the cable again while U-Boot is at the prompt or during TFTP/erase/write/readback.**

**Checks that prove Switch 1 worked**

- U-Boot TFTP prints `eth0 up Speed :1000 Full duplex` (the link can train slower, but it must be **up**; `eth0 Down` is a stop condition) and `Using eth0 device`.
- TFTP server logs an RRQ from `169.254.155.20` for the expected `mtd19_pN.bin`.
- U-Boot reports `Bytes transferred = 26214400 (1900000 hex)` and the RAM `crc32` matches the plan before any erase or write.

If you see `Link status/Get speed/Get duplex not mapped` or `eth0 Down Speed :10 Half duplex`, the cable/interface/port is wrong. Stop before erase; verify the cable is on **WAN**, `ethact=eth0`, static IP is set, then retry only `tftpboot`. See [Failed attempts §11.2](11-FAILED-ATTEMPTS.md#112-u-boot-ethacteth1-and-lan-side-tftp) and [§11.3](11-FAILED-ATTEMPTS.md#113-first-chunk-1-tftp-attempt-in-the-final-rewrite).

---

## 12.3 Reset, stock boot, and handoff — keep the cable on WAN

After the last `nand read` + `crc32` check passes and `reset` is sent:

- Leave the cable on **WAN** and the static address in place.
- Do not switch ports, unplug the cable, or stop the lifeline while stock boots and hands off. This phase does not need Ethernet, and moving the cable now gains nothing.
- Wait for the serial log to show stock Linux up (`5.4.213`) with no ECC/SQUASHFS errors, then either:
  - **Handoff armed:** `iduhandoff: handing off to mainline in 4s` followed by mainline Linux `6.18.52 aarch64`; or
  - **Handoff disarmed:** stock OS stays up and reaches its login/console state.

Only after the target OS is actually running do you move the cable.

---

## 12.4 Switch 2 — WAN → LAN before SSH/handoff Wi-Fi checks

Do this **after** serial confirms mainline (or disarmed stock) has booted, and **before** the SSH checks in [Handoff verification](05-HANDOFF-VERIFY.md#52-verify-the-running-handoff-from-mainline-openwrt).

1. Leave laptop Wi-Fi untouched.
2. Unplug the Ethernet cable from the router **WAN** port and plug it into any router **LAN** port.
3. On Windows, remove the link-local static address and restore the wired NIC to DHCP (the verified setting) — or restore your original static LAN settings if that is how the NIC was configured before recovery:

   ```powershell
   $if = "<Ethernet>"

   Remove-NetIPAddress -InterfaceAlias $if -AddressFamily IPv4 `
       -IPAddress 169.254.155.203 -Confirm:$false -ErrorAction SilentlyContinue
   Set-NetIPInterface -InterfaceAlias $if -AddressFamily IPv4 -Dhcp Enabled
   ipconfig /renew $if
   ```

   If the NIC was originally static on the router LAN subnet, add that address/prefix/gateway/DNS back instead of DHCP.

4. Verify the LAN address is real (not `169.254.x.x`) and SSH is reachable:

   ```powershell
   Get-NetAdapter -Name $if | Format-Table Name, Status, LinkSpeed
   Get-NetIPConfiguration -InterfaceAlias $if
   ```

   Expected: wired adapter is `Up`, it has `<laptop-lan-ip>/24` (or the router LAN subnet), and its gateway/DNS match your LAN (DHCP is fine). On the verified unit mainline was at `192.168.1.1` and the laptop got a DHCP lease on that subnet.

   ```powershell
   ping <unit-ip>
   Test-NetConnection <unit-ip> -Port 22
   ```

   Then confirm the OS and route:

   ```powershell
   ssh -o UserKnownHostsFile="$env:TEMP\aap321nk_known_hosts" root@<unit-ip> 'uname -rm; cat /proc/mtd | grep -E "mtd(15|18|19|22):"'
   ```

   Expected for the verified mainline state: `6.18.52 aarch64` (not stock `5.4.213 armv7l`), with `mtd15 "cfg"`, `mtd18 "rootfs"`, `mtd19 "rootfs_1"`, `mtd22 "user_data"`.

**If SSH fails after Switch 2**

- Confirm the cable is on a **LAN** port, not WAN.
- Confirm the wired NIC has a LAN-subnet address, not `169.254.155.203`.
- If laptop Wi-Fi is also on a `192.168.1.0/24` network, verify which interface reaches `<unit-ip>` with `Find-NetRoute -RemoteIPAddress <unit-ip>`; fix routing by adjusting only the **wired** interface (for example its metric), never by disconnecting or changing Wi-Fi.
- If the handoff is disarmed, use the stock OS LAN address/credentials; the mainline SSH checks in [Handoff verification](05-HANDOFF-VERIFY.md) apply only when the handoff is armed.

---

## 12.5 Wi-Fi BDF fix and post-fix reboot — no port switch

The [Wi-Fi BDF fix](06-WIFI-BDF-FIX.md) for previous builds (including the vendored `r0-c2c86ed` kernel) is performed over the same LAN connection. When you run `reboot` on mainline, the unit again boots stock then hands off to mainline. Keep the cable on **LAN** and leave the laptop wired NIC on DHCP; wait 2–3 minutes and reconnect to `<unit-ip>`. There is **no** WAN/LAN switch and no need to return to WAN. On Release v1.1+ (`r0-ee41c9d`+) the BDF install is automatic at first boot (`S09aap321nk-wifi-bdf`), so no manual BDF reboot step is required — just verify on LAN.

If `board.bin` verification fails after a manual reboot on a previous build, reconnect over LAN and repeat the BDF script; do not change ports or touch `mtd19`. On Release v1.1+, check `dmesg | grep aap321nk-wifi-bdf` and let the automatic retry run on next boot; the unit still boots with generic Wi-Fi limits rather than failing to boot.

---

## 12.6 Final cleanup

- Stop/close `uboot_lifeline.py` and the TFTP server if still running.
- Remove the temporary Windows Firewall rule for UDP 69 if you created one (`Remove-NetFirewallRule -DisplayName "AAP321NK TFTP UDP 69"`).
- Leave laptop Wi-Fi unchanged. If the wired NIC was borrowed from another network, restore its original DHCP/static settings and plug it back into its normal network.
- Keep the private backup, generated chunks, and raw logs private.
