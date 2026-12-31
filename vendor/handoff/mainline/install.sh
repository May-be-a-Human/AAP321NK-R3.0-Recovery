#!/bin/sh
# Install the mainline half: an S00 service that bumps /configs/handoff.ack on every boot.
# That counter is how the stock-side hook knows a hand-off landed (see docs/DESIGN.md).
#
# Run ON THE UNIT while MAINLINE OpenWrt is running:
#   scp -O -r mainline root@<unit-ip>:/tmp/
#   ssh root@<unit-ip> 'sh /tmp/mainline/install.sh /tmp'
#
# Release v1.1+ (r0-ee41c9d+) images already bake in S00handoff-ack and install the vendor WiFi
# BDFs automatically at first boot (S09aap321nk-wifi-bdf). On those images this script is
# OPTIONAL and only needed to install/refresh a per-unit identity; no manual wifi-bdf-fix.sh or
# extra reboot is required. On previous builds (pre-v1.1, e.g. r0-106ddcc), run this script to
# install the ack service, then run tools/wifi-bdf-fix.sh on mainline and reboot for the BDFs.
#
# This half does not flash or write mtd18/mtd19 (or any rootfs slot). It installs the ack
# service into the mainline overlay, locates the uniquely named "cfg" partition (mtd15) only
# to read the ack counter, and optionally installs the per-unit ODCPE identity.
set -u
SRC=${1:-/tmp}
if [ "$(uname -m)" != "aarch64" ]; then
	echo "error: run this on mainline OpenWrt (aarch64), not on stock or another system" >&2
	exit 1
fi

cp -f "$SRC/mainline/handoff-ack" /etc/init.d/handoff-ack || exit 1
chmod +x /etc/init.d/handoff-ack
ln -sf ../init.d/handoff-ack /etc/rc.d/S00handoff-ack

sh -n /etc/init.d/handoff-ack && echo "syntax ok"
echo "installed:"
ls -l /etc/init.d/handoff-ack /etc/rc.d/S00handoff-ack

echo "== first run =="
/etc/init.d/handoff-ack boot
sleep 1
dmesg | grep -i 'handoff-ack' | tail -2

echo "== counter read-back =="
# "cfg" is the uniquely named mtd15 UBI volume; this does not select or write mtd18/mtd19.
M=$(awk -F'"' '$2=="cfg"{sub("mtd","",$1); sub(":.*","",$1); print $1; exit}' /proc/mtd)
D=$(ubiattach -m "$M" 2>&1 | sed -n 's/.*UBI device number \([0-9]*\).*/\1/p')
if [ -n "$D" ]; then
	sleep 1
	mkdir -p /mnt/cfg
	if mount -t ubifs "ubi${D}:cfg" /mnt/cfg 2>/dev/null || mount -t ubifs "ubi${D}_0" /mnt/cfg 2>/dev/null; then
		echo "  handoff.ack = $(cat /mnt/cfg/handoff.ack 2>/dev/null || echo MISSING)"
		umount /mnt/cfg
	else
		echo "  could not mount the cfg volume"
	fi
	ubidetach -d "$D" 2>/dev/null
else
	echo "  ubiattach -m $M failed"
fi

# == optional: the unit's 5G WAN identity (ODCPE lock + PPPoE) ==
# Images carry no identity on purpose (see identity/odcpe.local.conf.example);
# without this the hand-off still works and the WAN simply stays on dhcp.
if [ -f "$SRC/identity/odcpe.conf" ]; then
	cp -f "$SRC/identity/odcpe.conf" /etc/odcpe/odcpe.local.conf || exit 1
	chmod 600 /etc/odcpe/odcpe.local.conf
	echo "identity installed: /etc/odcpe/odcpe.local.conf"
	if [ -x /etc/init.d/odcpe-wan ]; then
		/etc/init.d/odcpe-wan enable
		/etc/init.d/odcpe-wan start
		sleep 2
		logread -e odcpe-wan 2>/dev/null | tail -3
		echo "  (to also survive a target-slot reflash, copy the same file to /mnt/cfg/odcpe.conf)"
	fi
else
	echo "no identity/odcpe.conf in $SRC - the 5G WAN stays unconfigured (see INSTALL.md)"
fi

sync
echo
echo "mainline half installed.  Back in stock: rm /configs/handoff.off to arm the hand-off."
echo "Release v1.1+ (r0-ee41c9d+): baked-in S00handoff-ack and automatic S09 WiFi BDF install;"
echo "  verify only (see README: First-boot WiFi and handoff ack: two methods)."
echo "Previous builds (pre-v1.1): enable both radios if disabled, run tools/wifi-bdf-fix.sh"
echo "  on this unit, then reboot (see docs/WIFI-POWER-FIX.md)."
