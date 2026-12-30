# 9. Artifacts, checksums and verified links

All links and values below were checked on **2026-12-30**. GitHub Actions artifacts are retained for **30 days** by the workflow, so they can expire or be deleted; rebuild from the pinned source if an artifact is gone.

---

## 9.1 Stock image used for the `mtd19` recovery

The full raw stock image is **private per-unit vendor firmware** and is not hosted in this repository or on GitHub. It is a raw vendor rootfs image containing embedded security material (keys/certificates and password hashes), so it stays out of Git. Stage generated chunks only in the gitignored `dist/mtd19-chunks/` directory.

| Field | Verified value |
|---|---|
| Source | Complete raw `mtd19` backup (`mtd19_rootfs_1.bin`) for the recovered `AAP321NK_R_3.0` unit |
| Size | `104,857,600` bytes (`0x06400000`, 100 MiB) |
| SHA-256 | `1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0` |
| CRC32 | `1f6c3502` |
| Vendor identity reported in stock OS | `HJL.L91p01` / HOMEOSVERSION `24.04.00` |
| NAND target | offset `0x0b9c0000`, size `0x06400000` (`mtd19`, stock `rootfs`, mainline `rootfs_1`) |

Baseline chunk split (`4 × 26,214,400` bytes = `4 × 0x01900000`):

| Chunk file | NAND offset | Size | CRC32 | SHA-256 |
|---|---|---:|---|---|
| `mtd19_p1.bin` | `0x0b9c0000` | `0x01900000` | `e676bccc` | `4f7a33ea40e4440e3747d814c8f044a705e02be17c1c71c6fc4db2c743806144` |
| `mtd19_p2.bin` | `0x0d2c0000` | `0x01900000` | `1a2a998d` | `a80d35299e6be8c9829def618a34e233d8ded77910b9eb83e6d658c28d4bd3c9` |
| `mtd19_p3.bin` | `0x0ebc0000` | `0x01900000` | `1a4e3d84` | `131e42d634f68181ef034e10fe43c7a7edb2abbf1ce1c4a5d4768c7644c7b0f4` |
| `mtd19_p4.bin` | `0x104c0000` | `0x01900000` | `fe77069d` | `8e40ee3fea62eb9e17be84e23a940ae8a815a606b24c000a789b9361a60a4373` |

`mtd19_p1.bin || mtd19_p2.bin || mtd19_p3.bin || mtd19_p4.bin` concatenates back to the SHA-256 and CRC32 above. Regenerate chunks locally with `tools/split_mtd19.py` into `dist/mtd19-chunks/`; the raw image and chunk binaries are never committed.

For a different unit/firmware, use **your own** complete 100 MiB raw `mtd19` dump and `split ... --new-image`; the offsets/sizes stay the same but the chunk CRC32s differ. Never flash another unit's stock image or mix chunk files from different splits.

---

## 9.2 Mainline OpenWrt source and build artifacts

**Repository:** <https://github.com/Rohith-Pillalamarri/Nokia-AAP321NK> — default and only documented branch **`AAP321NK`**; verified head on 2026-12-30: `c2c86eda4418d4b40f3689f8357c3afc83293fef`.

