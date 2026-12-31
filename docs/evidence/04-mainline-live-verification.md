# Evidence 04 — Mainline OpenWrt live verification after recovery

Read-only SSH checks from the laptop to mainline OpenWrt on 2026-12-30, after the stock slot was restored and the handoff completed. The unit was reachable at `<unit-ip>` (`192.168.1.1` on the verified LAN, the default OpenWrt LAN address); no configuration was changed by these checks. A temporary `known_hosts` file was used because stock and mainline have different SSH host keys.

```text
$ ssh root@<unit-ip> 'uname -srm'
Linux 6.18.52 aarch64

$ ssh root@<unit-ip> 'cat /sys/devices/system/cpu/online'
0-1

$ ssh root@<unit-ip> 'cat /proc/cmdline'
console=ttyMSM0,115200n8 earlycon loglevel=7 ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs rootwait swiotlb=1 coherent_pool=2M root=/dev/ubiblock0_1 swiotlb=1 coherent_pool=2M

$ ssh root@<unit-ip> 'grep -E "mtd(15|18|19|22):" /proc/mtd'
mtd15: 02000000 00020000 "cfg"
mtd18: 06400000 00020000 "rootfs"
mtd19: 06400000 00020000 "rootfs_1"
mtd22: 0aac0000 00020000 "user_data"

$ ssh root@<unit-ip> 'mount | grep -E "overlay|/opt "'
/dev/ubi0_2 on /overlay type ubifs (rw,noatime,assert=read-only,ubi=0,vol=2)
overlayfs:/overlay on / type overlay (rw,noatime,lowerdir=/,upperdir=/overlay/upper,workdir=/overlay/work,xino=off)
/dev/ubi1_0 on /opt type ubifs (rw,relatime,assert=read-only,ubi=1,vol=0)

$ ssh root@<unit-ip> 'cat /opt/iduhandoff/slot'
A

$ ssh root@<unit-ip> 'sha256sum /opt/iduhandoff/owrt_mem.dtb /opt/iduhandoff/handoff.sh /opt/iduhandoff/owrt_Image'
4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4  /opt/iduhandoff/owrt_mem.dtb
22ed763b3764ca0bbd2ab8cf7b8a31e801b2832935ebcdf34dcebb5013048b58  /opt/iduhandoff/handoff.sh
ebff2a41b1b2b427cff69698f7a0949eba122cf18beedabdf76cc63753d902bc  /opt/iduhandoff/owrt_Image

$ ssh root@<unit-ip> 'ls /etc/init.d/handoff-ack >/dev/null 2>&1 && echo handoff-ack-service=present'
handoff-ack-service=present

$ ssh root@<unit-ip> 'for u in /sys/class/ubi/ubi[0-9]*; do [ -r "$u/name" ] && printf "%s=%s\n" "${u##*/}" "$(cat "$u/name")"; done'
ubi0_0=kernel
ubi0_1=rootfs
ubi0_2=rootfs_data
ubi1_0=user_data
```

## Interpretation

| Check | Expected | Observed |
|---|---|---|
| Mainline kernel | Linux 6.18.52 aarch64, build `r0-c2c86ed` | `Linux 6.18.52 aarch64` (build string from serial boot, Evidence 03) |
| CPUs online | `0-1` | `0-1` |
| Root source | slot A `mtd18` via `ubi.mtd=rootfs` and `/dev/ubiblock0_1` | cmdline matches; mainline attached `mtd18` (Evidence 03) |
| Mainline MTD labels | `mtd18 rootfs`, `mtd19 rootfs_1`, `mtd15 cfg`, `mtd22 user_data` | matches |
| Overlay | `/overlay` on UBI volume `rootfs_data` | `/dev/ubi0_2 on /overlay type ubifs` and overlayfs root |
| `/opt` | UBI `user_data`, holding `/opt/iduhandoff` | `/dev/ubi1_0 on /opt type ubifs` |
| Slot marker | `A` | `A` |
| Slot-A DTB | SHA-256 `4cbdadb7…61aaa4` | matches `kit/owrt_mem.slotA.dtb` from handoff commit `379f97e` (historical pin at recovery time; unchanged in the current pinned `3cdfc88` snapshot) |
| Handoff script | SHA-256 `22ed763b…3048b58` | matches `stock/handoff.sh` from handoff commit `379f97e` (historical pin at recovery time; unchanged in the current pinned `3cdfc88` snapshot) |
| Handoff kernel | SHA-256 `ebff2a41…53d902bc` | matches `owrt_Image` from OpenWrt Actions run `52484191854` |
| Handoff ack service | `/etc/init.d/handoff-ack` present | present |
| UBI volumes | kernel, rootfs, rootfs_data, user_data | `ubi0_0=kernel`, `ubi0_1=rootfs`, `ubi0_2=rootfs_data`, `ubi1_0=user_data` |

Note: the on-device `/opt/iduhandoff/owrt_Image` was already present from the earlier working handoff install and matched the run-52484191854 artifact. No handoff reinstall was needed after the `mtd19` restore. Check the DTB hash before trusting a "slot A" claim: the slot-B DTB (`f4176211…`) would be wrong on this unit.

References: [Handoff verification](../05-HANDOFF-VERIFY.md), [Artifacts and links](../09-ARTIFACTS-AND-LINKS.md).
