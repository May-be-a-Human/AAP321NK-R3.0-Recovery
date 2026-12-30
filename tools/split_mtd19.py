#!/usr/bin/env python3
"""Verify and split a raw AAP321NK_R_3.0 mtd19 stock backup for U-Boot TFTP.

The verified recovery writes four 25 MiB chunks (0x01900000 bytes each) through
stock U-Boot.  This helper never talks to the router and never modifies NAND.
It only hashes/splits a local file, checks a plan, and prints human-readable
U-Boot instructions.

Examples:
    python tools/split_mtd19.py baseline
    python tools/split_mtd19.py check <private-mtd19-backup.bin>
    python tools/split_mtd19.py split <private-mtd19-backup.bin> dist/mtd19-chunks
    python tools/split_mtd19.py verify dist/mtd19-chunks/rewrite-plan.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zlib
from pathlib import Path

IMAGE_SIZE = 104_857_600          # 100 MiB = 0x06400000
CHUNK_SIZE = 26_214_400           # 25 MiB  = 0x01900000
CHUNK_COUNT = 4
NAND_OFFSET = 0x0B9C0000          # mtd19 on the 512 MiB NAND layout
NAND_SIZE = 0x06400000
LOAD_ADDR = 0x44000000            # below fdt_high=0x4A400000
LOAD_LEN_HEX = "0x1900000"        # same value as 0x01900000

KNOWN_IMAGE = {
    "size": IMAGE_SIZE,
    "sha256": "1a421084fbaa033c9600f0eb89d85dff44da3f5733921ce5a461f7952e9138e0",
    "crc32": "1f6c3502",
    "profile": "AAP321NK_R_3.0 / HJL.L91p01 / HOMEOSVERSION 24.04.00",
}

KNOWN_CHUNKS = [
    {
        "index": 1,
        "sha256": "4f7a33ea40e4440e3747d814c8f044a705e02be17c1c71c6fc4db2c743806144",
        "crc32": "e676bccc",
    },
    {
        "index": 2,
        "sha256": "a80d35299e6be8c9829def618a34e233d8ded77910b9eb83e6d658c28d4bd3c9",
        "crc32": "1a2a998d",
    },
    {
        "index": 3,
        "sha256": "131e42d634f68181ef034e10fe43c7a7edb2abbf1ce1c4a5d4768c7644c7b0f4",
        "crc32": "1a4e3d84",
    },
    {
        "index": 4,
        "sha256": "8e40ee3fea62eb9e17be84e23a940ae8a815a606b24c000a789b9361a60a4373",
        "crc32": "fe77069d",
    },
]


def fail(message: str) -> "NoReturn":
    raise SystemExit(f"ERROR: {message}")


def inspect_file(path: Path) -> tuple[int, str, str]:
    """Return (size, sha256, crc32) for a file using streaming reads."""
    if not path.is_file():
        fail(f"file not found: {path}")
    sha = hashlib.sha256()
    crc = 0
    size = 0
    with path.open("rb") as fh:
        while True:
            block = fh.read(1024 * 1024)
            if not block:
                break
            sha.update(block)
            crc = zlib.crc32(block, crc)
            size += len(block)
    return size, sha.hexdigest(), f"{crc & 0xFFFFFFFF:08x}"


def offset_for_index(index: int) -> int:
    return NAND_OFFSET + (index - 1) * CHUNK_SIZE


def baseline_text() -> str:
    lines = [
        f"Verified baseline image: {KNOWN_IMAGE['size']} bytes",
        f"  SHA-256: {KNOWN_IMAGE['sha256']}",
        f"  CRC32:   {KNOWN_IMAGE['crc32']}",
        f"  Profile: {KNOWN_IMAGE['profile']}",
        f"NAND target: offset 0x{NAND_OFFSET:08x}, size 0x{NAND_SIZE:08x}",
        "Chunks:",
    ]
    for item in KNOWN_CHUNKS:
        idx = item["index"]
        lines.append(
            f"  mtd19_p{idx}.bin  off=0x{offset_for_index(idx):08x}  "
            f"size=0x{CHUNK_SIZE:08x}  CRC32={item['crc32']}  "
            f"SHA-256={item['sha256']}"
        )
    return "\n".join(lines)


def render_commands(plan: dict) -> str:
    """Render one-command-per-step human instructions (not an injection file)."""
    parts = [
        "# U-Boot steps for mtd19 stock recovery",
        "",
        "> **Do not paste this whole file into `uboot_cmd.txt` or a serial terminal.**",
        "> Put only one step into `work/uboot_cmd.txt`, wait for `IPQ5018#` to return,",
        "> then proceed to the next step. These commands write only `mtd19` and keep",
        "> the network settings in RAM. Never run `saveenv` or `fw_setenv`.",
        "",
        f"Plan: image SHA-256 `{plan['sha256']}`, CRC32 `{plan['crc32']}`",
        "",
    ]
    step_no = 0

    def add_step(title: str, *commands: str) -> None:
        nonlocal step_no
        parts.append(f"## Step {step_no:02d} - {title}")
        parts.append("")
        parts.append("```text")
        parts.extend(commands)
        parts.append("```")
        parts.append("")
        step_no += 1

    add_step(
        "RAM-only network setup",
        "setenv ethact eth0",
        "setenv ipaddr 169.254.155.20",
        "setenv serverip 169.254.155.203",
        "setenv netmask 255.255.0.0",
    )

    for chunk in plan["chunks"]:
        idx = chunk["index"]
        name = chunk["file"]
        add_step(
            f"Chunk {idx} TFTP to RAM (expect {CHUNK_SIZE} bytes)",
            f"tftpboot 0x{LOAD_ADDR:08x} {name}",
        )
        add_step(
            f"Chunk {idx} RAM CRC32 check - expect {chunk['crc32']}",
            f"crc32 0x{LOAD_ADDR:08x} {LOAD_LEN_HEX}",
        )
        if idx == 1:
            add_step(
                "Erase mtd19 once (100 MiB) - destructive, target must be mtd19 only",
                f"nand erase 0x{NAND_OFFSET:08x} 0x{NAND_SIZE:08x}",
            )
        add_step(
            f"Chunk {idx} NAND write at {chunk['nand_off']} (expect 'bytes written: OK')",
            f"nand write 0x{LOAD_ADDR:08x} {chunk['nand_off']} {LOAD_LEN_HEX}",
        )

    for chunk in plan["chunks"]:
        idx = chunk["index"]
        add_step(
            f"Chunk {idx} read back from NAND (expect 'bytes read: OK')",
            f"nand read 0x{LOAD_ADDR:08x} {chunk['nand_off']} {LOAD_LEN_HEX}",
        )
        add_step(
            f"Chunk {idx} readback CRC32 check - expect {chunk['crc32']}",
            f"crc32 0x{LOAD_ADDR:08x} {LOAD_LEN_HEX}",
        )

    add_step("Reset only after all four readback CRC32 checks match", "reset")
    return "\n".join(parts) + "\n"


def cmd_baseline(_args: argparse.Namespace) -> int:
    print(baseline_text())
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    image = Path(args.image)
    size, sha, crc = inspect_file(image)
    print(f"Image: {image.name}")
    print(f"  Size:    {size} bytes" + (" (expected)" if size == IMAGE_SIZE else " (WRONG; expected 104857600)"))
    print(f"  SHA-256: {sha}")
    print(f"  CRC32:   {crc}")
    if size != IMAGE_SIZE:
        fail("wrong image size; this must be a full 100 MiB raw mtd19 partition dump")
    if sha == KNOWN_IMAGE["sha256"]:
        if crc != KNOWN_IMAGE["crc32"]:
            fail("baseline SHA-256 matched but CRC32 did not; hashing error or corrupted helper")
        print("Baseline: MATCH (field-verified image for the recovery documented in this repo)")
        return 0
    print("Baseline: NO MATCH")
    print("This is not the field-verified backup. Use ONLY your own complete raw mtd19 dump")
    print("from the same active-slot-B unit, then run 'split ... --new-image' to generate")
    print("a plan with your image's checksums. Never mix another unit's/other firmware image.")
    return 2


def cmd_split(args: argparse.Namespace) -> int:
    image = Path(args.image)
    outdir = Path(args.outdir)
    size, sha, crc = inspect_file(image)
    if size != IMAGE_SIZE:
        fail(f"wrong image size {size}; expected {IMAGE_SIZE} bytes")
    is_baseline = sha == KNOWN_IMAGE["sha256"]
    if is_baseline and crc != KNOWN_IMAGE["crc32"]:
        fail("baseline SHA-256 matched but CRC32 did not")
    if not is_baseline and not args.new_image:
        fail(
            "image SHA-256 does not match the field-verified baseline.\n"
            "If (and only if) this is your own complete 104857600-byte raw mtd19 dump "
            "for an AAP321NK_R_3.0 active-slot-B unit, re-run with --new-image to "
            "generate a plan from its checksums.\n"
            "Run 'python tools/split_mtd19.py baseline' to see the verified values."
        )

    outdir.mkdir(parents=True, exist_ok=True)
    chunks = []
    merged_sha = hashlib.sha256()
    merged_crc = 0
    total = 0

    with image.open("rb") as src:
        for index in range(1, CHUNK_COUNT + 1):
            data = src.read(CHUNK_SIZE)
            if len(data) != CHUNK_SIZE:
                fail(f"short read while splitting chunk {index}")
            chunk_sha = hashlib.sha256(data).hexdigest()
            chunk_crc = f"{zlib.crc32(data) & 0xFFFFFFFF:08x}"
            if is_baseline:
                known = KNOWN_CHUNKS[index - 1]
                if chunk_sha != known["sha256"] or chunk_crc != known["crc32"]:
                    fail(f"chunk {index} does not match baseline after image hash matched")
            name = f"mtd19_p{index}.bin"
            (outdir / name).write_bytes(data)
            merged_sha.update(data)
            merged_crc = zlib.crc32(data, merged_crc)
            total += len(data)
            off = offset_for_index(index)
            chunks.append(
                {
                    "file": name,
                    "index": index,
                    "size": len(data),
                    "sha256": chunk_sha,
                    "crc32": chunk_crc,
                    "nand_off": f"0x{off:08x}",
                }
            )
        if src.read(1):
            fail("image has trailing data after four chunks")

    if (
        total != IMAGE_SIZE
        or merged_sha.hexdigest() != sha
        or f"{merged_crc & 0xFFFFFFFF:08x}" != crc
    ):
        fail("split verification failed: concatenated chunks do not reproduce the source image")

    plan = {
        "format": 1,
        "source": image.name,
        "size": size,
        "sha256": sha,
        "crc32": crc,
        "chunk_size": CHUNK_SIZE,
        "nand_offset": NAND_OFFSET,
        "nand_size": NAND_SIZE,
        "load_addr": f"0x{LOAD_ADDR:08x}",
        "baseline_match": is_baseline,
        "chunks": chunks,
    }
    plan_path = outdir / "rewrite-plan.json"
    commands_path = outdir / "uboot-commands.md"
    plan_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8", newline="\n")
    commands_path.write_text(render_commands(plan), encoding="utf-8", newline="\n")

    print(f"Source: {image.name}")
    print(f"  SHA-256: {sha}")
    print(f"  CRC32:   {crc}")
    print(f"  Baseline match: {'YES' if is_baseline else 'NO (new plan generated with --new-image)'}")
    print(f"Wrote {len(chunks)} chunks to {outdir}")
    for chunk in chunks:
        print(f"  {chunk['file']}  off={chunk['nand_off']}  CRC32={chunk['crc32']}  SHA-256={chunk['sha256']}")
    print(f"Plan:     {plan_path}")
    print(f"Commands: {commands_path}  (human checklist; send ONE step at a time)")
    print("All chunks were reconstructed and their concatenation matches the source image.")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    plan_path = Path(args.plan)
    if not plan_path.is_file():
        fail(f"plan not found: {plan_path}")
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fail(f"cannot read plan: {exc}")

    if plan.get("size") != IMAGE_SIZE or plan.get("chunk_size") != CHUNK_SIZE:
        fail("plan size/chunk_size does not match the 100 MiB / 4 x 25 MiB layout")
    if plan.get("nand_offset") != NAND_OFFSET or plan.get("nand_size") != NAND_SIZE:
        fail("plan NAND offset/size does not match mtd19")
    chunks = plan.get("chunks")
    if not isinstance(chunks, list) or len(chunks) != CHUNK_COUNT:
        fail(f"plan must contain exactly {CHUNK_COUNT} chunks")

    merged_sha = hashlib.sha256()
    merged_crc = 0
    total = 0
    for index, chunk in enumerate(chunks, start=1):
        name = chunk.get("file", "")
        if Path(name).name != name or not name:
            fail(f"unsafe chunk filename in plan: {name!r}")
        if chunk.get("index") != index:
            fail(f"chunk {index}: index field is {chunk.get('index')!r}")
        expected_off = f"0x{offset_for_index(index):08x}"
        if chunk.get("nand_off") != expected_off:
            fail(f"chunk {index}: nand_off {chunk.get('nand_off')!r} != {expected_off}")
        path = plan_path.parent / name
        size, sha, crc = inspect_file(path)
        if size != CHUNK_SIZE or chunk.get("size") != size:
            fail(f"{name}: size mismatch (file={size}, plan={chunk.get('size')!r})")
        if sha != chunk.get("sha256"):
            fail(f"{name}: SHA-256 mismatch (file={sha}, plan={chunk.get('sha256')!r})")
        if crc != chunk.get("crc32"):
            fail(f"{name}: CRC32 mismatch (file={crc}, plan={chunk.get('crc32')!r})")
        print(f"[ok] {name}: size={size} CRC32={crc} SHA-256={sha}")
        data = path.read_bytes()
        merged_sha.update(data)
        merged_crc = zlib.crc32(data, merged_crc)
        total += size

    merged_hex = merged_sha.hexdigest()
    merged_crc_hex = f"{merged_crc & 0xFFFFFFFF:08x}"
    if total != plan.get("size"):
        fail("merged size does not match plan size")
    if merged_hex != plan.get("sha256"):
        fail(f"merged SHA-256 mismatch: {merged_hex} != {plan.get('sha256')!r}")
    if merged_crc_hex != plan.get("crc32"):
        fail(f"merged CRC32 mismatch: {merged_crc_hex} != {plan.get('crc32')!r}")
    print(f"[ok] merged image: size={total} CRC32={merged_crc_hex} SHA-256={merged_hex}")
    print(f"[ok] plan verified: {plan_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify/split an AAP321NK_R_3.0 mtd19 stock backup for U-Boot TFTP recovery"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("baseline", help="show the field-verified image/chunk checksums").set_defaults(
        func=cmd_baseline
    )

    p_check = sub.add_parser("check", help="hash one image and compare with the verified baseline")
    p_check.add_argument("image")
    p_check.set_defaults(func=cmd_check)

    p_split = sub.add_parser("split", help="verify an image and write chunks, plan, and U-Boot checklist")
    p_split.add_argument("image")
    p_split.add_argument("outdir", nargs="?", default="dist/mtd19-chunks")
    p_split.add_argument(
        "--new-image",
        action="store_true",
        help="accept a different SHA-256 (use only for your own full raw mtd19 dump) and generate a new plan",
    )
    p_split.set_defaults(func=cmd_split)

    p_verify = sub.add_parser("verify", help="verify chunks in a plan directory against its plan")
    p_verify.add_argument("plan")
    p_verify.set_defaults(func=cmd_verify)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
