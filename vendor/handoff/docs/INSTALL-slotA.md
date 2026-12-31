# `AAP321NK_R_3.0` install runbook — Stock OS on slot B (`mtd19`), mainline OpenWrt on slot A (`mtd18`)

**What this is.** The complete bring-up runbook for an `AAP321NK_R_3.0` whose stock firmware is
active on **slot B (`mtd19`)**: flash mainline OpenWrt into the inactive **slot A (`mtd18`)**,
install the stock hand-off kit, install the mainline ack service, and arm the cold-boot hand-off.
See [`INSTALL.md`](../INSTALL.md) for the shared install phases and mechanism.

**The two partitions that matter — never confuse them:**

- 🟧 **`mtd19` = Stock OS** (Nokia/Airtel/OpenWrt SNAPSHOT 19.x, active slot B). **Never write or
  erase `mtd19` during this procedure.** It is the untouched rollback path.
- 🟦 **`mtd18` = mainline OpenWrt** (slot A). This is the **only** rootfs slot you flash here.

---

## 0 — `AAP321NK_R_3.0` layout and flash-safety checks (READ FIRST)

| item | `AAP321NK_R_3.0` value | what it means |
|---|---|---|
| Active stock slot | **B = `mtd19`** | Stock always cold-boots from `mtd19`; never write it. |
| Mainline OpenWrt slot | **A = `mtd18`** | Flash the matching OpenWrt factory image here only. |
| Stock `/proc/mtd` labels (while stock is running) | **`mtd18 rootfs_1`**, **`mtd19 rootfs`** | Stock puts `rootfs` on the *active* slot. Do not select by label alone. |
| Mainline DTB labels | `mtd18 rootfs`, `mtd19 rootfs_1` | The mainline hand-off DTB always uses fixed index labels; select by **MTD number**. |
| Hand-off DTB | `kit/owrt_mem.slotA.dtb` (`ubi.mtd=rootfs`) | Installer argument **`A`**. |
| `mtd18` geometry | offset `0x055C0000`, size `0x06400000` (**100 MiB**), erasesize `0x20000` | Flash target. |
| `mtd19` geometry | offset `0x0B9C0000`, size `0x06400000` (**100 MiB**), erasesize `0x20000` | **Stock OS — never write.** |
| QSEE / TZ (`mtd4`) | Same service table; some builds only re-signed | `idu_tool`/`desc_blob`/addresses unchanged; no re-RE needed. |
| Root shell | Per-unit keeper installed | `ROOTKEEP_PW` is required; no default password is shipped. |

**The rule that drives everything:** *stock keeps booting from **slot B / `mtd19`**; OpenWrt is
flashed into **slot A / `mtd18`** and is only booted by the RAM hand-off kernel.* `mtd19` is never
touched and is the guaranteed rollback. If `/proc/mtd` does not match the table above, **stop and
do not flash anything**.

### Slot/label and geometry sanity check

Run this **on stock** before flashing anything:

```sh
ssh "$UNIT" 'grep -E "mtd(18|19):" /proc/mtd
for m in 18 19; do
  off=$(cat /sys/class/mtd/mtd$m/offset 2>/dev/null)
  size=$(cat /sys/class/mtd/mtd$m/size 2>/dev/null)
  esz=$(cat /sys/class/mtd/mtd$m/erasesize 2>/dev/null)
  name=$(cat /sys/class/mtd/mtd$m/name 2>/dev/null)
  echo "mtd$m offset=$off size=$size erasesize=$esz name=$name"
done'
# Required while stock is running (active slot B):
#   mtd18 ... "rootfs_1"   -> offset 0x55c0000 size 0x6400000 erasesize 0x20000 name=rootfs_1
#   mtd19 ... "rootfs"     -> offset 0xb9c0000 size 0x6400000 erasesize 0x20000 name=rootfs
# If mtd18/mtd19 names are swapped, you are on mainline (not stock) or the layout is wrong:
#   STOP. Do not flash from mainline sysupgrade; cold-boot back to stock and re-check.
```

