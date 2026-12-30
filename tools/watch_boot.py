#!/usr/bin/env python3
"""Read-only AAP321NK boot watcher for NAND-glitch timing.

Shows a topmost popup window:
  - RED    "SHORT PIN 2 -> GND NOW" at the U-Boot 2016.01 banner
  - ORANGE "SHORT PIN 2 -> GND NOW" at "Saving Environment to NAND"
  - GREEN  "SUCCESS: IPQ5018# prompt" when the U-Boot prompt is reached

Also beeps on Windows. Read-only on the serial port; sends NOTHING to the
router. This is an alternative to the first-run cues in uboot_lifeline.py, not
a replacement for it: close this program before opening uboot_lifeline.py on
the same serial port. Never run two serial programs against one port.
"""
from __future__ import annotations

import argparse
import os
import queue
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
RUNTIME = 170.0
LOG = str(BASE.parent / "work" / "logs" / "serial-watch.log")

q: "queue.Queue[tuple[str, object]]" = queue.Queue()
stop = threading.Event()
ser = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only AAP321NK serial watcher for U-Boot glitch cues"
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
        default=170.0,
        help="auto-exit after this many seconds (default: 170)",
    )
    parser.add_argument(
        "--log-dir",
        default=str(BASE.parent / "work" / "logs"),
        help="directory for serial-watch.log (default: work/logs)",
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
    try:
        if ser:
            ser.close()
    except Exception:
        pass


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


BANNER_BEEP = [(1500, 120, 0.05)] * 5
SAVING_BEEP = [(900, 220, 0.08), (1400, 220, 0.08), (900, 220, 0.08), (1400, 220, 0.08)]
SUCCESS_BEEP = [(2000, 250, 0.05), (2500, 700, 0.05)]


def main() -> None:
    global PORT, BAUD, RUNTIME, LOG
    args = parse_args()
    PORT = args.port
    BAUD = args.baud
    RUNTIME = args.runtime
    log_dir = Path(args.log_dir).expanduser().resolve()
    log_dir.mkdir(parents=True, exist_ok=True)
    LOG = str(log_dir / "serial-watch.log")

    logf = open(LOG, "w", encoding="utf-8", errors="replace", newline="\n")
    logf.write(f"# watch start {time.strftime('%Y-%m-%d %H:%M:%S')} port={PORT} baud={BAUD}\n")
    logf.flush()

    root = tk.Tk()
    root.title(f"AAP321NK boot watcher - {PORT} ({BAUD})")
    root.geometry("820x270+80+80")
    root.configure(bg="#101010")
    root.attributes("-topmost", True)

    big = tk.Label(
        root,
        text="Waiting for next boot ...",
        font=("Segoe UI", 24, "bold"),
        fg="#bbbbbb",
        bg="#101010",
        justify="center",
        wraplength=780,
    )
    big.pack(expand=True, fill="both", padx=16, pady=(18, 6))

    small = tk.Label(
        root,
        text="Do not touch the NAND until the window turns RED or ORANGE.",
        font=("Segoe UI", 11),
        fg="#888888",
        bg="#101010",
        justify="center",
        wraplength=780,
    )
    small.pack(fill="x", padx=16, pady=(0, 14))

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()

    state = {
        "buf": "",
        "mode": "waiting",
        "mode_until": 0.0,
        "last_banner": 0.0,
        "last_saving": 0.0,
        "success": False,
        "start": time.time(),
        "exit_at": None,
        "last_data": time.time(),
        "boots": 0,
        "open": False,
    }

    def set_mode(mode: str, text: str, fg: str, bg: str, duration: float) -> None:
        state["mode"] = mode
        state["mode_until"] = time.time() + duration
        big.config(text=text, fg=fg, bg=bg)
        root.configure(bg=bg)
        small.config(bg=bg, fg="#eeeeee" if bg != "#101010" else "#888888")

    def on_data(data: bytes) -> None:
        now = time.time()
        state["last_data"] = now
        txt = data.decode("utf-8", "replace").replace("\r", "")
        logf.write(txt)
        logf.flush()
        buf = (state["buf"] + txt)[-600:]
        state["buf"] = buf
        if state["success"]:
            return
        if "U-Boot 2016.01" in buf and now - state["last_banner"] > 2.0:
            state["last_banner"] = now
            state["boots"] += 1
            set_mode(
                "banner",
                "SHORT PIN 2 (DO) -> GND NOW!\n(U-Boot 2016.01 banner)",
                "#ffffff",
                "#a00000",
                1.9,
            )
            small.config(text="Hold the short briefly, then release. Next cue may follow during NAND env writes.")
            beep(BANNER_BEEP)
            print(f"[{time.strftime('%H:%M:%S')}] BANNER cue #{state['boots']}", flush=True)
        if "Saving Environment to NAND" in buf and now - state["last_saving"] > 2.0:
            state["last_saving"] = now
            set_mode(
                "saving",
                "SHORT PIN 2 (DO) -> GND NOW!\n(Saving Environment to NAND)",
                "#111111",
                "#ff8c00",
                2.2,
            )
            small.config(text="Short pin 2 to GND during the Erasing/Writing NAND block, release after it.")
            beep(SAVING_BEEP)
            print(f"[{time.strftime('%H:%M:%S')}] SAVING-ENV cue", flush=True)
        if "IPQ5018#" in buf:
            state["success"] = True
            state["exit_at"] = now + 15.0
            set_mode(
                "success",
                "SUCCESS - IPQ5018# PROMPT!\nSTOP SHORTING. DO NOT TYPE YET.",
                "#002b00",
                "#39d353",
                9999,
            )
            small.config(text="U-Boot prompt reached. Leave the unit powered; close this watcher before starting the lifeline.")
            beep(SUCCESS_BEEP)
            logf.write("\n# SUCCESS IPQ5018#\n")
            logf.flush()
            print(f"[{time.strftime('%H:%M:%S')}] SUCCESS: IPQ5018# seen", flush=True)
        elif "NOKIA >" in buf and state["mode"] != "success":
            set_mode(
                "missed",
                "NOKIA > prompt (glitch missed)\nWaiting for next boot / power cycle ...",
                "#ffd866",
                "#101010",
                2.0,
            )
            small.config(text="Do not type anything at NOKIA >; power-cycle and try again.")
            print(f"[{time.strftime('%H:%M:%S')}] NOKIA > seen", flush=True)

    def poll() -> None:
        try:
            while True:
                kind, payload = q.get_nowait()
                if kind == "open":
                    state["open"] = True
                    small.config(text=f"{PORT} open. Do not touch the NAND until RED or ORANGE.")
                elif kind == "error":
                    big.config(text=str(payload), fg="#ff5555", bg="#101010")
                    print(payload, flush=True)
                elif kind == "data":
                    on_data(bytes(payload))
        except queue.Empty:
            pass

        now = time.time()
        if state["mode"] != "success" and now >= state["mode_until"]:
            if state["mode"] != "waiting":
                state["mode"] = "waiting"
                big.config(text="Waiting for next boot ...", fg="#bbbbbb", bg="#101010")
                root.configure(bg="#101010")
                small.config(
                    text="Do not touch the NAND until the window turns RED or ORANGE.",
                    bg="#101010",
                    fg="#888888",
                )

        if state["exit_at"] is None and now - state["start"] > RUNTIME:
            state["exit_at"] = now + 1.0

        if state["exit_at"] is not None and now >= state["exit_at"]:
            print(f"[{time.strftime('%H:%M:%S')}] watcher exit (success={state['success']})", flush=True)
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
    print(f"log written: {LOG}", flush=True)


if __name__ == "__main__":
    main()
