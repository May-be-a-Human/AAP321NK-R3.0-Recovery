#!/usr/bin/env python3
"""Minimal read-only TFTP server for stock U-Boot recovery (RFC 1350, octet).

Usage:
    python tools/tftp_serve.py <root_dir> [--bind 0.0.0.0] [--port 69]
                               [--local-ip 169.254.155.203] [--ifindex N]

Serves files by basename from <root_dir> only. Supports the blksize, tsize and
timeout options. WRQ (upload) requests are refused.

Run it on the laptop's wired Ethernet adapter and leave Wi-Fi untouched.
On Windows, if a Tailscale (or other) route covers 169.254.0.0/16, replies may
leave through the wrong adapter. Pass --local-ip and --ifindex to pin them to
the Ethernet interface (IP_UNICAST_IF). Find the Ethernet interface index with:

    Get-NetIPAddress -IPAddress 169.254.155.203 |
        Select-Object InterfaceAlias, InterfaceIndex

Allow inbound UDP 69 for Python on the Private firewall profile if Windows asks.
"""
from __future__ import annotations

import argparse
import os
import socket
import struct
import sys
import threading
import time

RRQ, WRQ, DATA, ACK, ERROR, OACK = 1, 2, 3, 4, 5, 6
DEFAULT_BLOCK = 512
MAX_BLOCK = 1468
TIMEOUT = 2.0
RETRIES = 8


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def recv_from(sock: socket.socket, timeout: float):
    sock.settimeout(timeout)
    try:
        return sock.recvfrom(4096)
    except socket.timeout:
        return None, None


def parse_request(data: bytes):
    if len(data) < 4:
        return None
    opcode = struct.unpack("!H", data[:2])[0]
    if opcode != RRQ:
        return None
    fields = data[2:].split(b"\x00")
    if len(fields) < 3:
        return None
    filename = fields[0].decode("utf-8", "replace")
    mode = fields[1].decode("ascii", "replace")
    opts = {}
    i = 2
    while i + 1 < len(fields):
        key = fields[i].decode("ascii", "replace").lower()
        val = fields[i + 1].decode("ascii", "replace")
        if key:
            opts[key] = val
        i += 2
    return filename, mode, opts


def error_packet(code: int, message: str) -> bytes:
    return struct.pack("!HH", ERROR, code) + message.encode("ascii", "replace") + b"\x00"