Stock labels the **active** slot `rootfs`, so on `AAP321NK_R_3.0` the stock names are the reverse
of the mainline DTB names (`mtd18 rootfs` / `mtd19 rootfs_1`). `stock/install.sh` requires the
explicit slot-A argument (`A`) and verifies the DTB's `ubi.mtd=rootfs` token. Never pass `B` or
select a target by the `rootfs` label alone.

---

## 0.1 — Prereqs / what you need at the bench

* **Serial console** on the unit (`ttyMSM0`, 115200 8N1) — the test fire is only observable there.
* **Cold power control** — relay or a mains switch wired to *this* unit.
* **Root shell:** `UNIT=root@<unit-ip>` using the unit's stock credentials (provisioned via
  `ROOTKEEP_PW`/`/configs/rootkeep.pw`, or the owner's authorized key).  Verify:
  `ssh "$UNIT" 'id; uname -rm'` → `uid=0 … 5.4.213 armv7l`.
* **`scp` note:** stock has no sftp-server; the documented commands use `scp -O` (legacy
  protocol), which works.  If any `scp -O` fails, fall back to
  `tar c … | ssh "$UNIT" 'tar x -C /tmp'`.
* Host tools: `python3`, `dtc`/`fdtget`/`fdtput` (device-tree-compiler).
* **Backup:** keep a full partition dump of the unit before flashing anything.  Never publish or
  commit backups — they contain per-unit identity and credentials.

---

## 1 — Flash OpenWrt into **slot A (`mtd18`) only**

Stock boots from active slot B (`mtd19`), so `mtd18` is the inactive slot and is the **only**
partition to flash. **Never flash or erase `mtd19` (Stock OS); never guess the target from the
`rootfs` label; never use mainline `sysupgrade` to flash this image into the stock slot.**
Back up `mtd18` first, then flash the factory image built for this board.

> [!CAUTION]
> **Preflight gate:** confirm `mtd18` is 100 MiB at `0x055C0000` with stock label `rootfs_1`, and
> `mtd19` is 100 MiB at `0x0B9C0000` with stock label `rootfs`, while stock is running. If any
> value differs, **STOP** and do not run `ubiformat` or `dd`. `mtd19` is normally attached and
> mounted as the running Stock OS — never detach it. If `mtd18` is already attached, detach only
> `mtd18` (`ubidetach -m 18`) before flashing. In every OpenWrt flash command below the target
> is `/dev/mtd18` — never `/dev/mtd19`, never `/dev/mtd0`–`mtd17`, never a whole-disk device.

