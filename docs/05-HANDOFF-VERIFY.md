# 5. Handoff verification and slot-A setup

This unit keeps its **active stock OS in slot B (`mtd19`)** and runs **mainline OpenWrt from slot A (`mtd18`)** via the TrustZone monitor-boot handoff. Restoring `mtd19` does not change `mtd18` or the handoff files in `/opt/iduhandoff` (`mtd22`) and `/configs` (`mtd15`). After a clean stock boot, the existing armed handoff should launch mainline automatically.

The handoff project is public: <https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff> (branch `AAP321NK-R3.0`, remote head verified 2026-12-31 as `3cdfc888460d0922eef3082228e5d64283eeb714`). A pinned, credential-free copy is vendored offline in [`vendor/handoff/`](../vendor/handoff/PINNED-UPSTREAM.md), including the verified pre-v1.1 mainline `owrt_Image` (`r0-c2c86ed`) from OpenWrt run `52484191854`. This page records the 2026-12-30 recovery verification and the key slot-A-specific steps. Full install details live in the pinned [INSTALL-slotA.md](https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/INSTALL-slotA.md).

---

## 5.1 What should happen on a cold boot

If handoff is armed (`/configs/handoff.off` does **not** exist):

```text
power on
  -> SBL1 / QSEE / signed U-Boot / stock Linux 5.4.213 (~55-75 s)
  -> stock /configs hook runs from /opt/iduhandoff/handoff.sh
  -> iduhandoff: handing off to mainline in 4s (disarm: touch /configs/handoff.off)
  -> mainline OpenWrt Linux 6.18.52 aarch64 from mtd18
```

Serial excerpt from the verified recovery:

```text
[iduhandoff] rc.local RAN
[iduhandoff] /configs visible -> starting keeper
[iduhandoff] running hook
iduhandoff: handing off to mainline in 4s (disarm: touch /configs/handoff.off)
```

If `/configs/handoff.off` exists, the hook is disarmed and the unit stays in stock. See [Disarm / rollback](08-DISARM-ROLLBACK.md).

If the stock boot reports errors and never reaches the handoff lines, return to [Troubleshooting](07-TROUBLESHOOTING.md); the `mtd19` restore is not complete.

---

## 5.2 Verify the running handoff from mainline OpenWrt

### Switch 2 first: cable on router LAN, wired NIC on LAN addressing

If you are arriving from the stock recovery runbook, the Ethernet cable is still on the router **WAN** port and the laptop wired NIC is still static `169.254.155.203/16`. Do not proceed to SSH until you move both:

