# INSTALL — AAP321NK cold-boot hand-off

Two halves, both idempotent: the **stock half** (hook + kit) and the **mainline half** (the ack
writer).  The installer leaves the hand-off *disarmed*; you arm it at the end.

Throughout, `UNIT=root@<unit-ip>` is the unit's stock (or mainline) SSH endpoint — substitute the
address your unit actually uses.  The stock address and the mainline address may be different,
and addresses are not unique across Airtel units; never assume a default.  Stock root access is
provisioned with a per-unit `ROOTKEEP_PW`; mainline root access comes from your OpenWrt image or
overlay.  No default passwords are shipped in this repo.

> **`AAP321NK_R_3.0` layout — fixed for this repo:**
>
> - 🟧 **`mtd19` = Stock OS** (Nokia/Airtel/OpenWrt SNAPSHOT 19.x, active slot B). **Never write
>   this partition.**
> - 🟦 **`mtd18` = mainline OpenWrt** (slot A). Flash the matching factory image here first.
> - Use **`SLOT=A`** and **`kit/owrt_mem.slotA.dtb`** (`ubi.mtd=rootfs`). This repo targets only
>   this layout.
>
> **Label trap:** stock's `/proc/mtd` labels the *active* slot `rootfs`, so while stock is running
> it shows `mtd18 rootfs_1` / `mtd19 rootfs`; the mainline DTB always labels `mtd18 rootfs` /
> `mtd19 rootfs_1`. Select by **MTD number**, never by the `rootfs` / `rootfs_1` label alone:
>
> ```sh
> ssh "$UNIT" 'grep -E "mtd(18|19):" /proc/mtd'
> # while stock is running, expect: mtd18 ... "rootfs_1"   mtd19 ... "rootfs"
> # any other result: STOP — do not flash or install anything.
> ```
>
> The full flash procedure for `mtd18` is in
> **[docs/INSTALL-slotA.md §1](docs/INSTALL-slotA.md#1--flash-openwrt-into-slot-a-mtd18-only)**.
> Flash `mtd18` only; never flash `mtd19`, and never flash from mainline `sysupgrade`.

---

## Phase 0 — prerequisites

**On the unit**

| need | check |
|---|---|
| AAP321NK (Nokia, IPQ5018) with stock firmware intact | `uname -r` → `5.4.213`, `uname -m` → `armv7l` |
| root shell on stock | `ssh "$UNIT" 'id'` → `uid=0`; if not, install [`stock/rootkeep.sh`](stock/rootkeep.sh) first (see below) |
| our arm64 OpenWrt already flashed in **`mtd18` (slot A)** | `ubiattach -m 18; ubinfo /dev/ubiN -a` → volumes `kernel`, `rootfs`, `rootfs_data` |

The kit only *boots* OpenWrt; it does not flash it.  Flash the matching factory image into
**`mtd18` (slot A)** first, following **[docs/INSTALL-slotA.md §1](docs/INSTALL-slotA.md#1--flash-openwrt-into-slot-a-mtd18-only)**.
Never write `mtd19` (Stock OS) or any other partition.

**On the host**

```sh
python3 --version            # tools/extract-kernel.py
dtc --version                # fdtget/fdtput for tools/make-dtb.sh (device-tree-compiler)
```

**Power cycling.**  A cold power cycle is the test.  A USB/relay-switched socket is ideal; a
mains switch works the same.  Use your own relay control credentials — do not put them in git.

⚠️ **Addresses are not unique.**  Several Airtel units share default management ranges and the
home LAN may route you to the wrong one — always confirm you are on the unit's own link (compare
the neighbour table/MAC against the unit you intend to touch) before flashing or installing.

**Provisioning stock root manually** (only if `stock/install.sh` has not run yet): copy
`stock/rootkeep.sh` to `/configs/rootkeep.sh`, write the per-unit password to
`/configs/rootkeep.pw` with mode 0600 (never in git), and run the keeper once; or let
`stock/install.sh` do it in phase 2.  The keeper re-applies the password and SSH rules every
minute because the stock boot regenerates `/tmp/shadow`.

---

## Phase 1 — artifacts

The kernel Image is **not** shipped: extract it from **`mtd18` (slot A)** — the slot holding
mainline OpenWrt (or take the matching arm64 Image from your OpenWrt build).

```sh
# 1. dump mtd18's (slot A) kernel volume (works from stock or mainline; reuses an existing attach)
ssh "$UNIT" 'M=18; D=$(ubiattach -m $M 2>&1 | sed -n "s/.*UBI device number \([0-9]*\).*/\1/p"); \
  [ -n "$D" ] || for u in /sys/class/ubi/ubi[0-9]*; do [ -r "$u/mtd_num" ] && \
    [ "$(cat $u/mtd_num)" = "$M" ] && D=${u##*/ubi}; done; \
  echo "volumes on ubi$D:"; \
  V=""; for v in /sys/class/ubi/ubi${D}_*; do [ -r "$v/name" ] && [ "$(cat "$v/name")" = kernel ] && V=${v##*_}; done; \
  ls /sys/class/ubi/ubi${D}_*/name | while read v; do echo "  $v -> $(cat $v)"; done; \
  [ -n "$V" ] || { echo "no kernel volume on ubi$D"; exit 1; }; \
  dd if=/dev/ubi${D}_${V} of=/tmp/target_kvol.bin bs=4096 2>/dev/null; ls -l /tmp/target_kvol.bin'
scp -O "$UNIT":/tmp/target_kvol.bin /tmp/

# 2. pull the arm64 Image out of the FIT
python3 tools/extract-kernel.py /tmp/target_kvol.bin kit/owrt_Image

# 3. sanity check the shipped kit against the shipped hashes
md5sum -c MANIFEST.md5
```

`kit/owrt_Image` is gitignored; its hash depends on the OpenWrt build and on the slot you
extracted it from, so it is intentionally not listed in `MANIFEST.md5`.

---

## Phase 2 — stock half, and a test fire

```sh
# ssh does not forward local environment variables by default.  Read the per-unit stock
# password locally (no echo) and pass it to the remote installer on stdin, so it is neither
# committed nor visible in the remote process list:
SLOT=A    # AAP321NK_R_3.0: OpenWrt is in slot A / mtd18; never use slot B
read -rs ROOTKEEP_PW && export ROOTKEEP_PW
# (type the per-unit value at the prompt; do not use a default or reuse an old one)

scp -O -r kit payload stock mainline "$UNIT":/tmp/
printf '%s\n' "$ROOTKEEP_PW" | ssh "$UNIT" "IFS= read -r ROOTKEEP_PW; export ROOTKEEP_PW; sh /tmp/stock/install.sh /tmp $SLOT"
unset ROOTKEEP_PW
```

What the installer does:

* copies the kit to `/opt/iduhandoff` (`user_data`, mtd22);
* selects the slot-A DTB (`kit/owrt_mem.slotA.dtb`, `ubi.mtd=rootfs`), checks that it is the
  mainline LED-fixed DTB and that its `ubi.mtd=` token matches slot A, and writes
  `/opt/iduhandoff/slot` as `A`. Any other slot request is rejected;
* installs/refreshes the stock root keeper `/configs/rootkeep.sh`; it reads the per-unit stock
  password from `/configs/rootkeep.pw` (mode 0600, written from `ROOTKEEP_PW`).  If neither
  `ROOTKEEP_PW` nor an existing readable `/configs/rootkeep.pw` is present, the installer stops;
* writes the `/etc/rc.local` launcher, appends the keeper line to `/etc/crontabs/root`, and
  refreshes `/configs/sysupgrade.tgz` atomically (this is what makes `/etc` survive a boot — see
  `docs/DESIGN.md`);
* appends `maxcpus=1` to the U-Boot `bootargs` (recording the original in
  `/configs/bootargs.orig`).  It does **not** add a `ubi.mtd=` token to the stock `bootargs`:
  the active slot is selected by stock's own DTB/loader, and stock's partition labels differ
  from the mainline DTB's;
* leaves the hand-off **disarmed** (`/configs/handoff.off`).

Check the installed selection and state:

```sh
ssh "$UNIT" 'cat /opt/iduhandoff/slot; fw_printenv bootargs; ls /configs/handoff.off && echo DISARMED_OK'
# slot must print A; bootargs should end with " maxcpus=1"
```

Fire it once by hand — this is the whole mechanism, minus rc.local:

```sh
ssh "$UNIT" 'sh /tmp/stock/fire-once.sh'
```

Expect the SSH session to die and, on the serial console:

```
hand-off in 4 s - press Ctrl-C for stock
secondaries already in reset (maxcpus=1) - leaving them alone
online cpus: 0
firing...
[guard] idu_guard start ...
[guard] target Image PA 0x44000000 ...
...
[fire] staged Image -> 0x44000000 ... bytes
[fire] verified Image ... ok
[fire] firing SMC via init_module (...) ...
[    0.000000] Booting Linux on physical CPU 0x0000000000
[    0.000000] Linux version 6.18.52 ... aarch64 ... Machine model: Airtel/Nokia AAP321NK
[    0.0...] CPU1: Booted secondary processor 0x0000000001
[    2....] VFS: Mounted root (squashfs filesystem) ...
[   4...] mount_root: switching to ubifs overlay
```

Then connect to the mainline side (its address/credentials depend on the flashed image; set a
strong root credential before relying on it remotely) and check `uname -m` → `aarch64`.

**If you land back in stock**, the TZ call did not take or `idu_guard` aborted: read the console
and `/configs/handoff.log`, check `[fire]`/`[guard]` lines and `docs/RECOVERY.md`.  Do not proceed
to arming until a manual fire works.

---

## Phase 3 — mainline half (do this in the same mainline session)

The mainline root is a different filesystem, so use the mainline address for `$UNIT` if it
differs from stock. Choose the method matching the flashed
[May-be-a-Human/Nokia-AAP321NK](https://github.com/May-be-a-Human/Nokia-AAP321NK) build.

### Method A — Release v1.1 and later (`r0-ee41c9d`+): automatic, verify only

`/etc/init.d/handoff-ack` (`S00`) is baked into the image and `S09aap321nk-wifi-bdf` installs the
vendor WiFi board files from Stock's read-only `wifi_fw` volume before `ath11k` loads. **No
`mainline/install.sh` and no `tools/wifi-bdf-fix.sh` + reboot are needed.** Verify on mainline:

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
2.4 GHz number alone. `mainline/install.sh` remains optional only for installing/refreshing a
per-unit `identity/odcpe.conf`; it is not required for the ack. Full verification and fallback:
**[README — two methods](README.md#first-boot-wifi-and-handoff-ack-two-methods)**.

### Method B — Previous builds (pre-v1.1, e.g. `r0-106ddcc`): manual

Copy the mainline half again and run its installer if the image does not already provide
`/etc/init.d/handoff-ack` (`S00`):

```sh
scp -O -r mainline "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/mainline/install.sh /tmp'
```

It installs `/etc/init.d/handoff-ack` + `S00` symlink into the persistent overlay, runs it once,
and prints the counter it read back:

```
handoff-ack: bumped to 1
  handoff.ack = 1
```

Each mainline boot bumps `/configs/handoff.ack`; that bump is the only proof the stock hook
accepts.

Previous builds also ship generic upstream WiFi board files that clamp TX power/range. After
first boot into mainline OpenWrt, enable both radios in LuCI or `uci` if disabled, run
`tools/wifi-bdf-fix.sh` on the mainline side, and reboot (required; `wifi reload` is not enough):

```sh
UNIT=root@<unit-ip>                    # mainline OpenWrt address
scp -O tools/wifi-bdf-fix.sh "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/wifi-bdf-fix.sh'  # reads Stock mtd19 wifi_fw only; installs vendor BDFs
ssh "$UNIT" 'reboot'
```

Full manual commands, rollback, and 160 MHz notes: **[docs/WIFI-POWER-FIX.md](docs/WIFI-POWER-FIX.md)**.

---

## Phase 3.5 — the unit's 5G WAN identity (per unit, optional)

The image ships **no** identity: the 5G WAN bring-up (Airtel ODU "ODCPE lock" + PPPoE) needs a
*matched set* — the account's PPPoE credentials plus the IDU SN/MACs that account is bound to —
and that is per-unit data, so it can never live in an image.  Without one, the daemon stays idle
and the WAN keeps its default configuration; the hand-off itself is unaffected.

```sh
cp identity/odcpe.local.conf.example identity/odcpe.conf   # gitignored
$EDITOR identity/odcpe.conf                                # fill in the matched set on your host
```

If you run `mainline/install.sh` (required for the ack on previous builds; optional on Release
v1.1+ for identity only), it copies the identity to `/etc/odcpe/odcpe.local.conf` when it sees
it.  The scripts read the identity from the first of:

| # | path | notes |
|---|---|---|
| 1 | `$ODCPE_IDENTITY_FILE` | if the caller exports it |
| 2 | `/mnt/cfg/odcpe.conf` | the vendor **cfg** UBI volume — survives a rootfs reflash; also visible to stock |
| 3 | `/etc/odcpe/odcpe.local.conf` | mainline's persistent overlay — **wiped by a reflash** |

Put it at `/mnt/cfg/odcpe.conf` for a unit you intend to reflash:

```sh
scp -O identity/odcpe.conf "$UNIT":/tmp/
ssh "$UNIT" 'M=$(awk -F\" "\$2==\"cfg\"{sub(\"mtd\",\"\",\$1);sub(\":.*\",\"\",\$1);print \$1;exit}" /proc/mtd); \
  D=$(ubiattach -m $M 2>&1 | sed -n "s/.*UBI device number \([0-9]*\).*/\1/p"); mkdir -p /mnt/cfg; \
  mount -t ubifs ubi${D}:cfg /mnt/cfg && cp /tmp/odcpe.conf /mnt/cfg/odcpe.conf && chmod 600 /mnt/cfg/odcpe.conf && \
  sync && umount /mnt/cfg && ubidetach -d $D'
```

Then `/etc/init.d/odcpe-wan restart` (it re-applies the WAN config itself if the identity arrived
after first boot).  Log: `logread -e odcpe-wan`.

⚠️ Never commit a filled-in `identity/odcpe.conf`, and never build one into an image or a
`factory.ubi` — a flashed `.ubi` carrying a bench unit's identity puts that unit's account on
someone else's hardware.  Remove `/tmp/odcpe.conf` from the unit after copying.

---

## Phase 4 — arm it and verify a cold cycle

```sh
# back in stock (power cycle without the hook: hand-off is still disarmed)
ssh "$UNIT" 'rm /configs/handoff.off && sync && tail -3 /configs/handoff.log'
```

Now cut the power cold and let it run, hands off.  In stock you should see:

```
[iduhandoff] rc.local RAN
[iduhandoff] /configs visible -> starting keeper
[iduhandoff] running hook
iduhandoff: handing off to mainline in 4s (disarm: touch /configs/handoff.off)
iduhandoff: handing off to mainline arm64 OpenWrt...
```

and then mainline, as in phase 2.  After that boot, `/configs/handoff.log` on the next stock
visit should show the loop closing:

```
OK: last hand-off reached mainline (ack 1 > seen 0) - re-arming
```

Run `sh stock/verify.sh` on either side for a full state dump (flags, slot selection, hashes,
DTB token, log tail).

### Controls

| action | effect |
|---|---|
| any key during the 4 s window | disarms — best effort only: with stock up the vendor's console owner eats the input (works in failsafe/early boot) |
| `touch /configs/handoff.off` (either side) | disarm; later boots stay in stock |
| `rm /configs/handoff.off` | arm again |
| a fire that never reaches mainline | auto-disarm (no reset loop) |

### Uninstall

```sh
sh stock/uninstall.sh            # disarm, drop the launcher, restore bootargs
sh stock/uninstall.sh --purge    # …and delete /opt/iduhandoff
# then, in mainline:
sh mainline/uninstall.sh
```

---

## Troubleshooting

| symptom | cause / fix |
|---|---|
| cold boot lands in stock, `handoff.off` present | it disarmed — read `/configs/handoff.log` for the reason (a fire that never landed, or a pressed key) |
| cold boot lands in stock, no `[iduhandoff]` lines on the console | `/configs/sysupgrade.tgz` missing/corrupt, so `/etc/rc.local` was not restored → re-run `stock/install.sh` |
| hook runs but the box resets ~90 s later, `dmesg` has no `panic` | the TZ hang: fire failed; check staging hashes and that CPU1 was really offline |
| `[fire] VERIFY MISMATCH` / `MISMATCH` in the log | staging clobbered or truncated — re-copy the kit from the host; `idu_guard` should prevent self-clobber, check it is the shipped hash |
| `[guard] not enough free memory` or `[fire] ABORT: … child pages …` | `idu_guard` refused to stage into memory it could not protect; stop other stock load/reboot and retry, do not bypass the guard |
| `dtbchk BAD` / `bootarg token ... != ...` in `stock/verify.sh` | wrong DTB or slot selection — re-run `stock/install.sh /tmp A` (the only valid slot for `AAP321NK_R_3.0`) |
| mainline panics on CPU1 (`bad PC value`) | `maxcpus=1` missing from the stock bootargs (`fw_printenv bootargs`) |
| mainline comes up with one CPU (`cpus: 0`) | something onlined CPU1 in stock before the fire; the hook had to park it, and an AArch32 `CPU_OFF` cannot be revived by AArch64 PSCI.  Leave CPU1 alone in stock |
| mainline: `System is deadlocked on memory` | DTB declares too little RAM — use the shipped `kit/owrt_mem.slotA.dtb` (448 MB), not a rebuilt DTB |
| mainline has no `root=` / drops to a panic | the DTB's `/chosen/bootargs` is wrong — use the shipped slot-A DTB (`ubi.mtd=rootfs`, `mtd18`) |
| accidentally wrote `mtd19` (Stock OS) and the unit bootloops | stop writing flash and follow **[AAP321NK-R3.0-Recovery](https://github.com/May-be-a-Human/AAP321NK-R3.0-Recovery)** |
| `ssh: Connection refused` | you are talking to a different Airtel unit or the address changed between stock and mainline — check the neighbour table/MAC on your own link and the unit's LAN config |
| mainline booted but `/etc` changes vanish | overlay not mounted (`mount \| grep overlay`); the target slot's `rootfs_data` volume must be present |
| mainline: WAN stays unconfigured, `logread -e odcpe-wan` says *no identity configured* | expected on a fresh install — add the unit's identity (phase 3.5); afterwards `/etc/init.d/odcpe-wan restart` |
| mainline: `wan` is pppoe but never dials | no ODU lock: check `wanctrl` has the ODU-side lease (`ifstatus wanctrl`) and that the identity's MACs match the account's ODU |