```sh
UNIT=root@<unit-ip>
IMG=/path/to/openwrt-qualcommax-ipq50xx-airtel_aap321nk-squashfs-factory.ubi
BACKUP_DIR=/path/to/private-unit-backup        # keep per-unit backups out of git/cloud shares

# 1a. confirm stock layout and geometry, and that mtd18 is NOT attached
ssh "$UNIT" 'grep -E "mtd(18|19):" /proc/mtd
for m in 18 19; do
  echo "mtd$m offset=$(cat /sys/class/mtd/mtd$m/offset) size=$(cat /sys/class/mtd/mtd$m/size) erasesize=$(cat /sys/class/mtd/mtd$m/erasesize) name=$(cat /sys/class/mtd/mtd$m/name)"
done
echo ---
for u in /sys/class/ubi/ubi[0-9]*; do [ -r "$u/mtd_num" ] && echo "$u -> mtd$(cat "$u/mtd_num")"; done'
#   Required while stock is running:
#     mtd18 ... "rootfs_1"  offset=0x55c0000 size=0x6400000 erasesize=0x20000 name=rootfs_1
#     mtd19 ... "rootfs"    offset=0xb9c0000 size=0x6400000 erasesize=0x20000 name=rootfs
#   If any value differs, STOP. Do not flash.
#   If any ubiX maps to mtd18, detach only mtd18 before flashing:
#     ssh "$UNIT" 'ubidetach -m 18'
#   NEVER run ubidetach on mtd19 — it holds the running Stock OS.

# 1b. back up the stock slot-A (mtd18) rootfs before overwriting it (rollback insurance)
ssh "$UNIT" 'dd if=/dev/mtd18 bs=1M 2>/dev/null | gzip -1' > "$BACKUP_DIR/mtd18_slotA_stock.gz"
ls -l "$BACKUP_DIR/mtd18_slotA_stock.gz"       # ~100 MiB raw; keep private, never commit/publish

# 1c. push the factory image and flash it into mtd18 (slot A) ONLY
cat "$IMG" | ssh "$UNIT" 'cat > /tmp/factory.ubi'
ssh "$UNIT" 'command -v ubiformat || echo NO_UBIFORMAT'      # stock should have mtd-utils
ssh "$UNIT" 'ubiformat /dev/mtd18 -f /tmp/factory.ubi -y && echo FLASHED_OK'

# 1d. verify the 3-volume OpenWrt layout landed in mtd18 (slot A)
ssh "$UNIT" 'ubidetach -m 18 2>/dev/null
D=$(ubiattach -m 18 2>&1 | sed -n "s/.*UBI device number \([0-9]*\).*/\1/p")
[ -n "$D" ] || { echo "attach mtd18 failed"; exit 1; }
ubinfo /dev/ubi$D -a | grep -E "Name|Present|Type"
ubidetach -d $D'
#   expect volumes: kernel (static), rootfs (static/squashfs), rootfs_data (dynamic)
```

> If `ubiformat` is missing on stock, boot the OpenWrt **initramfs** in RAM via U-Boot
> (`NOKIA >` → enter the bootloader using the unit's own bootloader password → `IPQ5018#` prompt;
> tftp the `…-initramfs-uImage.itb`, `bootm`) and run `ubiformat /dev/mtd18` from there.  Do
> **not** change `BOOTCONFIG` and do **not** write `mtd19`.

**Safety at this point:** the active slot is still B (`mtd19`, stock), so a power cycle boots
stock exactly as before.  Slot A (`mtd18`) now holds OpenWrt but nothing boots it yet.

---

## 2 — Select the **slot-A** DTB and extract the matching kernel (on the host)

⚠ **The DTB must stay the shipped MAINLINE, LED-fixed slot-A DTB (`kit/owrt_mem.slotA.dtb`).**
It has the 172-node mainline tree, `ethernet@39c00000`/`ethernet@39d00000`, the 448 MB
`/memory`, and `/chosen/bootargs` carrying `ubi.mtd=rootfs` (slot A / `mtd18`). It carries the
LED fix (GPIO12 `power-blue`, GPIO10 `power-red`). **Never rebuild the DTB from
`kit/owrt_mem.dts`** — that `.dts` is only a reference dump, and a recompiled/stale one brings
the *vendor* `ess-switch`/`nss-dp` nodes with it, after which the mainline kernel binds **no
Ethernet at all**: no `ipq5018-gmac-dwmac` probe, the PHY logs `failed to get and enable RX
clock`, an `mdio_…: deferred probe` line, and the unit comes up with `lo` only. Patch the
bootargs in the *blob* instead (`fdtput`), which touches nothing else. The repo's legacy
`kit/owrt_mem.dtb` (slot B / `ubi.mtd=rootfs_1`) is **not** used for `AAP321NK_R_3.0`.

