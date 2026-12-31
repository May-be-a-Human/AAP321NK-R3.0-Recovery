# Pinned handoff snapshot for offline recovery

This directory is a vendored copy of the public
[`May-be-a-Human/AAP321NK-R3.0-Handoff`](https://github.com/May-be-a-Human/AAP321NK-R3.0-Handoff)
repository at pinned commit **`3cdfc888460d0922eef3082228e5d64283eeb714`** (branch `AAP321NK-R3.0`).
It lets you reinstall or repair the slot-A handoff without network access. It is **not** needed for
the `mtd19` stock restore itself; see [the stock recovery runbook](../../docs/03-STOCK-RECOVERY-RUNBOOK.md).

> **Version note:** the vendored `kit/owrt_Image` is from the historical pre-v1.1 build
> `r0-c2c86ed` (Actions run `52484191854`). That kernel does **not** include the Release v1.1
> automatic first-boot BDF install or baked-in ack writer, so an offline reinstall with this
> snapshot uses the previous-build manual method: `mainline/install.sh`, then
> `tools/wifi-bdf-fix.sh` + reboot. **Release v1.1 and later (`r0-ee41c9d`+)** images install the
> vendor BDFs automatically at first boot (`S09aap321nk-wifi-bdf`) and bake in `S00handoff-ack`;
> for those images the mainline step is verify-only and `mainline/install.sh` is optional (only
> for per-unit identity). See the pinned handoff README's "First-boot WiFi and handoff ack: two
> methods" section.

## Provenance and changes

- The 41 files in the pinned upstream tree were taken from commit
  `3cdfc888460d0922eef3082228e5d64283eeb714` and matched the upstream Git blob IDs.
- `kit/owrt_Image` is the arm64 OpenWrt kernel from Actions run
  [`52484191854`](https://github.com/May-be-a-Human/Nokia-AAP321NK/actions/runs/52484191854),
  artifact `AAP321NK-OpenWRT-v1.1` (`14,837,768` bytes,
  SHA-256 `ebff2a41b1b2b427cff69698f7a0949eba122cf18beedabdf76cc63753d902bc`). Upstream normally
  ignores it because the hash depends on the OpenWrt build; it is included here so the verified
  slot-A handoff can be reinstalled offline. Note: that historical workflow artifact name
  (`AAP321NK-OpenWRT-v1.1`) predates the GitHub Release `v1.1` (`r0-ee41c9d`).
- `kit/owrt_Image` (normally gitignored and absent from upstream Git) was added, `vendor/handoff/.gitignore`
  was edited to allow tracking it, and this `PINNED-UPSTREAM.md` file was added. All other files are
  byte-identical to the pinned upstream tree.
- No per-unit identity or credential file is included. `identity/odcpe.conf` is per-unit and must
  stay private; only `identity/odcpe.local.conf.example` is shipped.
- The exact `kit/owrt_Image` is retained unmodified so its hash still matches the kernel installed on
  the verified unit and the public OpenWrt artifact. Its embedded kernel version banner contains the
  upstream GitHub Actions runner string `runner@runnervmee2he`; that is public CI build metadata, not
  a credential or per-unit identifier.

## Key checksums

| File | MD5 | SHA-256 |
|---|---|---|
| `kit/owrt_mem.slotA.dtb` | `2a24e6293995ad92ec5e603e4a326ea6` | `4cbdadb766d8dddc455e0845cb6c013f608cae42538f3f846b1c44a527c1aaa4` |
| `kit/owrt_mem.dtb` (slot B — wrong for this unit) | `5beeb22c4fa76433116f94cbf91af5cf` | `f417621148997dccac363d84d91c1e140485da4b3a4fa9d34b69765957a682cc` |
| `kit/owrt_Image` | `74fd0a71190b2e4ac1f5af0750a559b6` | `ebff2a41b1b2b427cff69698f7a0949eba122cf18beedabdf76cc63753d902bc` |
| `stock/handoff.sh` | `9dac9d90d46759fa39723b746fdc3b56` | `22ed763b3764ca0bbd2ab8cf7b8a31e801b2832935ebcdf34dcebb5013048b58` |
| `tools/wifi-bdf-fix.sh` | `7be8870010349e7fe9df6681f7c63ca6` | `f519674920803d97bacf14258bde77804d30915eadab1034675853607c605b2f` |

From `vendor/handoff/`, `md5sum -c MANIFEST.md5` verifies the upstream-listed kit files. The
repository-wide [`SHA256SUMS`](../../SHA256SUMS) verifies every vendored file, including
`kit/owrt_Image`.

## Using this snapshot

The commands below match [Handoff verification §5.3](../../docs/05-HANDOFF-VERIFY.md#53-what-if-the-handoff-is-missing-or-broken).
Run them from the repository root. `ROOTKEEP_PW` is the per-unit stock password; supply it over
stdin and never commit it.

```sh
UNIT=root@<unit-ip>

# Stock side: install the handoff kit for active-slot-B / slot-A OpenWrt.
scp -O -r vendor/handoff/kit vendor/handoff/payload vendor/handoff/stock vendor/handoff/mainline "$UNIT":/tmp/
read -rs ROOTKEEP_PW && export ROOTKEEP_PW
printf '%s\n' "$ROOTKEEP_PW" | ssh "$UNIT" 'IFS= read -r ROOTKEEP_PW; export ROOTKEEP_PW; sh /tmp/stock/install.sh /tmp A'
unset ROOTKEEP_PW

# Mainline side: install the handoff-ack service.
# Required for the vendored pre-v1.1 r0-c2c86ed kernel; optional (identity only) on Release v1.1+.
scp -O -r vendor/handoff/mainline "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/mainline/install.sh /tmp'

# Previous-build WiFi BDF fix (also required for the vendored pre-v1.1 kernel):
scp -O vendor/handoff/tools/wifi-bdf-fix.sh "$UNIT":/tmp/
ssh "$UNIT" 'sh /tmp/wifi-bdf-fix.sh'
ssh "$UNIT" 'reboot'
```

Pass slot argument **`A`**. Do not flash `mtd18` from the stock recovery runbook; that step belongs
to the pinned handoff install runbook linked from [§5.3](../../docs/05-HANDOFF-VERIFY.md#53-what-if-the-handoff-is-missing-or-broken).

## What is still intentionally not vendored

The verified raw `mtd19` stock image and its four TFTP chunks are **not** in this repository. The
stock image is raw vendor rootfs data containing embedded security material (keys/certificates and
password hashes) and is per-unit firmware, so it stays private. Generate the chunks into the
gitignored `dist/mtd19-chunks/` directory from your own verified backup:

```sh
python tools/split_mtd19.py check <private-mtd19-backup.bin>
python tools/split_mtd19.py split <private-mtd19-backup.bin> dist/mtd19-chunks
python tools/split_mtd19.py verify dist/mtd19-chunks/rewrite-plan.json
```

Never commit a raw `mtd19` backup, `dist/`, `identity/odcpe.conf`, or per-unit logs and
credentials. See [Artifacts and links §9.1](../../docs/09-ARTIFACTS-AND-LINKS.md#91-stock-image-used-for-the-mtd19-recovery).
