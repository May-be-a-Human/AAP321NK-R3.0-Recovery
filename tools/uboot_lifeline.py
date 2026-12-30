#!/usr/bin/env python3
"""AAP321NK U-Boot prompt watcher + auto-lifeline (default 115200 8N1).

Adapted from the field-verified recovery helper. Behaviour is unchanged except
that the serial port, baud, runtime and log/command paths are configurable.

- Cues the operator when to glitch NAND pin 2 (DO) -> GND:
    RED    at "U-Boot 2016.01"
    ORANGE at "Saving Environment to NAND" (hold through the NAND writes)
    GREEN  at "IPQ5018#"
- As soon as IPQ5018# appears, sends `printenv` and keeps the prompt alive by
  sending `setenv bootdelay 1` (RAM-only) while the prompt is idle. A bare CR is
  intentionally never used: on this Nokia U-Boot it can repeat the last command.
- Optional command injection: edit the command file (default:
  work/uboot_cmd.txt). Every non-empty line in the file is sent 0.3 s apart.
  Put ONLY ONE command/step in the file, wait for the prompt to return, then
  edit it again for the next step.

This script never issues NAND writes by itself; it only types what is in the
command file. Never put `saveenv` in that file.

Requires: pyserial, tkinter (desktop Python). Windows is the tested platform.
"""
from __future__ import annotations

import argparse
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

try:
    import serial
except Exception as exc:  # pragma: no cover - dependency check
    print("pyserial missing:", exc)
    sys.exit(1)

try:
    import winsound
except Exception:  # non-Windows
    winsound = None

DEFAULT_PORT = os.environ.get("AAP321NK_PORT")  # no port is hardcoded; use --port or the env var
DEFAULT_BAUD = 115200
BASE = Path(__file__).resolve().parent

# Set from CLI arguments in main().
PORT = DEFAULT_PORT or ""
BAUD = DEFAULT_BAUD
RUNTIME = 1800.0
ASSUME_PROMPT = False
LOG = str(BASE.parent / "work" / "logs" / "uboot-lifeline.log")
CAPTURE = str(BASE.parent / "work" / "logs" / "uboot-capture.log")
CMD_FILE = str(BASE.parent / "work" / "uboot_cmd.txt")

PROMPT = "IPQ5018#"
KEEPALIVE_CMD = b"setenv bootdelay 1\r"

q: "queue.Queue[tuple[str, object]]" = queue.Queue()
stop = threading.Event()
ser = None
state = {
    "buf": "",          # rolling decoded tail
    "line": "",         # current partial line
    "prompt_seen": False,
    "caught_at": 0.0,
    "last_send": 0.0,
    "last_banner": 0.0,
    "last_saving": 0.0,
    "boots": 0,
    "start": time.time(),
    "exit_at": None,
    "cmd_mtime": 0.0,
    "capture": False,
    "last_prompt_cr": 0.0,
    "busy": False,
    "probing": False,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AAP321NK U-Boot lifeline: cue NAND glitch, catch IPQ5018#, inject one step at a time"
    )
    parser.add_argument(
        "--port",
        default=DEFAULT_PORT,
        help="serial port, e.g. COM7 or /dev/ttyUSB0 (required; or set env AAP321NK_PORT)",
    )
    parser.add_argument("--baud", type=int, default=DEFAULT_BAUD, help="serial baud (default: 115200)")
    parser.add_argument(
        "--runtime",
        type=float,
        default=1800.0,
        help="auto-exit after this many seconds (default: 1800)",
    )
    parser.add_argument(
        "--log-dir",
        default=str(BASE.parent / "work" / "logs"),
        help="directory for uboot-lifeline.log and uboot-capture.log (default: work/logs)",
    )
    parser.add_argument(
        "--cmd-file",
        default=str(BASE.parent / "work" / "uboot_cmd.txt"),
        help="file watched for the next command step (default: work/uboot_cmd.txt)",
    )
    parser.add_argument(
        "--assume-prompt",
        action="store_true",
        help="probe an already-live IPQ5018# prompt with printenv immediately",
    )
    args = parser.parse_args()
    if not args.port:
        parser.error("--port is required (or set the AAP321NK_PORT environment variable)")
    return args


def reader() -> None:
    global ser
    try:
        ser = serial.Serial(PORT, BAUD, timeout=0.05)
    except Exception as exc:
        q.put(("error", f"cannot open {PORT}: {exc}"))
        return
    q.put(("open", "opened"))
    while not stop.is_set():
        try:
            data = ser.read(4096)
        except Exception as exc:
            q.put(("error", f"read: {exc}"))
            break
        if data:
            q.put(("data", data))


