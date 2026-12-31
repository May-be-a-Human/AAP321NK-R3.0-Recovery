# AAP321NK-R3.0-Handoff — cold-boot mainline OpenWrt on a Nokia/Airtel AAP321NK IDU

![mtd19 = Stock OS (Nokia/Airtel/OpenWrt SNAPSHOT 19.x)](https://img.shields.io/badge/mtd19-%3D%20Stock%20OS%20%28Nokia%2FAirtel%2FOpenWrt%20SNAPSHOT%2019.x%29-orange?style=for-the-badge)
![mtd18 = Custom/mainline OpenWrt SNAPSHOT 2x.x](https://img.shields.io/badge/mtd18-%3D%20Custom%2Fmainline%20OpenWrt%20SNAPSHOT%202x.x-blue?style=for-the-badge)

> [!IMPORTANT]
> **`AAP321NK_R_3.0` partition identity — select by MTD number, never by the `rootfs` / `rootfs_1` label alone.**
>
> - 🟧 **`mtd19` = Stock OS** — **Nokia/Airtel/OpenWrt SNAPSHOT 19.x** vendor firmware (`19.07-SNAPSHOT`, Linux `5.4.213`, `armv7l`), active **slot B**. Stock `/proc/mtd` names it `rootfs`; the mainline DTB names it `rootfs_1`. **On `AAP321NK_R_3.0`, this is always the stock slot — never overwrite it.**
> - 🟦 **`mtd18` = Custom/mainline OpenWrt SNAPSHOT 2x.x** (verified Linux `6.18.52`, `aarch64`), inactive **slot A**. Stock `/proc/mtd` names it `rootfs_1`; the mainline DTB names it `rootfs`. The hand-off boots this slot with `ubi.mtd=rootfs`.
> - ⛔ **Before every update/upgrade:** verify the partition **names, MTD numbers, labels, and sizes/space**; if you cannot confirm them **100%**, **pause/abort** before writing. **STRICTLY DO NOT OVERWRITE `mtd19` (Stock OS: Nokia/Airtel/OpenWrt SNAPSHOT 19.x) while upgrading.** Available mainline OpenWrt builds: [May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK).
> - 🛟 **Already overwritten `mtd19` (Stock OS) or stuck in a bootloop?** Stop all partition writes and follow the dedicated recovery method: **[May-be-a-Human/AAP321NK-R3.0-Recovery](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery)**.
> - 🛠 **Flashing OpenWrt:** flash the matching factory image into **`mtd18` (slot A) only** using the **[`AAP321NK_R_3.0` flash runbook](docs/INSTALL-slotA.md#1--flash-openwrt-into-slot-a-mtd18-only)**. Never flash `/dev/mtd19` (Stock OS), and never flash from mainline `sysupgrade`.
> - 📶 **After first boot into mainline OpenWrt from a [May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK) build:**
>   - **Release v1.1 and later (`r0-ee41c9d`+): automatic.** The image installs the vendor WiFi board files at first boot (`S09aap321nk-wifi-bdf`) and bakes in `S00handoff-ack`; no manual BDF copy/extra reboot and no `mainline/install.sh` are needed for the ack — just verify.
>   - **Previous builds (pre-v1.1, e.g. `r0-106ddcc`): manual.** Run `tools/wifi-bdf-fix.sh` on the mainline side and reboot, and install the ack service with `mainline/install.sh`.
>   See [First-boot WiFi and handoff ack: two methods](#first-boot-wifi-and-handoff-ack-two-methods) and [docs/WIFI-POWER-FIX.md](docs/WIFI-POWER-FIX.md).
>
> **Scope:** this README covers only `AAP321NK_R_3.0`: **`mtd19` is always Stock OS and `mtd18` is the mainline OpenWrt slot.** If `/proc/mtd` does not match the table below, stop and do not write anything. Full table below in [Partition layout and labels](#partition-layout-and-labels); mandatory update/upgrade checks are in [Mandatory preflight before any update or upgrade](#mandatory-preflight-before-any-update-or-upgrade).

The AAP321NK (Nokia, Airtel-branded 5G FWA indoor unit, Qualcomm IPQ5018) has fused secure boot:
SBL1 verifies QSEE/DEVCFG/APPSBL, U-Boot only autoboots the RSA-signed vendor image, and the
`kernel` UBI volume carries a second signature block for the rootfs.  There is no way to make the
signed chain boot a self-built kernel.

This kit sidesteps the chain instead of breaking it.  On a cold power cycle the **vendor's own
32-bit kernel** stages our arm64 kernel + DTB into RAM and calls the TrustZone *monitor boot*
service — the same service U-Boot uses for `bootm` — which switches the calling core to AArch64
and jumps in.  Nothing is flashed, nothing signed is modified, and one power cycle puts you back
in stock.

```
cold power cycle
   └─ PBL → SBL1 → U-Boot (signed, untouched) → vendor OpenWrt 19.07 / Linux 5.4.213   ~60 s
        └─ /etc/rc.local (restored from /configs/sysupgrade.tgz) → /opt/iduhandoff/handoff.sh
             ├─ check ack counter / disarm flag, 4 s window, ensure only CPU0 is online
             └─ idu_guard: lock free RAM outside staging ranges, stage Image+DTB+descriptor,
                verify every byte, load spliced vehicle → cache flush + SMC 0x0200010F
                  └─ TZ switches CPU0 to AArch64 → mainline OpenWrt from mtd18 (slot A)
```

## This branch — `AAP321NK-R3.0`

Adds support for units running vendor firmware **`AAP321NK_R_3.0`**, where stock boots from
slot B and mainline OpenWrt lives in slot A:

* **`AAP321NK_R_3.0` layout**: stock boots **slot B = `mtd19`** (Stock OS), so custom/mainline
  OpenWrt is flashed separately (factory image) into the inactive **slot A = `mtd18`**.  Use
  `kit/owrt_mem.slotA.dtb` (`ubi.mtd=rootfs`) and install with `stock/install.sh /tmp A`.
  **Stock slot B (`mtd19`) is never touched** and remains the rollback path.
* **`stock/install.sh`** selects the slot-A DTB explicitly (`stock/install.sh /tmp A`), verifies
  its `ubi.mtd=rootfs` token, records `A` in `/opt/iduhandoff/slot`, and does not add a
  `ubi.mtd=` token to the stock U-Boot `bootargs`.
* **`kit/idu_guard` (+ `kit/idu_guard.c`)** is shipped and wired through `stock/install.sh`,
  `stock/handoff.sh`, `stock/fire-once.sh` and `stock/verify.sh`.  It protects the staging
  process from clobbering its own pages with the 13.8 MB Image write.
* **LED colours fixed in the slot-A DTB**: GPIO12 is `power-blue` (`blue:wan`), GPIO10 is
  `power-red` (`red:lan`); GPIO13 `power-green` and GPIO30 `power-white` are unchanged.  Use the
  LED-fixed `kit/owrt_mem.slotA.dtb` (`2a24e629…`).
* **`ROOTKEEP_PW` is required**: no default stock root password is shipped.  `stock/install.sh`
  stores the per-unit value in `/configs/rootkeep.pw` (mode 0600) on the unit.
* **Privacy/security scrub**: example IPs, default passwords, MACs/serials, personal paths and
  unit-specific backup references were removed from docs/scripts.  Use placeholders such as
  `root@<unit-ip>` and keep per-unit credentials/identities out of git.

### Partition layout and labels

On `AAP321NK_R_3.0`, **stock labels the currently booted slot `rootfs`** and the inactive slot
`rootfs_1`, while the mainline hand-off DTB uses **fixed labels**
(`mtd18` = `rootfs`, `mtd19` = `rootfs_1`). The labels therefore disagree, but the **MTD numbers,
sizes, and raw NAND offsets are fixed**:

| MTD | Size / NAND offset | Stock `/proc/mtd` label (active B) | Mainline DTB label | Actual content on `AAP321NK_R_3.0` | Role in this flow |
|---:|---|---|---|---|---|
| **18** | **100 MiB** (`0x06400000`) @ `0x055C0000` | `rootfs_1` | **`rootfs`** (`ubi.mtd=rootfs`) | 🟦 **Custom / mainline OpenWrt SNAPSHOT 2x.x** — UBI `kernel`, squashfs `rootfs`, UBIFS `rootfs_data`; verified arm64 Linux `6.18.52` | **Hand-off boot target (slot A).** Flashed separately with the OpenWrt factory image before installing the hand-off. |
| **19** | **100 MiB** (`0x06400000`) @ `0x0B9C0000` | **`rootfs`** | `rootfs_1` (not selected on `AAP321NK_R_3.0`) | 🟧 **Stock OS** — Nokia/Airtel vendor **OpenWrt SNAPSHOT 19.x** (`19.07-SNAPSHOT`, Linux `5.4.213`, `armv7l`); UBI `kernel`, `wifi_fw`, `bt_fw`, `ubi_rootfs`, `rootfs_data` | **Active stock slot B.** Signed boot chain boots it first on every cold power cycle; **never written by this kit** — untouched rollback path. |
| **15** | 32 MiB (`0x02000000`) @ `0x01540000` | `cfg` | `cfg` | Shared UBI state: `/configs/sysupgrade.tgz`, `rootkeep.sh` / `rootkeep.pw` (0600), `handoff.off`, `handoff.fired`, `handoff.ack`, `handoff.ack_seen`, `handoff.log`, optional `odcpe.conf` | Written by `stock/install.sh`, the stock hook, and mainline `handoff-ack`; shared by both sides and survives rootfs reflashes. |
| **22** | 170.75 MiB (`0x0AAC0000`) @ `0x149C0000` | `user_data` | `user_data` | UBI volume mounted `/opt`: `/opt/iduhandoff/{handoff.sh, idu_guard, idu_tool, owrt_Image, owrt_mem.dtb, desc_blob.bin, pty_owrt2.ko, slot}` | Installed once by `stock/install.sh`; read by the stock hook. Not touched by a hand-off fire. |
| 10 | 1.25 MiB (`0x00140000`) | `0:APPSBLENV` | `0:APPSBLENV` | Stock U-Boot environment; `bootargs` gains the single appended word **`maxcpus=1`**, original saved at `/configs/bootargs.orig` | Written once by `stock/install.sh`; **no `ubi.mtd=` token is added to stock `bootargs`**. |

**Label sanity check — run before flashing, installing, or upgrading:**

```sh
ssh "$UNIT" 'grep -E "mtd(18|19):" /proc/mtd'
# while stock is running:           mtd18 ... "rootfs_1"   mtd19 ... "rootfs"
# after hand-off, mainline running:  mtd18 ... "rootfs"     mtd19 ... "rootfs_1"
```

Both views describe the **same physical partitions**. Select by **MTD number**, never by the
`rootfs` label alone. The DTB's `/chosen/bootargs` token is what the hand-off kernel follows:

| Board | Active stock slot | Mainline OpenWrt slot | DTB | Installer argument | DTB bootarg token |
|---|---|---|---|---|---|
| **`AAP321NK_R_3.0`** | **B = `mtd19`** (stock `rootfs`) | **A = `mtd18`** | `kit/owrt_mem.slotA.dtb` | **`A`** | **`ubi.mtd=rootfs`** |

On `AAP321NK_R_3.0`, `mtd19` is always Stock OS and must never be overwritten, while mainline
OpenWrt belongs in `mtd18`. `stock/install.sh ... A` copies `kit/owrt_mem.slotA.dtb` to
`/opt/iduhandoff/owrt_mem.dtb`. The mainline DTB always uses the mainline labels
(`mtd18` = `rootfs`, `mtd19` = `rootfs_1`) — its bootarg token says which slot to mount, not what
stock calls it.

If a stock slot ever has to be restored from U-Boot, address it by NAND offset, not by a Linux
label: `mtd19` is 100 MiB at `0x0B9C0000` (`0x06400000`, 800 × 128 KiB PEBs). Normal hand-off
operation never erases or writes either `mtd18` or `mtd19`; only the separate initial flash writes
`mtd18`.

> [!WARNING]
> **Accidentally overwritten `mtd19` (Stock OS) / Stock OS bootloop?** Do not make further
> writes or improvise writes to other partitions. Use the verified recovery method:
> **[May-be-a-Human/AAP321NK-R3.0-Recovery](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery)**.
> It documents the `mtd19`-only recovery procedure (stock U-Boot + TFTP chunks) and troubleshooting
> for units left unbootable by an OpenWrt-side write to the Stock OS partition.

### Mandatory preflight before any update or upgrade

> [!CAUTION]
> **PAUSE / ABORT if you cannot verify every item below 100%.** Before **every** update or
> upgrade, confirm board/firmware compatibility and the partition **names, MTD numbers, labels,
> sizes, and free space**. If any value is missing, unexpected, or ambiguous, make no changes and
> stay on the currently running system.
>
> **STRICTLY DO NOT OVERWRITE `mtd19` — the active Stock OS (Nokia/Airtel/OpenWrt SNAPSHOT
> 19.x) — while upgrading.** On `AAP321NK_R_3.0`, `mtd19` is the untouched stock slot B and the
> rollback path. Any mainline upgrade must be confirmed to write only slot A (`mtd18`).
>
> **If `mtd19` was already overwritten or the unit is bootlooping:** make no further writes and
> follow the [AAP321NK_R_3.0 Stock OS recovery method](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery).

Run these read-only checks on the unit and compare the output with the table below:

```sh
cat /proc/device-tree/model; echo
uname -rm
grep -E 'mtd(18|19):' /proc/mtd
for m in 18 19; do
  off=$(cat /sys/class/mtd/mtd$m/offset 2>/dev/null)
  size=$(cat /sys/class/mtd/mtd$m/size 2>/dev/null)
  esz=$(cat /sys/class/mtd/mtd$m/erasesize 2>/dev/null)
  name=$(cat /sys/class/mtd/mtd$m/name 2>/dev/null)
  echo "mtd$m offset=$off size=$size erasesize=$esz name=$name"
done
```

| Check | Required result |
|---|---|
| **Board / compatibility** | Model identifies this `AAP321NK` board, vendor firmware is `AAP321NK_R_3.0`, stock runs slot B / `mtd19` (`5.4.213 armv7l`), and mainline OpenWrt runs slot A / `mtd18` (`aarch64`). Use only a mainline build that explicitly supports this model; check its release notes and image metadata before flashing. If the model, layout, or build compatibility is uncertain, **abort**. |
| **`mtd18` geometry** | Offset `0x55c0000` (`0x055C0000`), size `0x6400000` (**100 MiB**), erasesize `0x20000`. Label is `rootfs_1` while stock (active B) is running, or `rootfs` while mainline is running. |
| **`mtd19` geometry** | Offset `0xb9c0000` (`0x0B9C0000`), size `0x6400000` (**100 MiB**), erasesize `0x20000`. Label is `rootfs` while stock (active B) is running, or `rootfs_1` while mainline is running. **This is Stock OS — never overwrite it while upgrading.** |
| **Space** | Both rootfs slots are exactly **100 MiB** (`0x06400000`), including UBI overhead. Confirm the update image fits the target slot and that the staging filesystem has enough free space for the image plus a private backup; if free space cannot be confirmed, **abort**. |
| **Write target** | Confirm the upgrade explicitly targets only mainline slot A (`mtd18`) and preserves `mtd19`. If a tool selects by the `rootfs` label alone, does not show the exact target MTD, or proposes writing slot B / `mtd19` / Stock OS, **abort**. |

**Available mainline OpenWrt builds for upgrades:**
[May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK)
— confirm the build supports this board and `AAP321NK_R_3.0` layout before use. When in doubt, do not
flash; check the partition map again and ask for confirmation first.

> [!NOTE]
> **WiFi and handoff ack after first boot with builds from [May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK):**
> * **Release v1.1 and later (`r0-ee41c9d`+): automatic.** The image installs the vendor WiFi board
>   files at first boot (`S09aap321nk-wifi-bdf`) before `ath11k` loads, and bakes in
>   `S00handoff-ack`. No manual BDF script, no extra reboot and no `mainline/install.sh` are
>   required for the ack — just verify.
> * **Previous builds (pre-v1.1, e.g. `r0-106ddcc`): manual.** Run `tools/wifi-bdf-fix.sh` on the
>   mainline side and reboot, and install the ack service with `mainline/install.sh` if it is not
>   already in the overlay.
> Commands and verification: [First-boot WiFi and handoff ack: two methods](#first-boot-wifi-and-handoff-ack-two-methods).

## Verified on `AAP321NK_R_3.0` (2026-12-31: Release v1.1 / `r0-ee41c9d`)

* **Kernel / userspace**: mainline OpenWrt arm64 **Linux 6.18.52** (`r0-ee41c9d`, Release `v1.1`),
  machine model `Airtel/Nokia AAP321NK`; both CPUs online (`cpus: 0-1`). Earlier builds down to
  `r0-106ddcc` were verified with the same handoff layout on 2026-12-21.
* **Root / persistence**: squashfs on the target slot + UBIFS `rootfs_data` as the persistent
  overlay (`mount_root: switching to ubifs overlay`); files survive cold power cycles.
* **First-boot WiFi BDF and ack**: on Release `v1.1`, `S09aap321nk-wifi-bdf` installed both vendor
  `board.bin` files from Stock's read-only `wifi_fw` volume before the radios probed, both
  `board-2.bin` files were removed, and `S00handoff-ack` bumped `/configs/handoff.ack` on the first
  mainline boot — no manual `wifi-bdf-fix.sh` run, extra reboot, or `mainline/install.sh` needed.
* **Services**: `tun` module loaded with `/dev/net/tun`; Tailscale runs in kernel-TUN mode (it
  stays logged out until the unit's WAN/ODCPE identity is configured, which is per-unit and not
  part of this repo); LuCI listening on HTTP/HTTPS; LAN and both Wi-Fi radios up.
* **Hand-off loop**: `idu_guard` staged, verified and fired successfully on cold boot; the
  mainline `handoff-ack` service bumps `/configs/handoff.ack`, and the stock hook sees the bump
  and re-arms (`ack > seen`), so the loop is self-sustaining across cold power cycles.
* **LEDs**: correct stock colours after the DTB LED fix (`blue:wan` on GPIO12, `red:lan` on
  GPIO10).

See `docs/` for the design details and measured timings.

## Handoff method — precise cold-boot chain

The hand-off is **not** a bootloader replacement or a persistent kernel flash. On every cold
power cycle the signed chain still boots the vendor's 32-bit stock OS from `mtd19`; once stock
userspace is running, the hook stages the arm64 kernel + DTB into RAM and calls QSEE's
monitor-boot service to switch the calling core to AArch64 and jump into mainline OpenWrt from
`mtd18`. A disarmed (`/configs/handoff.off`) or failed attempt leaves the unit in stock.

### 0. Setup (done once, before the cold boot)

1. **Slot A (`mtd18`)** — while stock is running from slot B, the matching OpenWrt factory image
   is flashed separately into the inactive slot A (`mtd18`) following
   [`docs/INSTALL-slotA.md` §1](docs/INSTALL-slotA.md#1--flash-openwrt-into-slot-a-mtd18-only), and
   verified to contain UBI volumes `kernel`, `rootfs`, `rootfs_data`. `AAP321NK_R_3.0` stock
   stays in slot B (`mtd19`) and is never touched.
2. **Stock side** — `stock/install.sh /tmp A` copies the kit to `/opt/iduhandoff` (`mtd22`),
   selects `kit/owrt_mem.slotA.dtb` (`ubi.mtd=rootfs`) and copies it to
   `/opt/iduhandoff/owrt_mem.dtb`, records `A` in `/opt/iduhandoff/slot`, installs the stock root
   keeper, packs `/etc/rc.local`, `/etc/crontabs/root` and `/etc/config/luci` into
   `/configs/sysupgrade.tgz` (`mtd15`), appends **`maxcpus=1`** to stock U-Boot `bootargs`
   (original saved to `/configs/bootargs.orig`), and creates `/configs/handoff.off` (disarmed).
3. **Mainline side** — on **Release v1.1 and later** (`r0-ee41c9d`+),
   `/etc/init.d/handoff-ack` (`S00`) is baked into the image, so every mainline boot increments
   `/configs/handoff.ack` in `mtd15` with no extra step. On **previous builds**, run
   `mainline/install.sh` once in mainline to install the same service into the overlay. See
   [First-boot WiFi and handoff ack: two methods](#first-boot-wifi-and-handoff-ack-two-methods).
4. **Arming** — `rm /configs/handoff.off` removes the disarm flag; the next cold boot will fire.

### 1. Signed stock boot (about 60 s)

`PBL → SBL1` verifies the signed `QSEE` / `DEVCFG` / `APPSBL` images; signed U-Boot 2016.01
autoboots the signed vendor `kernel` + rootfs from active slot B (`mtd19`), running Nokia/Airtel
**OpenWrt 19.07-SNAPSHOT / Linux 5.4.213 (armv7l)**. Because bootargs contains `maxcpus=1`, CPU1
stays in reset and is not onlined by the vendor kernel.

### 2. Stock userspace hook

Early in stock boot the vendor's restore unpacks `/configs/sysupgrade.tgz` over `/` (S00),
restoring `/etc/rc.local` and the rootkeeper crontab. At `S95` (`/etc/init.d/done`),
`/etc/rc.local` starts `/configs/rootkeep.sh` (re-applies the stock root credential from
`/configs/rootkeep.pw`) and a background waiter that polls for `/opt/iduhandoff/handoff.sh`
(up to 90 × 2 s) because `/opt` (`mtd22`) is mounted later than `/etc`. Once present it runs:

```sh
sh /opt/iduhandoff/handoff.sh
```

### 3. State machine in `handoff.sh`: disarm, ack, 4-second window

1. If `/configs/handoff.off` exists → log and stay in stock.
2. If `/configs/handoff.fired` exists (a previous attempt touched it), compare
   `/configs/handoff.ack` with `/configs/handoff.ack_seen`:
   - `ack > seen` → mainline booted and `handoff-ack` bumped the counter → log
     `OK: last hand-off reached mainline`, clear the old attempt and continue (re-arm);
   - `ack == seen` → the previous fire never reached mainline (e.g. TZ hang / watchdog reset) →
     log `AUTO-DISARM`, touch `handoff.off`, exit to stock; no reset loop.
3. Record the current `ack` as `ack_seen`, remove `handoff.fired`, and open a **4-second** window
   (`sleep 4` with killer children) that watches for a serial keypress, plus a best-effort button
   probe (this unit has no `/dev/input`). If either is caught, it touches `handoff.off` and
   cancels. Once stock userspace owns the console the keypress escape is best-effort;
   `/configs/handoff.off` (from either side) and the U-Boot prompt are the reliable ways to stop.
4. Check `/sys/devices/system/cpu/online`: if only CPU `0` is online (the `maxcpus=1` case),
   leave secondaries in reset; if others are online, park them via `cpuN/online=0`. Mainline
   will then come up single-core because AArch64 PSCI cannot revive an AArch32 `CPU_OFF` core.
5. `sync`, `echo 3 > /proc/sys/vm/drop_caches`, touch `/configs/handoff.fired`, and run
   `/opt/iduhandoff/idu_guard /opt/iduhandoff`.

### 4. Guarded staging in stock RAM (`idu_guard`)

The stage intentionally overwrites ~14 MB of live stock RAM. `idu_guard` keeps the staging
process itself out of that range:

1. It stops other stock processes (`SIGSTOP`; thawed on failure), lowers `min_free_kbytes`, drops
   caches, and maps/locks tagged **guard** + **canary** pages over free RAM.
2. It reads `/dev/mem` over the destination ranges, unmaps only guard pages outside those ranges,
   copies itself to `/tmp`, then forks and `exec`s a fresh child that verifies its own pages are
   outside the blast radius.
3. The child stages into physical RAM:
   - `kit/owrt_Image` (arm64 mainline kernel, ~13.8 MB) at **`0x44000000`**;
   - `/opt/iduhandoff/owrt_mem.dtb` (the slot-A, LED-fixed mainline DTB copied from
     `kit/owrt_mem.slotA.dtb`; 448 MB `/memory`, mainline `ethernet@` nodes, `/chosen/bootargs`
     with `ubi.mtd=rootfs`) at **`0x48C00000`**;
   - `kit/desc_blob.bin` (80-byte descriptor) at **`0x48D00000`**:
     `{ u64 F0 = DTB address; 64 zero bytes; u64 F1 = kernel entry (Image + text_offset) }`.
4. It reads every staged byte back through `/dev/mem` and aborts on mismatch, re-checks its own
   pages, then calls `init_module()` on the spliced `kit/pty_owrt2.ko` vehicle.
5. If the SMC returns or refuses to take over, the child exits; the parent restores
   `min_free_kbytes`, thaws the paused processes, and stock keeps running. **Do not bypass
   `idu_guard`.**

### 5. Vehicle and the QSEE monitor-boot SMC

The vehicle is the unit's own `ptyconsole.ko` with a 164-byte position-independent payload
(`payload/pj_owrt2.s`) spliced into its `init_module` window — no compiler, module loader, or
dependency from the (now clobbered) stock rootfs is needed. Loaded at EL1, the payload:

1. masks IRQ/FIQ (`cpsid if`);
2. invalidates I-cache and cleans+invalidates the staged ranges **by MVA** (the TZ executes with
   the MMU off, so the caches are the only copy of the staged data);
3. issues `smc #0` for QSEE SCM function `0x0200010F` — the same TrustZone monitor-boot service
   U-Boot uses for `bootm` — as `a1=0x12`, `a2=descriptor PA`, `a3=0x50`, scratch pointer in `r6`.
   QSEE checks only the `0x50` descriptor size and its one-shot flag (no caller-EL or
   image-signature check), switches CPU0 from AArch32 EL1 to AArch64, and jumps to the descriptor's
   kernel entry.

### 6. Mainline boot from `mtd18` and the self-sustaining loop

The DTB's `/chosen/bootargs` (`ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs rootwait …`)
selects slot A (`mtd18`, mainline label `rootfs`), mounts its squashfs `rootfs` through
`ubiblock`, and uses `rootfs_data` as the persistent UBIFS overlay. `handoff-ack` (`S00`) attaches
`mtd15` (`cfg`) and increments `/configs/handoff.ack`; on the next cold boot the stock hook sees
`ack > seen` and fires again. If mainline never acknowledged, the hook auto-disarms. When CPU1
was left in reset (`maxcpus=1`), mainline's AArch64 PSCI brings it up and the unit runs
`cpus: 0-1`.

Mainline OpenWrt builds for upgrades:
[May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK). Before every
upgrade, repeat the [mandatory preflight](#mandatory-preflight-before-any-update-or-upgrade) and
**never overwrite `mtd19` (Stock OS)**.

#### First-boot WiFi and handoff ack: two methods

Choose the method matching the
[May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK) build flashed
into slot A (`mtd18`). Both methods only read Stock OS (`mtd19`); **never write `mtd19`.**

##### Method A — Release v1.1 and later (`r0-ee41c9d`+): automatic, verify only

No manual copy and no extra reboot are needed:

* `S09aap321nk-wifi-bdf` runs before `S10boot`/`kmodloader` loads `ath11k_ahb`. It mounts Stock
  OS's `wifi_fw` volume read-only, stages both vendor BDFs, verifies their MD5s, and commits them
  as `board.bin` in `/lib/firmware/ath11k/{IPQ5018,QCN6122}/hw1.0/`, then removes the generic
  `board-2.bin` files.
* `S00handoff-ack` is baked into the image and increments `/configs/handoff.ack` automatically.
  `mainline/install.sh` is **not** required for the ack; it remains optional only for installing
  or refreshing a per-unit `identity/odcpe.conf`.

After the first mainline boot, verify:

```sh
UNIT=root@<unit-ip>                    # mainline OpenWrt address
ssh "$UNIT" 'dmesg | grep -E "handoff-ack|aap321nk-wifi-bdf|aap321nk-wifi-init"'
ssh "$UNIT" 'ls -l /etc/aap321nk-wifi-bdf.done /etc/aap321nk-wifi-defaults-done'
ssh "$UNIT" 'ls -l /lib/firmware/ath11k/IPQ5018/hw1.0/board.bin \
  /lib/firmware/ath11k/QCN6122/hw1.0/board.bin'
ssh "$UNIT" 'ls /lib/firmware/ath11k/IPQ5018/hw1.0/board-2.bin \
  /lib/firmware/ath11k/QCN6122/hw1.0/board-2.bin 2>&1'
ssh "$UNIT" 'iwinfo phy0-ap0 info | grep -E "ESSID|Mode|Tx-Power"; \
  iwinfo phy1-ap0 info | grep -E "ESSID|Mode|Tx-Power"'
```

Expected: dmesg shows `handoff-ack: bumped to <n>` and `aap321nk-wifi-bdf: vendor BDFs
installed`; both `.done` markers exist; **both** `board.bin` files exist and **both**
`board-2.bin` paths report `No such file or directory`; both radios are up with the image's
first-boot wireless defaults (2.4 GHz `HE20`, configured 25 dBm; 5 GHz `HE80`, configured
30 dBm). Confirm the vendor BDF is active from the `board.bin` files and absent `board-2.bin`, not
from the 2.4 GHz dBm number alone. A healthy first boot also has no `/etc/aap321nk-wifi-rebooted`
marker. If `wifi_fw` is missing/damaged or staging fails, the script leaves the generic
`board-2.bin` in place, does not write the marker, logs the reason, and retries on the next boot;
the unit still boots with weaker generic WiFi limits.

##### Method B — Previous builds (pre-v1.1, e.g. `r0-106ddcc`): manual

Images built before Release v1.1 do not contain the automatic BDF installer and may lack the
baked-in ack writer. On the mainline side:

```sh
# 1) handoff ack writer — only if /etc/init.d/handoff-ack is not already present
#    (use the mainline endpoint for $UNIT if it differs from the stock address)
scp -O -r mainline "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/mainline/install.sh /tmp'
#   -> handoff-ack: bumped to 1 ;  handoff.ack = 1

# 2) WiFi BDF fix — manual copy from Stock's wifi_fw, then reboot
UNIT=root@<unit-ip>                    # mainline OpenWrt address
scp -O tools/wifi-bdf-fix.sh "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/wifi-bdf-fix.sh'  # restores vendor board files from stock wifi_fw
ssh "$UNIT" 'reboot'                   # required: board files load at radio probe
```

If either radio is disabled on a fresh previous-build image, enable both first in LuCI or with
`uci`:

```sh
ssh "$UNIT" 'uci set wireless.radio0.disabled=0; uci set wireless.default_radio0.disabled=0;
uci set wireless.radio1.disabled=0; uci set wireless.default_radio1.disabled=0;
uci commit wireless; wifi reload'
```

Do not skip the reboot; `wifi reload` alone is not enough. After reboot, verify
`iwinfo phy0-ap0 info` and `iwinfo phy1-ap0 info` report the full configured/vendor TX power
(**30 dBm** capability; the generic upstream BDF clamped 5 GHz to 22 dBm and 2.4 GHz to
27 dBm). Full manual details, rollback, and 160 MHz notes:
**[docs/WIFI-POWER-FIX.md](docs/WIFI-POWER-FIX.md)**. On Release v1.1+, this manual script is a
fallback only.

### What is written where

| Location | Contents | Written by |
|---|---|---|
| Stock RAM `0x44000000`, `0x48C00000`, `0x48D00000` | arm64 Image, slot-A DTB, 80-byte descriptor | Every hand-off fire; transient, ~14 MB of live stock RAM is intentionally clobbered |
| `mtd10` `0:APPSBLENV` | `bootargs` gains one appended `maxcpus=1`; original saved in `/configs/bootargs.orig` | `stock/install.sh` once (no environment write during a fire) |
| `mtd15` `cfg` | `/configs/sysupgrade.tgz`, `rootkeep.sh` / `rootkeep.pw`, `handoff.{off,fired,ack,ack_seen,log}`, optional `odcpe.conf` | `stock/install.sh`, the stock hook, mainline `handoff-ack` |
| `mtd22` `user_data` | `/opt/iduhandoff` kit | `stock/install.sh` once |
| `mtd18` slot A (mainline label `rootfs`) | mainline OpenWrt `kernel`, squashfs `rootfs`, UBIFS `rootfs_data` | Flashed separately before install; **not** written by the hand-off kit |
| `mtd19` slot B (stock label `rootfs`) | Nokia/Airtel stock OS 19.07-SNAPSHOT / Linux 5.4.213 | **Never written by this kit**; active stock boot + rollback |
| `mtd0`–`mtd14` signed boot chain, `BOOTCONFIG` | SBL1, MIBIB, QSEE, DEVCFG, CDT, U-Boot, ART, etc. | Untouched |

**Recovery if `mtd19` (Stock OS) was accidentally overwritten:** use the dedicated
**[AAP321NK-R3.0-Recovery](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery)** method.
Do not attempt to restore Stock OS with `mtd write` or `ubiformat` from OpenWrt.

Requirements, step-by-step install, and the arming procedure: **[INSTALL.md](INSTALL.md)**.
`AAP321NK_R_3.0` runbook: **[docs/INSTALL-slotA.md](docs/INSTALL-slotA.md)**.

## Layout

| path | what |
|---|---|
| `kit/` | staged artifacts: `idu_tool` (+ source), `idu_guard` (+ source), the mainline slot-A DTB `owrt_mem.slotA.dtb` (`ubi.mtd=rootfs`) plus the `.dts` reference dump (`tools/make-dtb.sh` checks/patches them), and `desc_blob.bin` |
| `payload/` | the ARM asm payload, the exit stub, and the spliced `pty_owrt2.ko` vehicle |
| `stock/` | run-on-the-unit: `install.sh`, `fire-once.sh`, `verify.sh`, `uninstall.sh`, `handoff.sh` (the hook), `rootkeep.sh` |
| `mainline/` | the arm64 half: `handoff-ack` (S00 ack writer) + `install.sh` |
| `tools/` | `extract-kernel.py` (UBI kernel volume → arm64 Image), `splice-pty.py`, `build.sh` (builds `idu_tool` + `idu_guard`), `make-dtb.sh`, `console.py`, `wifi-bdf-fix.sh` (manual WiFi BDF fallback for previous builds — Release v1.1+ installs vendor BDFs automatically; see `docs/WIFI-POWER-FIX.md`) |
| `docs/` | `OVERVIEW.md`, `TAKEOVER.md`, `DESIGN.md`, `FLASH-MAP.md`, `PROVENANCE.md`, `RECOVERY.md`, `WIFI-POWER-FIX.md`, `INSTALL-slotA.md` |

## Safety

* **Nothing signed is written.** The kit stages into RAM only; the U-Boot env change is one
  appended word (`maxcpus=1`) and `$C/bootargs.orig` records the original.  On `AAP321NK_R_3.0`,
  `mtd19` is the active Stock OS (never written by this kit) and `mtd18` is Custom/mainline
  OpenWrt (flashed separately before install).
* **If `mtd19` (Stock OS) was accidentally overwritten:** stop writing to flash and use the
  dedicated **[AAP321NK-R3.0-Recovery](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery)**
  procedure for the `mtd19`-only stock U-Boot/TFTP restore and bootloop troubleshooting.
* **Escape:** `touch /configs/handoff.off` — from stock, from mainline, or from the failsafe
  shell (`docs/RECOVERY.md`); later boots then stay in stock.  Re-arm with `rm`.  A keypress in
  the 4 s window also disarms, but only while the console is free: once stock is up the vendor's
  console owner consumes every byte (measured — `dd`/`read`/`cat` see 0 while the tty echoes), so
  treat the U-Boot prompt or the disarm flag as the way in.
* **Watchdog:** if a hand-off ever hangs the TZ, the box resets into stock and the hook
  auto-disarms on the next boot rather than looping.  See `docs/RECOVERY.md`.
* **Credentials:** no default passwords ship in this repo.  Stock root access is provisioned by
  `stock/install.sh` from `ROOTKEEP_PW` (stored on the unit as `/configs/rootkeep.pw`, 0600)
  and re-applied by `stock/rootkeep.sh`.  Mainline root access comes from your OpenWrt image or
  overlay; set a strong credential before putting a unit anywhere but a bench.  Never commit
  per-unit passwords, SSH keys, Tailscale state/accounts, SN/MAC sets, or `identity/odcpe.conf`.
* **Staging is guarded but destructive by design:** the Image overwrites ~14 MB of live stock
  RAM; `idu_guard` prevents the staging process itself from being hit, and the SMC follows within
  a second.  A busy stock userspace may still notice the clobber briefly.

## Caveats

* Built for this model and this stock firmware family (kernel `5.4.213`, OpenWrt 19.07-SNAPSHOT
  `ipq50xx_32`): the vehicle module, the mtd layout and the QSEE service table are all
  firmware-specific.  It is not a generic IPQ5018 trick.
* Stock still boots first for ~60 s; that is the price of leaving the signed chain intact.
* The auto-disarm path is logic-verified but has not been exercised by a real TZ hang.
* Both cores only come up if nothing onlined CPU1 in stock: a parked (AArch32 `CPU_OFF`) core
  cannot be revived by mainline's AArch64 PSCI.  The hook parks one only when it is actually
  running; `maxcpus=1` prevents that.
* On `AAP321NK_R_3.0`, the stock `/proc/mtd` names and mainline DTB names disagree (see the
  table above).  Always pass slot `A` to `stock/install.sh` and confirm with `sh stock/verify.sh`.

## License / provenance

GPL-2.0 (`LICENSE`).  Every artifact here was produced by reverse-engineering this unit and
building OpenWrt for it; there is no vendor code except the deliberately patched `pty_owrt2.ko`
vehicle and the kernel Image extracted from the unit's own flash — see
[docs/PROVENANCE.md](docs/PROVENANCE.md).