def serve_one(root: str, sock: socket.socket, data: bytes, addr, local_ip=None, ifindex=0) -> None:
    if len(data) >= 2 and struct.unpack("!H", data[:2])[0] == WRQ:
        log(f"WRQ from {addr[0]}:{addr[1]} refused (server is read-only)")
        sock.sendto(error_packet(2, "Read-only server"), addr)
        return

    parsed = parse_request(data)
    if not parsed:
        return
    filename, mode, opts = parsed
    name = os.path.basename(filename.replace("\\", "/"))
    log(f"RRQ from {addr[0]}:{addr[1]} for {name!r} mode={mode} opts={opts}")
    if not name or name in (".", "..") or name.startswith("."):
        log("  rejected unsafe/hidden filename")
        sock.sendto(error_packet(1, "File not found"), addr)
        return
    path = os.path.join(root, name)
    if not os.path.isfile(path):
        log(f"  not found: {path}")
        sock.sendto(error_packet(1, "File not found"), addr)
        return
    if mode.lower() != "octet":
        log(f"  unsupported mode {mode!r}")
        sock.sendto(error_packet(4, "Only octet mode is supported"), addr)
        return

    size = os.path.getsize(path)
    blksize = DEFAULT_BLOCK
    reply_opts = []
    if "blksize" in opts:
        try:
            requested = int(opts["blksize"])
            blksize = max(8, min(requested, MAX_BLOCK))
            reply_opts.append(("blksize", str(blksize)))
        except ValueError:
            pass
    if "tsize" in opts:
        reply_opts.append(("tsize", str(size)))
    if "timeout" in opts:
        reply_opts.append(("timeout", opts["timeout"]))

    with open(path, "rb") as fh:
        payload = fh.read()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tsock:
        if ifindex:
            # Windows IP_UNICAST_IF = 31; force replies out the wired Ethernet
            # adapter when another route (e.g. Tailscale) covers 169.254.0.0/16.
            try:
                tsock.setsockopt(socket.IPPROTO_IP, 31, struct.pack("!I", ifindex))
            except OSError as exc:
                log(f"  IP_UNICAST_IF ifindex={ifindex} failed: {exc}")
        try:
            tsock.bind((local_ip if local_ip else "", 0))
        except OSError as exc:
            log(f"  bind to {local_ip!r} failed: {exc}; binding 0.0.0.0")
            tsock.bind(("", 0))

        if reply_opts:
            parts = [struct.pack("!H", OACK)]
            for key, value in reply_opts:
                parts.append(key.encode("ascii") + b"\x00" + value.encode("ascii") + b"\x00")
            oack = b"".join(parts)
            sent = False
            for _ in range(RETRIES):
                tsock.sendto(oack, addr)
                pkt, _peer = recv_from(tsock, TIMEOUT)
                if pkt is None:
                    continue
                if len(pkt) >= 4 and struct.unpack("!H", pkt[:2])[0] == ACK and struct.unpack("!H", pkt[2:4])[0] == 0:
                    sent = True
                    break
                if len(pkt) >= 2 and struct.unpack("!H", pkt[:2])[0] == ERROR:
                    log("  client sent ERROR during option negotiation")
                    return
            if not sent:
                log("  no ACK 0 for OACK; abort")
                return

        total_blocks = (len(payload) + blksize - 1) // blksize
        if total_blocks == 0:
            total_blocks = 1  # send empty file as one zero-length block
        block = 1
        offset = 0
        last_log = 0
        while True:
            chunk = payload[offset:offset + blksize]
            wire_block = block & 0xFFFF
            pkt = struct.pack("!HH", DATA, wire_block) + chunk
            acked = False
            tries = 0
            while not acked:
                tsock.sendto(pkt, addr)
                got, _peer = recv_from(tsock, TIMEOUT)
                if got is None:
                    tries += 1
                    if tries >= RETRIES:
                        log(f"  timeout at block {block}; giving up")
                        return
                    continue
                if len(got) < 4:
                    continue
                op = struct.unpack("!H", got[:2])[0]
                if op == ERROR:
                    log(f"  client ERROR at block {block}")
                    return
                if op != ACK:
                    continue
                ackblock = struct.unpack("!H", got[2:4])[0]
                if ackblock == wire_block:
                    acked = True
                else:
                    tries += 1
                    if tries >= RETRIES:
                        log(f"  too many stale ACKs at block {block}; giving up")
                        return
            offset += len(chunk)
            pct = int(offset * 100 / max(len(payload), 1))
            if pct >= last_log + 10 or len(chunk) < blksize:
                log(
                    f"  {min(offset, len(payload))}/{len(payload)} bytes "
                    f"({min(pct, 100)}%), block {block}"
                )
                last_log = pct
            if len(chunk) < blksize:
                log(f"  done sending {name} ({len(payload)} bytes, {block} blocks)")
                return
            block += 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only TFTP server for U-Boot recovery")
    ap.add_argument("root", help="directory containing the chunks to serve (required)")
    ap.add_argument("--bind", default="0.0.0.0", help="local address to listen on (default: 0.0.0.0)")
    ap.add_argument("--port", type=int, default=69, help="UDP port (default: 69)")
    ap.add_argument("--local-ip", default=None, help="source IP for per-transfer reply sockets")
    ap.add_argument(
        "--ifindex",
        type=int,
        default=0,
        help="Windows interface index for IP_UNICAST_IF (0 = disabled)",
    )
    args = ap.parse_args()

    root = os.path.abspath(os.path.expanduser(args.root))
    if not os.path.isdir(root):
        print(f"root directory not found: {root}", file=sys.stderr)
        return 1
    log(f"serving {root} on UDP {args.bind}:{args.port} local_ip={args.local_ip} ifindex={args.ifindex}")
    log("read-only: serve files by basename only; press Ctrl+C to stop")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((args.bind, args.port))
    except OSError as exc:
        print(f"cannot bind UDP {args.bind}:{args.port}: {exc}", file=sys.stderr)
        return 1
    try:
        while True:
            data, addr = sock.recvfrom(4096)
            threading.Thread(
                target=serve_one,
                args=(root, sock, data, addr, args.local_ip, args.ifindex),
                daemon=True,
            ).start()
    except KeyboardInterrupt:
        log("stopped")
    finally:
        sock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