1. Leave laptop **Wi-Fi** connected and unchanged.
2. Move the wired cable from router **WAN** to any router **LAN** port.
3. On Windows, remove the temporary static address from the wired NIC only, restore DHCP (or your original LAN static address), and verify link + address + reachability:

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

   Expected on the verified unit: wired NIC `Up`, IPv4 `<laptop-lan-ip>/24` (not `169.254.x.x`), `ping 192.168.1.1` succeeds, and TCP 22 is open. If `Test-NetConnection` fails, re-check that the cable is on **LAN** and the NIC has a LAN-subnet address; see [Ethernet port switching §12.4](12-PORT-SWITCHING.md#124-switch-2--wan--lan-before-sshhandoff-wi-fi-checks). Never disconnect/change Wi-Fi as a workaround. If your Wi-Fi is also on `192.168.1.0/24`, check which interface wins with `Find-NetRoute -RemoteIPAddress <unit-ip>` and adjust only the wired NIC's metric.

If the cable was already on LAN with a working LAN address, just confirm the link/NIC state and proceed. No further port move is needed until after this page (the Wi-Fi fix reboot keeps the cable on LAN).

### SSH checks (run on mainline; router is `root@<unit-ip>`)

In the verified setup mainline was at `192.168.1.1` with the laptop on the same LAN subnet at `<laptop-lan-ip>/24`. Run:

```sh
uname -srm
cat /sys/devices/system/cpu/online
cat /opt/iduhandoff/slot
sha256sum /opt/iduhandoff/owrt_mem.dtb /opt/iduhandoff/handoff.sh /opt/iduhandoff/owrt_Image
md5sum /opt/iduhandoff/owrt_mem.dtb
grep -E 'mtd(15|18|19|22):' /proc/mtd
mount | grep -E 'overlay|/opt '
ls /etc/init.d/handoff-ack
iwinfo phy0-ap0 info 2>/dev/null | grep -E 'Channel|Tx-Power'
iwinfo phy1-ap0 info 2>/dev/null | grep -E 'Channel|Tx-Power'
```

Expected on the verified unit (2026-12-30):

| Check | Expected |
|---|---|
| `uname -srm` | `Linux 6.18.52 aarch64` |
| Online CPUs | `0-1` |
| `/opt/iduhandoff/slot` | `A` |
| `owrt_mem.dtb` SHA-256 | `4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4` |
| `owrt_mem.dtb` MD5 | `2a24e6293995ad92ec5e603e4a326ea6` |
| `handoff.sh` SHA-256 | `22ed763b3764ca0bbd2ab8cf7b8a31e801b2832935ebcdf34dcebb5013048b58` |
| `owrt_Image` SHA-256 | `ebff2a41b1b2b427cff69698f7a0949eba122cf18beedabdf76cc63753d902bc` (matches OpenWrt run `52484191854`) |
| `/proc/mtd` labels (mainline) | `mtd18 "rootfs"`, `mtd19 "rootfs_1"`, `mtd15 "cfg"`, `mtd22 "user_data"` |
| Overlay | `/dev/ubi0_2 on /overlay type ubifs` and `overlayfs:/overlay on /` |
| `/opt` | `/dev/ubi1_0 on /opt type ubifs (rw,...)` |
| Ack service | `/etc/init.d/handoff-ack` exists |
| Wi-Fi TX power | `phy0-ap0` 30 dBm (2.4 GHz) and `phy1-ap0` 30 dBm (5 GHz) after the BDF fix (automatic on Release v1.1+; manual on the recovered pre-v1.1 `r0-c2c86ed` build) |

The DTB hash is the critical safety check: it pins the **slot-A** DTB whose `/chosen/bootargs` uses `ubi.mtd=rootfs`, pointing mainline at `mtd18`. The slot-B DTB (`kit/owrt_mem.dtb`, MD5 `5beeb22c4fa76433116f94cbf91af5cf`, SHA-256 `f417621148997dccac363d84d91c1e140485da4b3a4fa9d34b69765957a682cc`) uses `ubi.mtd=rootfs_1` and is **wrong for this unit**.

You can also check the handoff ack loop from mainline if you have `cfg` mounted, or from the next stock boot:

```sh
# From stock (or with cfg mounted read-only on mainline):
tail -30 /configs/handoff.log
```

A healthy armed loop shows an ack count increasing each mainline boot (for example `handoff-ack: bumped to 32` in the verified session) and the stock hook re-arming because `ack > seen`.

**Image version note:** the recovered unit ran the pre-v1.1 build `r0-c2c86ed` (historical workflow artifact named `AAP321NK-OpenWRT-v1.1`; not the GitHub Release `v1.1`). **Release v1.1 and later (`r0-ee41c9d`+)** bake in `S00handoff-ack` and install both vendor BDFs automatically at first boot via `S09aap321nk-wifi-bdf` before `ath11k` loads. On Release v1.1+, verify with `dmesg | grep -E 'handoff-ack|aap321nk-wifi-bdf|aap321nk-wifi-init'`, both `/etc/aap321nk-wifi-bdf.done` and `/etc/aap321nk-wifi-defaults-done`, both `board.bin` present and both `board-2.bin` absent; no manual `mainline/install.sh` (for ack), `wifi-bdf-fix.sh`, or extra reboot is required. Previous builds use the manual method below and in [Wi-Fi BDF fix](06-WIFI-BDF-FIX.md).

---

## 5.3 What if the handoff is missing or broken?

**Only do this if verification above fails.** On a unit whose `mtd18` OpenWrt is already working but `/opt/iduhandoff` is absent or mismatched, reinstall the handoff with **slot argument `A`**.

**Port/DHCP state for this section:** cable stays on a router **LAN** port and the wired NIC stays on the router LAN (DHCP or LAN static) throughout. Do **not** switch to WAN. Stock and mainline both serve their own LAN address; the verified unit's mainline was `192.168.1.1` while stock's LAN address/credentials may differ. Keep laptop Wi-Fi untouched. A `fire-once` reboot takes about 2–3 minutes (stock → handoff → mainline); if SSH cannot be reached afterward, run `ipconfig /renew "<Ethernet>"` on the wired NIC and re-check the LAN address. Only do a **WAN** switch if you are re-running the stock `mtd19` recovery runbook, which is a separate procedure.

Steps:

1. Use the offline snapshot already in this repository (recommended) or fetch the upstream handoff repository at the same pinned commit, then verify the key files before installing:

   ```sh
   # Offline snapshot (already in this repo), from the repository root:
   cd vendor/handoff

   # Alternative: upstream clone at the same commit
   # git clone --branch AAP321NK-R3.0 https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff.git
   # cd AAP321NK-R3.0-Handoff
   # git checkout 3cdfc888460d0922eef3082228e5d64283eeb714
   ```

   ```sh
   md5sum -c MANIFEST.md5
   md5sum kit/owrt_mem.slotA.dtb
   # 2a24e6293995ad92ec5e603e4a326ea6
   sha256sum kit/owrt_mem.slotA.dtb kit/owrt_Image tools/wifi-bdf-fix.sh
   # 4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4  kit/owrt_mem.slotA.dtb
   # ebff2a41b1b2b427cff69698f7a0949eba122cf18beedabdf76cc63753d902bc  kit/owrt_Image
   # f519674920803d97bacf14258bde77804d30915eadab1034675853607c605b2f  tools/wifi-bdf-fix.sh
   cd ../..    # back to the repository root for step 2
   ```

2. From the repository root, stage and install on the **stock** side with root SSH (`UNIT=root@<unit-ip>`). If you used a separate upstream clone instead of the vendored snapshot, replace `vendor/handoff/...` in the `scp` command with `kit payload stock mainline` from inside that clone.

   ```sh
   scp -O -r vendor/handoff/kit vendor/handoff/payload vendor/handoff/stock vendor/handoff/mainline "$UNIT":/tmp/
   read -rs ROOTKEEP_PW && export ROOTKEEP_PW
   printf '%s\n' "$ROOTKEEP_PW" | ssh "$UNIT" 'IFS= read -r ROOTKEEP_PW; export ROOTKEEP_PW; sh /tmp/stock/install.sh /tmp A'
   unset ROOTKEEP_PW
   ```

   `ROOTKEEP_PW` is the per-unit stock root password you choose/provision; it is never stored in this repo. `stock/install.sh /tmp A` copies `kit/owrt_mem.slotA.dtb` to `/opt/iduhandoff/owrt_mem.dtb`, writes `A` to `/opt/iduhandoff/slot`, refreshes the root keeper and hook, appends `maxcpus=1` to U-Boot bootargs, and leaves the unit **disarmed** (`/configs/handoff.off` present).

3. Verify the install from stock:

   ```sh
   ssh "$UNIT" 'cat /opt/iduhandoff/slot; md5sum /opt/iduhandoff/owrt_mem.dtb; ls /configs/handoff.off && echo DISARMED_OK'
   # A
   # 2a24e6293995ad92ec5e603e4a326ea6  /opt/iduhandoff/owrt_mem.dtb
   # DISARMED_OK
   ssh "$UNIT" 'sh /tmp/stock/verify.sh'
   ```

4. Test-fire manually and confirm mainline boots before arming:

   ```sh
   ssh "$UNIT" 'sh /tmp/stock/fire-once.sh'
   ```

   On mainline, handle the ack writer and WiFi BDFs according to the flashed image version:

   - **Vendored pre-v1.1 kernel (`r0-c2c86ed`) or any previous build:** install the ack writer once, then run the manual BDF script and reboot (from the repository root; see [Wi-Fi BDF fix](06-WIFI-BDF-FIX.md) for checks/rollback):

     ```sh
     scp -O -r vendor/handoff/mainline "$UNIT":/tmp/
     ssh "$UNIT" 'sh /tmp/mainline/install.sh /tmp'
     scp -O tools/wifi-bdf-fix.sh "$UNIT":/tmp/
     ssh "$UNIT" 'sh /tmp/wifi-bdf-fix.sh'   # reads Stock mtd19 wifi_fw only
     ssh "$UNIT" 'reboot'                    # required: board files load at radio probe
     ```

     The manual script attaches Stock's `wifi_fw` volume read-only and never writes `mtd18` or `mtd19`; its UBI/ubiblock cleanup now removes the correct `/dev/ubiX_Y` node on exit.
   - **Release v1.1+ (`r0-ee41c9d`+):** `S00handoff-ack` and `S09aap321nk-wifi-bdf` are automatic; verify only. `mainline/install.sh` is optional (per-unit identity only) and no extra reboot is needed for BDF.

5. Arm only after mainline works and the ack path is in place (baked in on Release v1.1+, installed by `mainline/install.sh` on previous builds):

   ```sh
   # From stock:
   ssh "$UNIT" 'rm -f /configs/handoff.off; sync'
   ```

   Then do a cold power cycle and confirm stock → handoff → mainline, twice if you want to prove the ack loop is self-sustaining.

The full procedure, including first-time flashing of OpenWrt into slot A (`mtd18`) and per-unit ODCPE identity, is in the pinned [INSTALL-slotA.md](https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/INSTALL-slotA.md). Do **not** flash `mtd18` from this stock-recovery runbook. Never use `kit/owrt_mem.dtb` (slot-B DTB) or argument `B` on this unit.

### Safety notes for reinstall

- Do not rebuild the DTB from `kit/owrt_mem.dts`; use the shipped prebuilt `kit/owrt_mem.slotA.dtb`. A recompiled DTB can lose mainline Ethernet.
- Do not bypass `idu_guard` if it reports a staging or verification failure. Re-copy the kit and retry.
- Do not disable or bypass the handoff ack/disarm flags. If a fire hangs, the stock hook auto-disarms on the next clean boot; read `/configs/handoff.log`.

Next: [Wi-Fi BDF fix](06-WIFI-BDF-FIX.md).