def beep(pattern) -> None:
    if not winsound:
        return

    def run() -> None:
        try:
            for freq, ms, gap in pattern:
                winsound.Beep(freq, ms)
                time.sleep(gap)
        except Exception:
            pass

    threading.Thread(target=run, daemon=True).start()


BANNER_BEEP = [(1500, 110, 0.04)] * 4
SAVING_BEEP = [(900, 200, 0.07), (1400, 200, 0.07), (900, 200, 0.07), (1400, 200, 0.07)]
SUCCESS_BEEP = [(2000, 220, 0.04), (2600, 800, 0.04)]


def serial_send(data: bytes, label: str | None) -> None:
    global ser
    try:
        ser.write(data)
        ser.flush()
    except Exception as exc:
        print(f"[{time.strftime('%H:%M:%S')}] send failed ({label}): {exc}", flush=True)
        return
    state["last_send"] = time.time()
    if label:
        print(f"[{time.strftime('%H:%M:%S')}] SENT {label!r}: {data!r}", flush=True)


def main() -> None:
    global PORT, BAUD, RUNTIME, ASSUME_PROMPT, LOG, CAPTURE, CMD_FILE
    args = parse_args()
    PORT = args.port
    BAUD = args.baud
    RUNTIME = args.runtime
    ASSUME_PROMPT = args.assume_prompt

    log_dir = Path(args.log_dir).expanduser().resolve()
    log_dir.mkdir(parents=True, exist_ok=True)
    LOG = str(log_dir / "uboot-lifeline.log")
    CAPTURE = str(log_dir / "uboot-capture.log")
    cmd_path = Path(args.cmd_file).expanduser().resolve()
    cmd_path.parent.mkdir(parents=True, exist_ok=True)
    CMD_FILE = str(cmd_path)
    state["cmd_mtime"] = os.path.getmtime(CMD_FILE) if os.path.exists(CMD_FILE) else 0.0
    state["start"] = time.time()

    logf = open(LOG, "w", encoding="utf-8", errors="replace", newline="\n")
    capf = open(CAPTURE, "w", encoding="utf-8", errors="replace", newline="\n")
    logf.write(f"# lifeline start {time.strftime('%Y-%m-%d %H:%M:%S')} port={PORT} baud={BAUD}\n")
    logf.flush()

    root = tk.Tk()
    root.title(f"AAP321NK U-Boot lifeline - {PORT} ({BAUD})")
    root.geometry("860x300+80+80")
    root.configure(bg="#101010")
    root.attributes("-topmost", True)

    big = tk.Label(
        root,
        text="Waiting for next boot ...",
        font=("Segoe UI", 23, "bold"),
        fg="#bbbbbb",
        bg="#101010",
        justify="center",
        wraplength=820,
    )
    big.pack(expand=True, fill="both", padx=16, pady=(18, 6))
    small = tk.Label(
        root,
        text="Do not touch the NAND until the window turns RED or ORANGE.",
        font=("Segoe UI", 11),
        fg="#888888",
        bg="#101010",
        justify="center",
        wraplength=820,
    )
    small.pack(fill="x", padx=16, pady=(0, 14))

    def set_mode(text: str, fg: str, bg: str, small_text: str | None = None) -> None:
        big.config(text=text, fg=fg, bg=bg)
        root.configure(bg=bg)
        small.config(bg=bg, fg="#eeeeee" if bg != "#101010" else "#888888")
        if small_text is not None:
            small.config(text=small_text)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()

    def process_text(txt: str) -> None:
        """Handle one decoded chunk (already CR-stripped)."""
        now = time.time()
        logf.write(txt)
        logf.flush()
        if state["capture"]:
            capf.write(txt)
            capf.flush()

        tail = (state["buf"] + txt)[-2000:]
        state["buf"] = tail

        # Cues
        if re.search(r"U-Boot 2016\.01", tail) and now - state["last_banner"] > 2.0:
            state["last_banner"] = now
            state["boots"] += 1
            if not state["prompt_seen"]:
                set_mode(
                    "SHORT PIN 2 (DO) -> GND NOW!\n(U-Boot 2016.01 banner)",
                    "#ffffff",
                    "#a00000",
                    "Brief short (~1 s). Then watch for ORANGE at 'Saving Environment to NAND'.",
                )
                beep(BANNER_BEEP)
                print(f"[{time.strftime('%H:%M:%S')}] BANNER cue #{state['boots']}", flush=True)

        if "Saving Environment to NAND" in tail and now - state["last_saving"] > 2.0:
            state["last_saving"] = now
            if not state["prompt_seen"]:
                set_mode(
                    "SHORT PIN 2 (DO) -> GND NOW!\n(Saving Environment to NAND)",
                    "#111111",
                    "#ff8c00",
                    "Hold pin 2->GND through the Erasing/Writing NAND lines (~3-5 s) until GREEN prompt.",
                )
                beep(SAVING_BEEP)
                print(f"[{time.strftime('%H:%M:%S')}] SAVING-ENV cue (hold short)", flush=True)

        if PROMPT in tail and not state["prompt_seen"]:
            state["prompt_seen"] = True
            state["caught_at"] = now
            state["capture"] = True
            set_mode(
                "SUCCESS - IPQ5018# PROMPT CAUGHT!\nSTOP SHORTING. DO NOT POWER OFF.",
                "#002b00",
                "#39d353",
                "Leave the router powered. The script is typing printenv and keeping the prompt alive.",
            )
            beep(SUCCESS_BEEP)
            logf.write("\n# PROMPT CAUGHT\n")
            logf.flush()
            print(f"[{time.strftime('%H:%M:%S')}] SUCCESS: IPQ5018# seen", flush=True)
            if not state["probing"]:
                def kick() -> None:
                    time.sleep(0.15)
                    serial_send(b"printenv\r", "printenv")

                threading.Thread(target=kick, daemon=True).start()
            state["probing"] = False

        # Timeout detection (prompt lost after being caught)
        if state["prompt_seen"] and "Timeout waiting for command" in tail:
            state["prompt_seen"] = False
            state["capture"] = False
            set_mode(
                "PROMPT TIMED OUT - waiting for next boot ...",
                "#ffd866",
                "#101010",
                "The script will try to catch the prompt again on the next boot.",
            )
            print(f"[{time.strftime('%H:%M:%S')}] prompt timeout detected", flush=True)

    def prompt_at_end() -> bool:
        tail = state["buf"].rstrip()
        return tail.endswith(PROMPT) or tail.endswith(PROMPT + " ")

    def poll() -> None:
        try:
            while True:
                kind, payload = q.get_nowait()
                if kind == "open":
                    if ASSUME_PROMPT:
                        state["probing"] = True
                        state["capture"] = True

                        def probe() -> None:
                            time.sleep(0.15)
                            serial_send(b"printenv\r", "probe printenv")

                        threading.Thread(target=probe, daemon=True).start()
                    else:
                        small.config(text=f"{PORT} open. Do not touch the NAND until RED or ORANGE.")
                elif kind == "error":
                    big.config(text=str(payload), fg="#ff5555", bg="#101010")
                    print(payload, flush=True)
                elif kind == "data":
                    txt = bytes(payload).decode("utf-8", "replace").replace("\r", "")
                    process_text(txt)
        except queue.Empty:
            pass

        now = time.time()

        # Command-file injection (only when prompt is caught and not busy).
        if state["prompt_seen"] and os.path.exists(CMD_FILE):
            try:
                mtime = os.path.getmtime(CMD_FILE)
                if mtime != state["cmd_mtime"] and not state["busy"]:
                    # Debounce: wait until the file mtime is at least 0.15 s old.
                    if now - mtime >= 0.15:
                        state["cmd_mtime"] = mtime
                        with open(CMD_FILE, "r", encoding="utf-8", errors="replace") as fh:
                            content = fh.read()
                        cmds = [line.strip() for line in content.splitlines() if line.strip()]
                        if cmds:
                            state["capture"] = True
                            state["busy"] = True

                            def send_cmds(commands: list[str]) -> None:
                                try:
                                    for command in commands:
                                        serial_send((command + "\r").encode("utf-8"), command)
                                        time.sleep(0.30)
                                finally:
                                    time.sleep(0.10)
                                    state["busy"] = False

                            threading.Thread(target=send_cmds, args=(cmds,), daemon=True).start()
            except Exception as exc:
                print(f"cmd file error: {exc}", flush=True)

        # Keep the prompt alive. A bare CR can re-run the previous command on
        # this Nokia U-Boot, so use a harmless RAM-only setenv instead.
        if state["prompt_seen"] and not state["busy"] and prompt_at_end():
            if now - state["last_send"] > 1.2:
                serial_send(KEEPALIVE_CMD, None)
                state["last_prompt_cr"] = now

        # Auto-exit
        if state["exit_at"] is None and now - state["start"] > RUNTIME:
            state["exit_at"] = now + 1.0
        if state["exit_at"] is not None and now >= state["exit_at"]:
            print(f"[{time.strftime('%H:%M:%S')}] lifeline exit", flush=True)
            stop.set()
            try:
                root.destroy()
            except Exception:
                pass
            return
        root.after(30, poll)

    root.after(30, poll)
    root.mainloop()
    stop.set()
    logf.close()
    capf.close()
    try:
        if ser:
            ser.close()
    except Exception:
        pass
    print(f"logs: {LOG} , {CAPTURE}", flush=True)


if __name__ == "__main__":
    main()
