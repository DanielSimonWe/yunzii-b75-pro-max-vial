# YUNZII B75 PRO MAX firmware

Unofficial open-source firmware for the YUNZII B75 PRO MAX keyboard. It replaces the application on the main controller, works with Vial at [vial.rocks](https://vial.rocks) and with QMK, and can set the display clock and send a picture or GIF. It does not come from Yunzii.

Source: [github.com/DanielSimonWe/yunzii-b75-pro-max-vial](https://github.com/DanielSimonWe/yunzii-b75-pro-max-vial)

After the image in `dist/` is written, the keyboard shows up over USB as:

| Field | Value |
| --- | --- |
| Manufacturer | `YUNZII` |
| Product | `YUNZII B75 PRO MAX (unofficial)` |
| Vendor ID | `0x28E9` |
| Product ID | `0x31C8` |

The word **unofficial** in the product name is the mark you can read back. On a Mac, open System Information, choose USB, and read the product line. VID and PID stay the hardware IDs. A personal name and a repository address are not part of that USB record.

The keyboard can then be configured with [Vial](https://vial.rocks).

## What is written

Only the application on the main controller, at `0x08002000`.

Left as they are:

- the Maple bootloader
- the display chip, including its own Yunzii startup film
- the radio module
- the 2.4 GHz receiver

One write. The tool does not erase the chip, does not write the other DFU areas, and does not repeat a write that did not finish cleanly.

## Security

This is the application that replaces the OpenRGB image. The points below are what this source does, and what it does not cover.

- The keyboard debug console is off (`CONSOLE_ENABLE = no`). It does not print key reports.
- The OpenRGB raw-HID command handlers are not in this firmware.
- Display commands are checked before they are written on. Command `0x0A`, the bridge that forwarded host data to the radio for a module update, is rejected. Screen commands keep a length limit.
- In wired USB mode the key report goes to USB. It is not also sent to the radio on that path. Bluetooth and 2.4 GHz still hand the report to the radio module.
- The display chip, the radio module, and the 2.4 GHz receiver keep their original firmware. This review does not cover them.

The Maple bootloader is unchanged. Holding Esc while plugging in still allows the application to be replaced.

## The window

Clock, pictures, and the firmware write are in one window. Open the file for your system:

| System | File |
| --- | --- |
| Mac | `app/start-mac.command` |
| Windows | `app/start-windows.bat` |
| Linux | `app/start-linux.sh` |

Python 3 has to be installed already. On Linux the window also needs `python3-venv` and `python3-tk` (Fedora: `python3-tkinter`).

`app/` contains only those three launchers. The window code is in `app/src`.

<p align="center">
  <img src="docs/screenshots/window.png" alt="The window: clock, picture, and firmware" width="480">
</p>

### Packages, only after you agree

The first launch does not install anything by itself. If `hidapi` and `pillow` are missing, it prints this and waits:

```text
The window needs Python packages that are not installed yet.
Nothing will be installed unless you agree.

Packages, from app/src/requirements.txt:
  hidapi       talks to the keyboard over USB
  pillow       opens PNG, JPG, and GIF files

They would be downloaded from PyPI into this project only:
  build/app-venv

Commands that would run:
  python3 -m venv build/app-venv
  build/app-venv/bin/python -m pip install -r app/src/requirements.txt

No other program on this computer is changed.

Install these packages now? [y/N]
```

`y` runs those commands. Anything else, including Enter, installs nothing and the window stays closed. A later launch asks again. If the packages are already in `build/app-venv`, there is no question.

### What the buttons do

Close Vial first. It holds the same connection. **Choose file** takes PNG, JPG, and GIF. The button decides what happens, not the file type.

| Button | What it does |
| --- | --- |
| Set time | Copies this computer's clock onto the display and opens the clock page |
| Show clock page | Switches to the clock page |
| Show | First frame only. Gone after you unplug. An animated GIF does not play |
| Save on device | A GIF that stays after you unplug. A photo is one frame. An animated GIF keeps up to 24 frames at the file's speed |
| Clear | Removes the stored picture and the stored GIF |
| Write firmware | One write, and only while the keyboard is in the bootloader and the checksum matches `SHA256SUMS` |

On the keyboard: Fn+8 is the clock, Fn+9 is the shown picture, Fn+0 is the saved GIF. The Yunzii startup film stays. It is inside the display chip. Every file is fitted to 160×96 and centered on black. Bootloader, display chip, radio, and receiver are left alone.

Writing firmware also needs `dfu-util` on `PATH`:

| System | Install |
| --- | --- |
| Mac | `brew install dfu-util` |
| Ubuntu/Debian | `sudo apt install dfu-util` |
| Windows | the dfu-util build, on `PATH` |

## Install from a terminal

The same rules as the button. The image is `dist/yunzii-b75-pro-max.bin`. Its checksum is `SHA256SUMS`.

```bash
shasum -a 256 -c SHA256SUMS
```

Close Vial. Unplug the cable. Hold Esc, plug the cable in, release Esc. The keyboard stays dark and shows up as the Maple bootloader (`1eaf:0003`).

```bash
./scripts/flash.sh
```

The script checks the file, checks that alt 2 is the application at `0x08002000`, then runs:

```bash
dfu-util -d 1EAF:0003 -a 2 -D dist/yunzii-b75-pro-max.bin
```

When `Download done` appears, the firmware is installed. Exit code 74 right after that is normal: the keyboard left the bootloader and is a keyboard again. Do not flash a second time. If the result is unclear, the script does not try again.

## Vial

Open [vial.rocks](https://vial.rocks) in Chrome or Edge, or start the Vial app. Select the keyboard and allow access. Safari cannot do this.

The keyboard is locked. For macros and other protected changes, hold Esc and the key at the bottom right together until Vial unlocks it. The normal layout, RGB, and the encoder work without that.

## Build again

Only needed after a source change. Flashing the file in `dist/` is enough otherwise.

You need Python 3, git, make, and Arm GNU Toolchain 13.3 (`arm-none-eabi-gcc`). The Homebrew 16 compiler cannot build this firmware. Put the toolchain `bin` directory at the front of `PATH`:

https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads

```bash
./scripts/build.sh
```

The first run downloads the QMK tree into `build/qmk` (about a gigabyte, not part of this repo) and writes `build/smart_kb16_mk25047_vial.bin`.

## What is in this repository

| Path | Contents |
| --- | --- |
| `dist/yunzii-b75-pro-max.bin` | The image to write |
| `SHA256SUMS` | Checksum of that image |
| `app/start-mac.command`, `start-windows.bat`, `start-linux.sh` | The three launchers |
| `app/src` | Window, display commands, and the question before install |
| `firmware/keyboard/smart_kb16` | Keyboard code, layout, and Vial definition |
| `scripts/flash.sh` | One write, application area only |
| `scripts/build.sh` | Build again |
| `docs/screenshots/window.png` | The window |
| `LICENSE` | GPL-2.0 |

`build/` is created on your machine. It is not part of the repository.

The name `DanielSimonWe` is the `maintainer` field in `firmware/keyboard/smart_kb16/info.json`. That field is for the project. It is not shown on the keyboard and not shown in the window.

## License

GPL-2.0-or-later. The keyboard code is based on [this QMK commit](https://github.com/lerch-florian/QMK_VIAL_YUNZII_B75_PRO_MAX/commit/6ae72d3c42bd0128d529a68ad19d9c3f5fc1f9fb) `6ae72d3c42bd0128d529a68ad19d9c3f5fc1f9fb`. Copyright notices in the source files stay with those files.
