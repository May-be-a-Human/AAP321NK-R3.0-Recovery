# Evidence 05 — Wi-Fi vendor BDF installation and TX-power verification

Historical read-only checks on mainline OpenWrt on 2026-12-30 (pre-v1.1 build `r0-c2c86ed`) after running the manual `tools/wifi-bdf-fix.sh` and rebooting. Test-AP SSID, passphrase, `/etc/config/wireless`, and client MACs are intentionally not copied into this repository.

> **Current-image note:** Release v1.1 and later (`r0-ee41c9d`+) install the same vendor BDFs automatically on the first mainline boot via `S09aap321nk-wifi-bdf` (no manual script/reboot). The result below remains the expected verified end state: both vendor `board.bin` files present, both `board-2.bin` absent, and radios at full 30 dBm capability.

## A. Board files in the mainline overlay

```text
$ ssh root@<unit-ip> 'md5sum /lib/firmware/ath11k/IPQ5018/hw1.0/board.bin \
                             /lib/firmware/ath11k/QCN6122/hw1.0/board.bin'
3504453c13ef7391bd0c214d97496609  /lib/firmware/ath11k/IPQ5018/hw1.0/board.bin
f25d8228794fb1466310ee0f53271888  /lib/firmware/ath11k/QCN6122/hw1.0/board.bin

$ ssh root@<unit-ip> 'ls /lib/firmware/ath11k/IPQ5018/hw1.0/board-2.bin \
                             /lib/firmware/ath11k/QCN6122/hw1.0/board-2.bin 2>&1'
ls: /lib/firmware/ath11k/IPQ5018/hw1.0/board-2.bin: No such file or directory
ls: /lib/firmware/ath11k/QCN6122/hw1.0/board-2.bin: No such file or directory
```

| Radio | Firmware | MD5 observed | Source in stock `wifi_fw` |
|---|---|---|---|
| 2.4 GHz | `/lib/firmware/ath11k/IPQ5018/hw1.0/board.bin` | `3504453c13ef7391bd0c214d97496609` | `bdwlan.b24` |
| 5 GHz | `/lib/firmware/ath11k/QCN6122/hw1.0/board.bin` | `f25d8228794fb1466310ee0f53271888` | `qcn6122/bdwlan.b60` |

`board-2.bin` is absent for both radios; ath11k therefore uses the installed `board.bin` files. The script reported `md5 verified` for both copies, and re-checking by hand after reboot gave the same MD5s.

## B. `iwinfo` after reboot

```text
$ ssh root@<unit-ip> 'iwinfo phy0-ap0 info | grep -E "Channel|HT Mode|Tx-Power|Mode"'
         Mode: Master  Channel: 1 (2.412 GHz)  HT Mode: HE20
         Center Channel 1: 1 2: unknown
         Tx-Power: 30 dBm  Link Quality: 70/70
         Type: nl80211  HW Mode(s): 802.11ax/n/g/b
         Channel offset: none

$ ssh root@<unit-ip> 'iwinfo phy1-ap0 info | grep -E "Channel|HT Mode|Tx-Power|Mode"'
         Mode: Master  Channel: 36 (5.180 GHz)  HT Mode: HE80
         Center Channel 1: 42 2: unknown
         Tx-Power: 30 dBm  Link Quality: 70/70
         Type: nl80211  HW Mode(s): 802.11ax/ac/n
         Channel offset: none
```

| Radio / interface | Mode | Channel | Width | TX power |
|---|---|---|---|---|
| 2.4 GHz / `phy0-ap0` | Master (AP) | 1 (2.412 GHz) | HE20 | **30 dBm** |
| 5 GHz / `phy1-ap0` | Master (AP) | 36 (5.180 GHz) | HE80 | **30 dBm** |

For reference, the handoff project's [WIFI-POWER-FIX.md](https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff/blob/3cdfc888460d0922eef3082228e5d64283eeb714/docs/WIFI-POWER-FIX.md) documents the generic-board baseline as **22 dBm on 5 GHz** and **27 dBm on 2.4 GHz**. Both radios on this unit now report 30 dBm.

## C. Board-data errors in dmesg

```text
$ ssh root@<unit-ip> 'dmesg | grep -iE "board-?data|board-?2|board\.bin|failed to.*bdf" | tail -5'
(no output)
```

No board-data / BDF probe errors after the reboot (the earlier field verification likewise showed no board-data errors).

## D. Notes

- The script had already read the vendor files from the stock `wifi_fw` volume on `mtd19` read-only and installed them into the overlay. It did not modify `mtd19`, `mtd18`, or `ART`.
- The unit's initial OpenWrt wireless configuration and test AP are private. Both radios were reported as Master/AP at the time of this check; the actual SSID/key are not part of this evidence.
- A 60-second silent period on a 5 GHz 160 MHz channel starting at ch36 (DFS radar check) and the permanent silence of 160 MHz above ch149 are normal/regulatory behavior, not BDF failure; see [Wi-Fi BDF fix](../06-WIFI-BDF-FIX.md#63-verify-after-reboot).

References: [Wi-Fi BDF fix](../06-WIFI-BDF-FIX.md), [Artifacts and links](../09-ARTIFACTS-AND-LINKS.md).