**Workflow:** [`.github/workflows/build-aap321nk.yml`](https://github.com/Rohith-Pillalamarri/Nokia-AAP321NK/blob/AAP321NK/.github/workflows/build-aap321nk.yml) — "Build AAP321NK OpenWrt (kmod-tun + Router Basics)".

> Do **not** use the older `Rohith-Pillalamarri/openwrt` or `aap321nk-tun-build` URLs in notes from earlier experiments; they are stale. The current repository is `Nokia-AAP321NK` branch `AAP321NK`.

### Build run used by the verified unit

| Field | Value |
|---|---|
| Actions run | [52484191854](https://github.com/Rohith-Pillalamarri/Nokia-AAP321NK/actions/runs/52484191854) |
| Commit | `c2c86eda4418d4b40f3689f8357c3afc83293fef` |
| Build version | `r0-c2c86ed` (in `targets/version.buildinfo`) |
| Result | completed, **success** (created 2026-12-29, finished 2026-12-29) |
| Artifact | `AAP321NK-OpenWRT-v1.1` (artifact id `18133345766`) |
| Artifact size | `85,848,664` bytes |
| Artifact status on 2026-12-30 | not expired; **expires 2027-01-28 09:36 UTC** (30-day retention) |
| Artifact download location | Artifacts section of [the run page](https://github.com/Rohith-Pillalamarri/Nokia-AAP321NK/actions/runs/52484191854) (`AAP321NK-OpenWRT-v1.1`, id `18133345766`) |
| Artifact API endpoint | <https://api.github.com/repos/Rohith-Pillalamarri/Nokia-AAP321NK/actions/artifacts/18133345766/zip> (requires a GitHub auth token; returns HTTP 401 without one) |

Key file checksums from this run's artifact `SHA256SUMS` / `targets/sha256sums`:

| Artifact path | Size | SHA-256 | Role |
|---|---:|---|---|
| `owrt_Image` | 14,837,768 | `ebff2a41b1b2b427cff69698f7a0949eba122cf18beedabdf76cc63753d902bc` | arm64 kernel extracted from the factory UBI; **matches `/opt/iduhandoff/owrt_Image` installed on the verified unit** |
| `targets/openwrt-qualcommax-ipq50xx-airtel_aap321nk-squashfs-factory.ubi` | 21,364,736 | `8c41116d3424c0262b4685cdbb0fbfd9ee11b08ae681350b6082473a7845faa1` | factory UBI for slot-A (`mtd18`) initial install — **not used by the `mtd19` stock recovery** |
| `targets/openwrt-qualcommax-ipq50xx-airtel_aap321nk-initramfs-uImage.itb` | 20,243,628 | `4f18566c136e500de311c8f05d5ffaa7012fd48cd17d744f231b4da13bbb899a` | initramfs (not used by this recovery) |
| `targets/openwrt-qualcommax-ipq50xx-airtel_aap321nk-squashfs-sysupgrade.bin` | 20,306,186 | `8d3fede01f636d3f42be84718887cd8fd39181d72d37a66d5c25f5d35310f10e` | sysupgrade image (do not use on this layout; see below) |
| `targets/version.buildinfo` | 11 | `257f9b30eafdd82ba1d74eab49031220b615c1a612223c050edd280c0566a0aa` | contains `r0-c2c86ed` |

> The comparisons above were done against a downloaded copy of this artifact (`artifacts-run52484191854`), including recomputing the artifact's own `SHA256SUMS` entries. The installed kernel on the router `/opt/iduhandoff/owrt_Image` has the same SHA-256 `ebff2a41…`.

### Older build run (superseded)

| Field | Value |
|---|---|
| Actions run | [51779605151](https://github.com/Rohith-Pillalamarri/Nokia-AAP321NK/actions/runs/51779605151) |
| Commit | `7c52bdd26c05b4f5a0e9c5997fc2e64bbebe2935` |
| Result | completed, success (2026-12-25) |
| Artifact | `AAP321NK-OpenWRT-v1.1` (artifact id `17848753213`, `77,083,308` bytes) |
| Expiry on 2026-12-30 | not expired; **expires 2027-01-24 12:37 UTC** |
| `owrt_Image` SHA-256 | `d6707cb32cbac6cfab3e357f962e79ca44a907121a9d289d10fab5acbe24d793` |

This older artifact is **not** the kernel installed on the verified unit. Prefer run `52484191854` or a newer build of `Nokia-AAP321NK`.

### How the OpenWrt artifacts are used here

- **Only for context / rebuilding the mainline side.** The `mtd19` stock recovery does not need any OpenWrt artifact.
- The handoff `owrt_Image` comes from extracting the kernel from the factory UBI (`extract-ubi-kernel.py` in the workflow) and is installed into `/opt/iduhandoff/owrt_Image` by the handoff installer. On the verified unit that file matches artifact `owrt_Image`.
- **Never use `sysupgrade` on this layout**, and do not flash the factory UBI from this stock-recovery runbook: slot A (`mtd18`) is out of scope. Follow the handoff repository's [INSTALL-slotA.md](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/docs/INSTALL-slotA.md) for first-time slot-A installs.

If an artifact has expired: fork/clone `Nokia-AAP321NK` at the commit you want, run the workflow (it is public and self-contained), or use a newer successful run. Verify the downloaded artifact's `SHA256SUMS` against the values above only if you need the exact build documented here.

---

## 9.3 Handoff repository and pinned files

**Repository:** <https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff> — branch **`AAP321NK-R3.0`**; verified remote head on 2026-12-30: `379f97e3aee6301b731a2871124ddf1ccc358b21`.

**Offline copy in this repository:** [`vendor/handoff/`](../vendor/handoff/PINNED-UPSTREAM.md) contains the 41 files from that pinned commit plus the verified mainline OpenWrt kernel `kit/owrt_Image`. It is safe to publish (public upstream files, no per-unit identity or credentials) and allows handoff repair without network access. See its [provenance note](../vendor/handoff/PINNED-UPSTREAM.md).

The pinned links below use commit `379f97e3aee6301b731a2871124ddf1ccc358b21` in the URL path after `/blob/`, so they stay stable even if the branch moves.

Key files at that commit (HTTP 200 verified; hashes computed on the fetched bytes, and matched by the vendored copy):

| Path | SHA-256 | MD5 | Notes |
|---|---|---|---|
| `kit/owrt_mem.slotA.dtb` | `4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4` | `2a24e6293995ad92ec5e603e4a326ea6` | **Correct DTB for this active-slot-B unit** (OpenWrt in slot A, `ubi.mtd=rootfs`); matches installed `/opt/iduhandoff/owrt_mem.dtb` |
| `kit/owrt_mem.dtb` | `f417621148997dccac363d84d91c1e140485da4b3a4fa9d34b69765957a682cc` | `5beeb22c4fa76433116f94cbf91af5cf` | Slot-B DTB (`ubi.mtd=rootfs_1`) — **wrong for this unit** |
| `kit/owrt_Image` | `ebff2a41b1b2b427cff69698f7a0949eba122cf18beedabdf76cc63753d902bc` | `74fd0a71190b2e4ac1f5af0750a559b6` | Mainline arm64 kernel from run `52484191854`; vendored in `vendor/handoff/kit/owrt_Image` (not in upstream Git) |
| `tools/wifi-bdf-fix.sh` | `c370f252e22387aa1c9f12c29bb2b02f32def811f6043200913f986ce3b9146c` | `cb24c358dc28d00a76591f36928d4bc3` | Copied unchanged into this repository as `tools/wifi-bdf-fix.sh` |
| `stock/install.sh` | `edf30a9a9a392170caec0d5d853d9809ca75f3d3b874a1647c2e0f8584d23f76` | `0f3b8aca3df1fec23aa109463d7a5565` | Stock-side handoff installer; takes slot argument `A` or `B` |
| `stock/handoff.sh` | `22ed763b3764ca0bbd2ab8cf7b8a31e801b2832935ebcdf34dcebb5013048b58` | `9dac9d90d46759fa39723b746fdc3b56` | Matches installed `/opt/iduhandoff/handoff.sh` |
| `mainline/install.sh` | `c2f1a39d20359cb0119fd1bcdf2b7ca8d5304a6caf8bf9ab22d90b9dbc999161` | `e8e8143107058bbce7800c2da8a03eb8` | Installs the ack service on mainline |

Links to the pinned docs and files:

- [README.md](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/README.md)
- [docs/INSTALL-slotA.md](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/docs/INSTALL-slotA.md) — full slot-A install / reinstall procedure
- [docs/RECOVERY.md](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/docs/RECOVERY.md) — disarm, auto-disarm, broken persistent state, mainline surprises
- [docs/WIFI-POWER-FIX.md](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/docs/WIFI-POWER-FIX.md) — Wi-Fi TX-power background
- [docs/FLASH-MAP.md](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/docs/FLASH-MAP.md)
- [kit/owrt_mem.slotA.dtb](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/kit/owrt_mem.slotA.dtb)
- [tools/wifi-bdf-fix.sh](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/tools/wifi-bdf-fix.sh)
- [stock/install.sh](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/stock/install.sh)
- [mainline/install.sh](https://github.com/Rohith-Pillalamarri/AAP321NK-R3.0-Handoff/blob/379f97e3aee6301b731a2871124ddf1ccc358b21/mainline/install.sh)

The local handoff clone used during the recovery was behind that remote head; do not cite it as the remote head. Use the pinned commit links above.

---

## 9.4 Repository self-check

This repository's own files, including the vendored `vendor/handoff/` snapshot, are listed in [`SHA256SUMS`](../SHA256SUMS). Verify after any change or clone:

```sh
python tools/check_hashes.py
(cd vendor/handoff && md5sum -c MANIFEST.md5)
```

`tools/wifi-bdf-fix.sh` is byte-identical to the vendored/upstream handoff script (SHA-256 `c370f252…`), so its hash in `SHA256SUMS` doubles as the upstream pin.

Next: [Verification evidence](10-EVIDENCE.md).