```sh
cd aap321nk-handoff

# 2a. check the shipped slot-A DTB (this IS the "bootargs edit" — prebuilt, byte-verified)
sh tools/make-dtb.sh check kit/owrt_mem.slotA.dtb
#   must print: slot rootfs ... ok and md5 2a24e6293995ad92ec5e603e4a326ea6
#   regenerate only if needed: sh tools/make-dtb.sh slotA

# 2b. (nothing to rebuild — there is deliberately no dtc/dts step; see the warning above)
#     stock/install.sh /tmp A copies kit/owrt_mem.slotA.dtb to /opt/iduhandoff/owrt_mem.dtb
#     for you. Never substitute kit/owrt_mem.dtb (legacy slot-B blob) on this unit.

# 2c. extract the matching arm64 Image FROM slot A's kernel volume (kernel == rootfs build)
#     (set UNIT to the stock endpoint; see INSTALL.md Phase 1 for the full command)
ssh "$UNIT" 'M=18; D=$(ubiattach -m $M 2>&1 | sed -n "s/.*UBI device number \([0-9]*\).*/\1/p"); \
  [ -n "$D" ] || for u in /sys/class/ubi/ubi[0-9]*; do [ -r "$u/mtd_num" ] && [ "$(cat $u/mtd_num)" = "$M" ] && D=${u##*/ubi}; done; \
  V=""; for v in /sys/class/ubi/ubi${D}_*; do [ -r "$v/name" ] && [ "$(cat "$v/name")" = kernel ] && V=${v##*_}; done; \
  [ -n "$V" ] || { echo "no kernel volume on ubi$D"; exit 1; }; \
  dd if=/dev/ubi${D}_${V} of=/tmp/slotA_kvol.bin bs=4096 2>/dev/null; ls -l /tmp/slotA_kvol.bin'
scp -O "$UNIT":/tmp/slotA_kvol.bin /tmp/slotA_kvol.bin
python3 tools/extract-kernel.py /tmp/slotA_kvol.bin kit/owrt_Image
ls -l kit/owrt_Image           # arm64 Image (not committed; gitignored)

# 2d. sanity: all shipped artifacts match MANIFEST.md5
md5sum -c MANIFEST.md5
```

---

## 3 — Stock half (kit into `/opt`, hook, `maxcpus=1`) — leaves it **disarmed**

`stock/install.sh` is idempotent.  It selects the slot-A DTB, verifies its token, and installs
the root keeper from `ROOTKEEP_PW`; no default password is shipped.

```sh
cd aap321nk-handoff
UNIT=root@<unit-ip>
# Read the per-unit stock password locally (no echo) and pass it on stdin; ssh does not forward
# local environment variables by default.
read -rs ROOTKEEP_PW && export ROOTKEEP_PW

scp -O -r kit payload stock mainline "$UNIT":/tmp/
printf '%s\n' "$ROOTKEEP_PW" | ssh "$UNIT" 'IFS= read -r ROOTKEEP_PW; export ROOTKEEP_PW; sh /tmp/stock/install.sh /tmp A'
unset ROOTKEEP_PW
```

What it does:

* copies the kit to `/opt/iduhandoff`; copies `kit/owrt_mem.slotA.dtb` to
  `/opt/iduhandoff/owrt_mem.dtb`; writes `A` to `/opt/iduhandoff/slot`;
* installs/refreshes `/configs/rootkeep.sh` and stores the password in
  `/configs/rootkeep.pw` (mode 0600);
* writes `/etc/rc.local` + the crontab line and refreshes `/configs/sysupgrade.tgz`;
* **appends `maxcpus=1`** to the U-Boot `bootargs` (original saved to `/configs/bootargs.orig`);
  it does not add any `ubi.mtd=` token to the stock command line;
* creates `/configs/handoff.off` (disarmed).

Verify:

```sh
ssh "$UNIT" 'cat /opt/iduhandoff/slot; fw_printenv bootargs; ls -l /opt/iduhandoff; ls /configs/handoff.off && echo DISARMED_OK'
#   slot -> A
#   bootargs must end with " maxcpus=1" (this unit's base is "console=ttyMSM0,115200n8")
ssh "$UNIT" 'sh /tmp/stock/verify.sh'      # slot selection: A, DTB ok (slot-A, ubi.mtd=rootfs, md5 2a24e629…)
```

---

## 4 — Manual test fire (watch the serial console)

```sh
ssh "$UNIT" 'sh /tmp/stock/fire-once.sh'
```

On the **serial console** you want to see `idu_guard`'s staging/firing lines with
`[fire] verified Image … ok`, then:

