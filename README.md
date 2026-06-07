# Unbricking a HamGeek Pluto+ Rev.5 / LibreSDR after the v0.39 firmware update

> **TL;DR** — The HamGeek "Pluto+ Rev.5" is **LibreSDR hardware** (Xilinx **Zynq‑7020** + **AD9363**), **not** a genuine ADALM‑Pluto. If you accepted the *"Newer version available online (v0.39)"* prompt at `pluto.local`, you flashed **official Analog Devices firmware built for the genuine Pluto's Z7010**. It overwrites the QSPI bootloader with code that cannot run on the Z7020 → the board is bricked (power LED on, no boot, DFU button does nothing).
>
> **It is fully recoverable and you did not damage the hardware.** You recover by booting the correct community firmware from an SD card, then (optionally) reflashing QSPI so it boots without a card.

This guide is written from a **macOS** recovery (the original author's setup) but calls out the **Linux/Windows** differences. It documents a real, successful recovery end‑to‑end.

Related discussion: <https://github.com/plutoplus/plutoplus/issues/51>

### What's in this repo
| Path | Description |
|---|---|
| `README.md` | This recovery guide. |
| `PROMPT-TEMPLATE.md` | Copy-paste prompt to have **Claude Code** do this recovery for you (this is how it was actually solved). |
| `recovery-full-transcript.md` | Complete, untruncated log of the real recovery session (every command + output) — use it as a worked example / evidence. |
| `tools/serial-logger.py` | Robust multi-channel pyserial logger for the FTDI Debug console (survives the USB re-enumeration on each power-cycle). |
| `docs-ref/` | The seller's "Firmware Guide for Pluto+ Rev.5" (states the LibreSDR basis + v0.39 incompatibility). |

> The community firmware itself is **not** redistributed here — download it from the upstream releases linked below. Personal data in the transcript (paths, MACs, host serial, LAN IP) has been redacted.

### How this was actually solved: Claude Code 🤖
This entire recovery — diagnosing the brick, downloading the right firmware, reformatting and writing the SD card, watching the FTDI serial console, logging into the board, and flashing QSPI — was driven by **[Claude Code](https://claude.com/claude-code)** operating the Mac's terminal directly. The human only did the physical steps (insert card, swap cables, power-cycle).

**If you just want it fixed:** open Claude Code in an empty folder and paste the prompt in **[`PROMPT-TEMPLATE.md`](PROMPT-TEMPLATE.md)**, then follow its physical-step instructions. The manual procedure below is the same thing written out by hand, for people who prefer (or need) to do it themselves.

> ⚠️ An AI agent running terminal commands can do destructive things (e.g. reformat a disk). Read what it proposes and always confirm the disk it formats is your **SD card**, not your system drive.

---

## 0. Is this you?

**Symptoms of the brick:**
- You updated firmware via `pluto.local` → `#framework` → "Download version v0.39".
- Now: power/blue LED is on, but the green LED never blinks; the board never enumerates as `PlutoSDR` over USB; `pluto.local` is gone.
- Holding the **DFU button** does nothing. *(This is expected — DFU lives inside U‑Boot, which is exactly what got overwritten.)*

**Your board (confirm before proceeding):**
- Marked **Rev.5** on the PCB; chips are **Zynq‑7020 (XC7Z020)** + **AD9363**; has a **microSD/TF slot**, **Gigabit Ethernet**, and an on‑board **FTDI USB‑serial/JTAG (Debug)** port. All USB ports are **USB‑C**.
- The seller's own firmware guide states it is **LibreSDR hardware** and is **NOT compatible with official Pluto firmware / v0.39**.

> ⚠️ **Never accept the v0.39 (official ADI) update again.** Only use community LibreSDR/Tezuka firmware.

---

## 1. What you need

**Hardware**
- A **microSD card** (≤ 32 GB; ≤ 16 GB is safest), and a card reader.
- Two **USB‑C cables** (the board ships with them). One goes to the **DATA/OTG** port (power + USB), one to the **Debug** port (serial console — *strongly recommended* for diagnosis).
- *(Optional)* the OTG/cable adapter that came in the box — but **note the OTG‑mode trap in §6**.

**Software / firmware**
- **Tezuka firmware**, the LibreSDR build: download the **`tezuka-libre-*.zip`** asset from
  <https://github.com/F5OEO/tezuka_fw/releases>
  ⚠️ Pick **`tezuka-libre`** (= LibreSDR / Zynq‑7020). **Do NOT** pick `tezuka-plutoplus` (that's the 7010 board) or anything "official".
  - Alternatives that work the same way: `hz12opensource/libresdr`, `day0wl/libresdr-fw`.
- A **serial terminal** at **115200 8N1** (`screen`, `minicom`, PuTTY, …).
- *(macOS only, for QSPI step)* **`mtools`** (`brew install mtools`) — see §5 for why.

The `tezuka-libre` zip contains two folders:
- **`sdimg/`** → goes on the SD card (the bootable image): `BOOT.bin`, `uImage`, `devicetree.dtb`, `uramdisk.image.xz`, `uEnv.txt`, `system_top.bin`, `overclock/`.
- **`flash/`** → QSPI update files used later: `boot.frm`, `pluto.frm` (+ `.dfu` variants).

---

## 2. Connect the serial console (do this first)

The **Debug** port is an FTDI chip exposing the Zynq UART console. Watching it tells you exactly what the board is doing.

- **macOS:** it appears as several `/dev/cu.usbserial-*` nodes (this board names them `DebugChannel0..3`). The **console is the 3rd interface** — on macOS that was **`/dev/cu.usbserial-DebugChannel2`**.
- **Linux:** `/dev/ttyUSB0..3` — console is usually `ttyUSB2`.
- Open it at **115200 8N1**:
  ```sh
  screen /dev/cu.usbserial-DebugChannel2 115200      # macOS
  # screen /dev/ttyUSB2 115200                        # Linux
  ```
  Exit `screen`: `Ctrl‑A` then `k` then `y`.

> 🐞 **macOS serial gotcha (Tahoe / Darwin 25):** macOS resets a serial port to 9600 baud when one process sets the baud and closes it *before* the reader opens it. If you read at "115200" but see **garbage**, that's why. Use a tool that opens the port and sets the baud **atomically** — `screen`, `minicom`, or `pyserial` (`pip install pyserial`) all do this correctly. Plain `stty … ; cat …` does **not**.

> The Zynq **BootROM prints nothing** — serial output only begins once a valid `BOOT.bin` (FSBL) runs. So "blank serial + power LED only" = the BootROM found nothing bootable.

---

## 3. Recover: boot the correct firmware from SD card

The Zynq BootROM loads `BOOT.bin` **directly from the SD card**, completely bypassing the corrupted QSPI. This is the unbrick.

### 3.1 Format the card as **MBR + FAT32**  *(critical)*
A GPT‑partitioned card will **not** boot — the BootROM needs an **MBR/FDisk** partition map with a FAT32 partition.

- **macOS:**
  ```sh
  diskutil list                                  # find your card, e.g. /dev/disk4 — be 100% sure!
  diskutil eraseDisk FAT32 PLUTO MBRFormat /dev/disk4
  ```
- **Linux:** create an **msdos** label with one primary FAT32 partition (e.g. `fdisk`/`parted` → `mklabel msdos`, then `mkfs.vfat -F32`).
- **Windows:** use the Windows format dialog (FAT32) on a card with an MBR partition table.

### 3.2 Copy the boot image to the card root
Copy the **contents of `sdimg/`** (the files themselves — `BOOT.bin`, `uImage`, etc.) to the **root** of the card, *not* the folder.
```sh
cp -R /path/to/tezuka-libre-*/sdimg/. /Volumes/PLUTO/
sync
diskutil eject /dev/disk4                        # macOS
```
> ❌ A card containing only `boot.frm`/`pluto.frm`/`*.dfu` (the QSPI update files) is **not bootable** — those need an already‑running device. The bootable set is the `sdimg/` files above.

### 3.3 Boot it
1. Power the board off (unplug DATA/OTG).
2. Insert the SD card.
3. Keep the **Debug** cable connected and your serial terminal open.
4. Power on (plug in DATA/OTG).
5. On the console you should see:
   ```
   Xilinx First Stage Boot Loader
   ...
   U-Boot ...
   Starting kernel ...
   ...
   Welcome to Tezuka
   libresdr login:
   ```
   Log in: **`root` / `analog`**.

✅ At this point you are **un‑bricked** — the board runs from SD. You can stop here and just **leave the card in** (zero risk), or continue to §5 to restore card‑free booting.

> **LED note:** this firmware drives the green LED with a subtle "heartbeat" trigger, not an obvious blink. Don't judge boot success by the LED — trust the serial console / network.

---

## 4. How boot selection works (important mental model)

This board auto‑selects the boot source **at power‑on only**:
- **SD card inserted → boots from SD** (`UBOOT_MODEBOOT=sdboot`, `/dev/mmcblk0` present).
- **No card → boots from QSPI** (`UBOOT_MODEBOOT=qspiboot`, no `/dev/mmcblk0`).

Consequences:
- To **test card‑free (QSPI) boot you must power‑cycle with the card already removed.** Pulling the card out of a *running* board changes nothing.
- The SD card is your permanent **safety net**: if QSPI ever gets corrupted again, insert the card and it boots from SD.

---

## 5. Optional: reflash QSPI for card‑free booting

This rewrites the **correct** firmware into QSPI so the board boots with no card. **Low risk:** as long as the SD card is present you can always fall back to SD boot, so a failed QSPI write cannot re‑brick you.

You do this **from the running SD system** (booted in §3), over the serial console.

### 5.1 Get `boot.frm` + `pluto.frm` onto the device
The running system mounts the SD card at **`/boot`**, so the simplest path is to put the two files from the firmware's **`flash/`** folder onto the SD card. Power down, move the card to your computer, copy them, move it back, boot again. They then appear at `/boot/boot.frm` and `/boot/pluto.frm`.

> 🐞 **macOS Tahoe FAT write bug:** the new fskit MS‑DOS driver can **fail/half‑complete large writes** (`cp: … fchmod failed`) and even serve verification reads from cache. If your copies don't actually land on the card, write them with **`mtools`** (bypasses the macOS FAT driver):
> ```sh
> diskutil unmount /dev/disk4s1
> MTOOLS_SKIP_CHECK=1 sudo mcopy -o -i /dev/rdisk4s1 boot.frm pluto.frm ::/
> MTOOLS_SKIP_CHECK=1 sudo mdir  -i /dev/rdisk4s1 ::/      # verify they're really there
> diskutil eject /dev/disk4
> ```
> Linux/Windows don't have this bug — a normal copy + safe‑eject is fine.

Verify on the device (over serial):
```sh
ls -la /boot/boot.frm /boot/pluto.frm
md5sum /boot/boot.frm /boot/pluto.frm
```

### 5.2 Understand the `.frm` format (so the flash is safe)
The vendor flasher is `/sbin/update.sh` (normally triggered by the USB mass‑storage "eject"). We replicate its logic by hand. Each `.frm` ends with a **33‑byte ASCII MD5** of everything before it.

- **`pluto.frm`** → partition **`mtd3` (`qspi-linux`)**. Body must contain the magic `ITB PlutoSDR (ADALM-PLUTO)`. After writing, set `fit_size` (hex size of the body) in the U‑Boot env.
- **`boot.frm`** → layout: `[ boot.bin ][ u‑boot‑env 131072 B ][ mtd‑info 1024 B ][ md5 33 B ]`.
  - `boot.bin` → **`mtd0` (`qspi-fsbl-uboot`)**
  - the env blob → **`mtd1` (`qspi-uboot-env`)**
  - **Safety check:** the embedded `mtd‑info` must match the board's own partition table (`head -3 /proc/mtd` with erase size normalized). If they differ, **do not flash** — the image is for a different layout.

### 5.3 Flash — use `flashcp`, **not** `dd` to `mtdblock`
> ⚠️ **Do not** `dd` to `/dev/mtdblockN`. On this board a 29 MB `dd` to `/dev/mtdblock3` **wedged for 7+ minutes in uninterruptible I/O** (couldn't even Ctrl‑C). Use **`flashcp`**, which erases + writes + **verifies** the raw char device with a progress bar (~3 min for `pluto.frm`).

**Validate both files first (no writes):**
```sh
# pluto.frm
F=/boot/pluto.frm
md5=$(tail -c 33 $F); head -c -33 $F > /opt/firmware.frm
[ "$(md5sum /opt/firmware.frm | cut -d' ' -f1)" = "$md5" ] && echo PLUTO_MD5_OK
grep -q "ITB PlutoSDR (ADALM-PLUTO)" /opt/firmware.frm && echo PLUTO_MAGIC_OK
rm -f /opt/firmware.frm

# boot.frm
F=/boot/boot.frm
head -3 /proc/mtd | sed 's/00010000/00001000/g' > /opt/mtd
md5=$(tail -c 33 $F); head -c -33 $F > /opt/bem.bin
tail -c 1024 /opt/bem.bin | head -3 > /opt/mtdinfo.txt
[ "$(md5sum /opt/bem.bin | cut -d' ' -f1)" = "$md5" ] && echo BOOT_MD5_OK
diff -w /opt/mtd /opt/mtdinfo.txt && echo MTD_LAYOUT_MATCH      # MUST print this
rm -f /opt/bem.bin /opt/mtd /opt/mtdinfo.txt
```
Only proceed if you see `PLUTO_MD5_OK`, `PLUTO_MAGIC_OK`, `BOOT_MD5_OK`, **and** `MTD_LAYOUT_MATCH`.

**Flash `pluto.frm` → mtd3 (Linux):**
```sh
F=/boot/pluto.frm
head -c -33 $F > /opt/firmware.frm
FRM_SIZE=$(wc -c < /opt/firmware.frm | xargs printf "%X\n")
flashcp -v /opt/firmware.frm /dev/mtd3
fw_setenv fit_size $FRM_SIZE          # e.g. 1C3AAEE
rm -f /opt/firmware.frm; sync
```

**Flash `boot.frm` → mtd0 + mtd1 (bootloader), then re‑set `fit_size`:**
```sh
F=/boot/boot.frm
head -c -33 $F > /opt/bem.bin
head -c -1024 /opt/bem.bin > /opt/be.bin
tail -c 131072 /opt/be.bin > /opt/uenv.bin     # u-boot env
head -c -131072 /opt/be.bin > /opt/boot.bin    # fsbl + u-boot
flashcp -v /opt/boot.bin /dev/mtd0
flashcp -v /opt/uenv.bin /dev/mtd1             # this resets the env...
fw_setenv fit_size <THE_FRM_SIZE_FROM_ABOVE>   # ...so set fit_size again
rm -f /opt/bem.bin /opt/be.bin /opt/uenv.bin /opt/boot.bin; sync
```

### 5.4 Verify card‑free boot
1. Power off, **remove the SD card**, power on (see §4 — must power‑cycle with no card).
2. On the console you should see U‑Boot say:
   ```
   Copying Linux from QSPI flash to RAM...
   SF: Detected w25q256 ... total 32 MiB
   ... FIT image found ... zynq-pluto-sdr ...
   Welcome to Tezuka
   ```
3. Log in and confirm:
   ```sh
   cat /proc/cmdline        # → UBOOT_MODEBOOT=qspiboot
   ls /dev/mmcblk0          # → No such file or directory  (no card)
   dmesg | grep "AD936x Rev 0 successfully initialized"
   ```

✅ Done — it now boots standalone from flash.

---

## 6. Connect from your computer

The default addresses are **board `192.168.2.1`**, **host `192.168.2.10`**, also reachable as **`libresdr.local`** (mDNS). Login `root` / `analog`.

### The two USB‑C ports & the OTG trap
- Use a **plain USB‑C cable** from the board's **DATA** port to your computer so the board acts as a **USB device** and presents its network gadget + a `PlutoSDR` mass‑storage drive.
- ⚠️ If you use an **OTG adapter/cable**, it grounds the ID/CC pin and forces the board into USB **host** mode — it will "see your computer as a device", the mass‑storage drive and `192.168.2.x` interface will **not** appear. Use a normal cable instead.

### 🐞 macOS: switch USB networking from RNDIS to NCM
macOS does **not** support **RNDIS** (the Pluto default). The mass‑storage drive shows up but **no network interface** appears. Fix it via the drive's `config.txt`:

1. Open `config.txt` on the mounted **`PlutoSDR`** drive and change:
   ```ini
   usb_ethernet_mode = rndis      →      usb_ethernet_mode = ncm
   ```
   (`ncm` is best for macOS; `ecm` also works. Windows/Linux are fine with `rndis`.)
2. **Eject** the `PlutoSDR` drive (this saves the setting).
3. **Power‑cycle the board** (the USB gadget is built at boot).
4. A new interface (e.g. `en8`) appears on the Mac, DHCPs to `192.168.2.10`, and:
   ```sh
   ping 192.168.2.1
   ```
   replies. The web UI (`http://192.168.2.1` or `http://libresdr.local`), SSH (`:22`), and the **IIO daemon (`:30431`)** are all up.

### Use it
- **Browser:** `http://libresdr.local` → SweepFFT, Maia SDR, IQEngine, Dashboard.
- **SDR software** (IIO Oscilloscope, SDR#, MATLAB, GNU Radio): use URI **`ip:192.168.2.1`** (or `ip:libresdr.local`).
- **Ethernet** instead of USB: the RJ45 is DHCP by default — plug it into your router and it'll get a LAN IP (reachable as `libresdr.local`). It has **no IP** if connected directly to a computer without a DHCP server (set static IPs on both ends in that case).

---

## 7. A known‑good result (what success looks like)

From the Tezuka dashboard after recovery:

| Field | Value |
|---|---|
| Model | **LibreSDR Rev.5 (Z7020‑AD9361)** |
| FPGA | maia‑hdl 0.6.1 |
| IIO | libiio 0.26 (backends: local xml ip usb serial) |
| Build | **tezuka‑v0.3.12** |
| Kernel | Linux libresdr **6.12.77** |
| Boot | **qspiboot** |
| USB IP | **192.168.2.1** (host 192.168.2.10) |

---

## 8. Quick reference

| Thing | Value |
|---|---|
| Hardware | LibreSDR: Zynq‑7020 + AD9363 (runs as AD9361/AD9364, 70 MHz–6 GHz) |
| Brick cause | Official ADI **v0.39** firmware (for Z7010 Pluto) |
| Correct firmware | `tezuka-libre` from <https://github.com/F5OEO/tezuka_fw/releases> |
| SD card | **MBR + FAT32**, copy `sdimg/` contents to root |
| Serial console | FT2232 Debug port, **115200 8N1**, channel **2** (`DebugChannel2` / `ttyUSB2`) |
| Login | `root` / `analog` |
| QSPI partitions | mtd0 `qspi-fsbl-uboot` ← `boot.bin`; mtd1 `qspi-uboot-env` ← env; mtd3 `qspi-linux` ← `pluto.frm` |
| QSPI flash tool | **`flashcp -v`** to `/dev/mtdN` (never `dd` to `/dev/mtdblockN`) |
| Boot select | card in → `sdboot`; card out → `qspiboot` (decided at power‑on) |
| Default IPs | board `192.168.2.1`, host `192.168.2.10`, mDNS `libresdr.local` |
| macOS USB net | set `usb_ethernet_mode = ncm` in `config.txt` (RNDIS unsupported) |
| USB OTG trap | use a **plain** USB‑C cable, not an OTG adapter (forces host mode) |

## 9. macOS‑specific gotchas, in one place
1. **Serial garbage at 115200** → port silently reset to 9600; use `screen`/`minicom`/`pyserial`, not `stty;cat`.
2. **FAT writes silently fail** (`fchmod failed`, cached verifies) → use `sudo mcopy` (mtools) to the raw partition.
3. **No network over USB** → change RNDIS → **NCM** in `config.txt`, eject, reboot.
4. **USB host mode / no drive** → you're using an OTG adapter; use a normal USB‑C cable.

---

*Recovered successfully on a HamGeek Pluto+ Rev.5 (macOS Tahoe) — bricked by v0.39 → booting standalone from QSPI on tezuka‑v0.3.12. Contributions/corrections welcome; this complements the discussion at plutoplus/plutoplus#51.*
