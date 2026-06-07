# Claude Code prompt template — recover a bricked HamGeek Pluto+ Rev.5 / LibreSDR

This whole recovery was done by **[Claude Code](https://claude.com/claude-code)** driving the
Mac's terminal directly — formatting the SD card, downloading firmware, watching the FTDI serial
console, logging into the board, and flashing QSPI — with the human only doing the physical steps
(insert card, plug/unplug cables, power-cycle).

If your board is bricked the same way, open Claude Code **in an empty folder** and paste the prompt
below, filling in the `<...>` parts. Then just do the cable/power steps it asks for.

> ⚠️ Claude Code will run real, sometimes destructive commands (e.g. reformatting a disk). Read what
> it proposes, and make 100% sure any disk it formats is your **SD card**, not your system drive.

---

## The prompt

```
I bricked my HamGeek "Pluto+ Rev.5" SDR (it's LibreSDR hardware: Xilinx Zynq-7020 + AD9363)
after accepting the v0.39 firmware update offered at pluto.local. It is NOT a genuine ADALM-Pluto
and the official ADI firmware is incompatible with it.

Symptoms now:
- <e.g. power/blue LED on, green LED never blinks, doesn't enumerate over USB, pluto.local gone>
- <e.g. holding the DFU button does nothing>

My setup:
- OS: <macOS / Linux / Windows>  (note: macOS has extra FAT-driver / serial / RNDIS gotchas)
- I have a microSD card and reader: <yes / no, size>
- Cables connected: <e.g. one USB-C to the DATA/OTG port, one USB-C to the Debug (FTDI) port>
- <anything else: do you see the FTDI serial port? any LEDs? a "PlutoSDR" drive?>

What I want:
1. Research the exact fix for THIS board (it's the libreSDR/tezuka case, GitHub plutoplus#51).
2. Recover it. Do everything you can yourself from my terminal — don't just hand me instructions.
   Specifically: detect my SD card and serial ports, download the correct firmware, format/write the
   SD card, open and monitor the FTDI serial console, log into the board, and flash QSPI if needed.
3. Only ask me to do the physical things (insert card, swap/plug cables, power-cycle), and tell me
   exactly what LEDs/behaviour to look for each time.
4. Confirm success by reading the boot source and the radio (AD936x) status over serial.
5. After it works, also help me connect from my computer and find the right IP.

Be careful with destructive commands and always show me which disk you're about to format.
```

---

## Why phrasing it this way matters

- **"It's LibreSDR / Z7020, not a genuine Pluto"** stops the assistant from suggesting the official
  ADI firmware (which is what bricked it in the first place).
- **"Do everything you can yourself from my terminal"** is the key line — it makes Claude Code use
  the SD card / serial console directly instead of giving you a wall of manual steps.
- **"Only ask me for physical things + tell me what LEDs to look for"** keeps the loop tight and
  avoids guesswork about whether a step worked.
- **"Show me which disk you're about to format"** is your safety check against wiping the wrong drive.

See `README.md` for the full manual procedure, and `recovery-full-transcript.md` for the complete
real session this template is distilled from.
