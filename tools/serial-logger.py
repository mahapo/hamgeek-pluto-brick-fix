#!/usr/bin/env python3
"""
Robust multi-channel serial logger for the LibreSDR / Pluto+ Rev.5 FTDI Debug port.

Why this exists:
  - The board's Debug (FT2232/FT4232) port exposes several serial nodes
    (DebugChannel0..3 on macOS); the Zynq console is channel 2.
  - The USB re-enumerates every time the board is power-cycled, which kills a
    naive `cat /dev/...`. This logger auto-reopens each port on disconnect.
  - On macOS, `stty <baud>; cat` resets the port to 9600 (you get garbage);
    pyserial opens + sets the baud atomically, which avoids that bug.

Usage:
  pip install pyserial
  python3 serial-logger.py          # logs all 4 channels to ./pych{0..3}.log
  Then power-cycle the board and `tail -f pych2.log` (channel 2 = console).

Adjust DEV_FMT for Linux (e.g. "/dev/ttyUSB%d", console usually ttyUSB2).
"""
import serial, threading, time

DEV_FMT = "/dev/cu.usbserial-DebugChannel%d"   # macOS; Linux: "/dev/ttyUSB%d"
BAUD = 115200
CHANNELS = range(4)

def reader(ch):
    dev = DEV_FMT % ch
    logf = open("pych%d.log" % ch, "ab", buffering=0)
    while True:
        try:
            s = serial.Serial(dev, BAUD, timeout=1, exclusive=False)
        except Exception:
            time.sleep(0.3); continue
        try:
            while True:
                data = s.read(256)
                if data:
                    logf.write(data); logf.flush()
        except Exception:
            try: s.close()
            except Exception: pass
            time.sleep(0.3)

for ch in CHANNELS:
    threading.Thread(target=reader, args=(ch,), daemon=True).start()
while True:
    time.sleep(5)