```
[    0.000000] Booting Linux on physical CPU 0x0000000000
[    0.000000] Linux version 6.18.52 … aarch64 … Machine model: Airtel/Nokia AAP321NK
[    2.8] VFS: Mounted root (squashfs filesystem) …
[   4...] mount_root: switching to ubifs overlay
```

> **First-fire note:** if the *current* stock boot still had secondaries running (i.e. `maxcpus=1`
> was only just written to the U-Boot env), the fire parks CPU1 and mainline comes up with
> **one core** — expected.  The next cold stock boot uses `maxcpus=1`, and the fire after that
> brings both cores up.  Check with `cat /sys/devices/system/cpu/online` on the mainline side.

Then, after it settles, reach the mainline side (its address and root credentials come from the
OpenWrt image/overlay you flashed — set a strong root credential before relying on it) and check
`uname -m` → `aarch64`.  **Do not arm until this manual fire lands in mainline.**  If it drops
back to stock, see `docs/RECOVERY.md` and `/configs/handoff.log` (check staging/guard lines and
that `maxcpus=1` is in `bootargs`).

Watch for these failure signatures:

* `System is deadlocked on memory` → wrong DTB (must be the 448 MB one from §2).
* **boots with only `lo` — no `eth*`/`lan1`/`br-lan`** → vendor-flavoured DTB: the kernel never
  probes `ipq5018-gmac-dwmac`, the PHY logs `failed to get and enable RX clock`, and an
  `mdio_…: deferred probe` line appears.  Diagnose with `sh tools/make-dtb.sh check <dtb>` and
  fix by using the shipped `kit/owrt_mem.slotA.dtb` (never a recompiled one).
* panics with `no root=` / can't mount → wrong slot token; confirm
  `sh tools/make-dtb.sh check kit/owrt_mem.slotA.dtb` prints `slot rootfs`, and
  `sh stock/verify.sh` shows `slot selection: A`.
* mainline mounts but overlay changes vanish → `mount | grep overlay` must show the overlay
  backed by the target slot's `rootfs_data` volume; if the overlay volume is missing,
  `rootfs_data` didn't format (re-flash §1).
* `[guard]` abort / `[fire] VERIFY MISMATCH` → re-copy the kit from the host and retry; do not
  bypass `idu_guard`.

---

## 5 — Mainline half (handoff ack + WiFi BDF) — in the same mainline session

Choose the method matching the flashed
[May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK) build. Use the
mainline endpoint for `$UNIT` if it differs from the stock address. Both methods only read Stock
OS (`mtd19`); **never write `mtd19`.**

### Method A — Release v1.1 and later (`r0-ee41c9d`+): automatic, verify only

No manual ack install and no manual BDF copy/reboot are required:

* `/etc/init.d/handoff-ack` (`S00`) is baked into the image; every mainline boot bumps
  `/configs/handoff.ack`, the only proof the stock hook accepts to re-arm.
* `S09aap321nk-wifi-bdf` installs both vendor `board.bin` files from Stock's read-only `wifi_fw`
  volume before `ath11k_ahb` probes, verifies their MD5s, removes both generic `board-2.bin`
  files, and writes `/etc/aap321nk-wifi-bdf.done`.
* `S98aap321nk-wifi-init` applies the image's first-boot wireless defaults and writes
  `/etc/aap321nk-wifi-defaults-done`.
* `mainline/install.sh` is **not** required for the ack on this image; it is optional only for
  installing/refreshing a per-unit `identity/odcpe.conf` (see §5.1).

Verify on mainline:

```sh
ssh "$UNIT" 'dmesg | grep -E "handoff-ack|aap321nk-wifi-bdf|aap321nk-wifi-init"'
ssh "$UNIT" 'ls -l /etc/aap321nk-wifi-bdf.done /etc/aap321nk-wifi-defaults-done'
ssh "$UNIT" 'ls -l /lib/firmware/ath11k/IPQ5018/hw1.0/board.bin \
  /lib/firmware/ath11k/QCN6122/hw1.0/board.bin'
ssh "$UNIT" 'ls /lib/firmware/ath11k/IPQ5018/hw1.0/board-2.bin \
  /lib/firmware/ath11k/QCN6122/hw1.0/board-2.bin 2>&1'
ssh "$UNIT" 'iwinfo phy0-ap0 info | grep -E "ESSID|Mode|Tx-Power"; \
  iwinfo phy1-ap0 info | grep -E "ESSID|Mode|Tx-Power"'
```

Expect `handoff-ack: bumped to <n>`, `aap321nk-wifi-bdf: vendor BDFs installed`, both `.done`
markers, both `board.bin` files present, both `board-2.bin` paths reporting `No such file or
directory`, and both radios up with the image's first-boot defaults (2.4 GHz `HE20`, configured
25 dBm; 5 GHz `HE80`, configured 30 dBm). Confirm BDF activation from the board files, not the
2.4 GHz number alone. A healthy first boot has no `/etc/aap321nk-wifi-rebooted` marker. If
`wifi_fw` is missing/damaged or staging fails, the script leaves the generic `board-2.bin` in
place, does not write the marker, logs the reason, and retries on the next boot; the unit still
boots with weaker generic WiFi limits. Full details and fallback:
**[README — two methods](../README.md#first-boot-wifi-and-handoff-ack-two-methods)**.

### Method B — Previous builds (pre-v1.1, e.g. `r0-106ddcc`): manual

Install/refresh the ack writer if `/etc/init.d/handoff-ack` is not already present:

```sh
scp -O -r mainline "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/mainline/install.sh /tmp'
#   -> handoff-ack: bumped to 1 ;  handoff.ack = 1
```

Installs `/etc/init.d/handoff-ack` (S00) into the persistent overlay; every mainline boot bumps
`/configs/handoff.ack`, which is the only proof the stock hook accepts to re-arm.

Previous builds also ship generic upstream WiFi board files that clamp range/TX power. After
this first mainline boot, enable both radios in LuCI or `uci` if disabled, then run the manual
BDF fix and reboot:

```sh
UNIT=root@<unit-ip>                    # mainline OpenWrt address
scp -O tools/wifi-bdf-fix.sh "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/wifi-bdf-fix.sh'  # reads Stock mtd19 wifi_fw only; installs vendor BDFs
ssh "$UNIT" 'reboot'                   # required: board files load at radio probe
```

Enable both radios first if needed:

```sh
ssh "$UNIT" 'uci set wireless.radio0.disabled=0; uci set wireless.default_radio0.disabled=0;
uci set wireless.radio1.disabled=0; uci set wireless.default_radio1.disabled=0;
uci commit wireless; wifi reload'
```

Do not skip the reboot; `wifi reload` alone is not enough. After reboot, verify
`iwinfo phy0-ap0 info` and `iwinfo phy1-ap0 info` report the full vendor TX power (**30 dBm**
capability; generic upstream BDF clamped 5 GHz to 22 dBm and 2.4 GHz to 27 dBm). Full manual
details, rollback, and 160 MHz notes: **[WIFI-POWER-FIX.md](WIFI-POWER-FIX.md)**. On Release
v1.1+, the manual script is a fallback only.

---

## 5.1 — The unit's ODCPE identity (do this before serving)

The flashed image ships **no** unit identity (`ODCPE_ENABLED=0` placeholder) — by design, so the
images stay publishable (see `INSTALL.md`).  This unit needs **its own** matched set (SN +
WAN/ctrl MACs + PPPoE user/credential) — never another unit's.  Put it on the vendor `cfg`
volume (mainline mounts it at `/mnt/cfg`; the loader reads that path first and also accepts
mainline's own overlay):

```sh
ssh "$UNIT" 'ubiattach -m 15 >/dev/null 2>&1; mkdir -p /mnt/cfg
  mount -t ubifs ubi1:cfg /mnt/cfg 2>/dev/null || mount -t ubifs ubi0:cfg /mnt/cfg'
ssh "$UNIT" 'cat > /mnt/cfg/odcpe.conf && chmod 600 /mnt/cfg/odcpe.conf' < identity/odcpe.conf
ssh "$UNIT" 'grep -E "^ODCPE_(ENABLED|SN|PPP_USER)=" /mnt/cfg/odcpe.conf; sync'
ssh "$UNIT" '/etc/init.d/odcpe-wan restart'                        # apply it now
```

Start from `identity/odcpe.local.conf.example` in this repo.  Keep the filled file **out of git**
(`identity/odcpe.conf` is gitignored) and out of every image.  It survives a rootfs reflash because
it lives on `cfg` (mtd15), not in the OpenWrt rootfs.

---

## 6 — Arm and verify a real cold cycle

```sh
# power-cycle back into stock first (still disarmed), then arm:
ssh "$UNIT" 'rm /configs/handoff.off && sync'
```

Now **cold-cut the power** and let it run untouched.  Stock (~60–70 s) → console shows
`[iduhandoff] … handing off to mainline …` → mainline.  On the next stock visit
`/configs/handoff.log` should read
`OK: last hand-off reached mainline (ack 1 > seen 0) - re-arming`.
Full state dump either side: `sh stock/verify.sh` (now slot-aware: it expects `slot selection: A`,
`owrt_mem.dtb` carrying `ubi.mtd=rootfs` with md5 `2a24e629…`, and the LED-fixed DTB).

Do **two** cold cycles to confirm the loop is self-sustaining (the ack counter keeps incrementing
untouched).

---

## Controls & rollback

| want | do |
|---|---|
| stay in stock | `touch /configs/handoff.off` (from stock, mainline, or failsafe); re-arm with `rm` |
| revert bootargs | `stock/uninstall.sh` restores `bootargs` from `/configs/bootargs.orig` |
| remove the kit | `stock/uninstall.sh --purge` then, in mainline, `mainline/uninstall.sh` |
| **full revert to bone-stock** | disarm, then reflash slot A (`mtd18`) from your private stock backup: `zcat "$BACKUP_DIR/mtd18_slotA_stock.gz" \| ssh "$UNIT" 'ubidetach -m 18 2>/dev/null; dd of=/dev/mtd18 bs=1M'` (**target `/dev/mtd18` only — never `/dev/mtd19`**; active slot B stock was never touched, so even skipping this the box still cold-boots stock once disarmed) |
| **accidentally overwritten `mtd19` (Stock OS) / Stock OS bootloop** | stop all writes and follow **[AAP321NK-R3.0-Recovery](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery)** — the dedicated `mtd19`-only stock U-Boot/TFTP recovery procedure |

**Your safety net the whole way:** active slot **B / `mtd19`** is untouched Stock OS.  As long as
you never write `mtd19` and never make slot A active (this runbook never touches `BOOTCONFIG`), a
disarmed box always cold-boots the original stock.

## Firmware/anti-rollback caveat

Keep the unit's own signed stock images and do not mix stock images from a different firmware
build or unit.  If this physical board's secure-boot anti-rollback state was ever advanced and a
different build is flashed, SBL/QSEE could reject the image at power-on.  Before starting, watch
the SBL/QSEE serial output on the first power-on for any `… authentication failed` / rollback
rejection; if you see it, stop and treat it as a fuse/secure-boot issue, not a flash problem.

---

### One-line summary

Flash OpenWrt only to **slot A (`mtd18`, mainline label `rootfs`, stock label `rootfs_1`)**;
stock stays on **slot B (`mtd19`, stock label `rootfs`, mainline label `rootfs_1`)** and is never
written. Use `kit/owrt_mem.slotA.dtb` and install with `stock/install.sh /tmp A`; select by MTD
number, never by the `rootfs` label alone; QSEE hand-off, `idu_tool`, `desc_blob`, `idu_guard` and
the rest of the flow are unchanged; talk to the unit at `root@<unit-ip>`.
