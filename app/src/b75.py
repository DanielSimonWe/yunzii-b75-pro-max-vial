# SPDX-License-Identifier: GPL-2.0-or-later
"""Local control of the YUNZII B75 PRO MAX display and application firmware.

The keyboard forwards raw-HID payloads from offset 7 to the display.
Reports are 32 bytes because this firmware's raw endpoint is 32 bytes.
The Maple bootloader is only ever written at alt 2, once, with no -s.
"""

import hashlib
import os
import subprocess
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

VID = 0x28E9
PID = 0x31C8
REPORT_BYTES = 32
PAYLOAD_MAX = REPORT_BYTES - 7
PANEL = (160, 96)
MAX_GIF_FRAMES = 24
APP_MIN = 4096
APP_MAX = 122880
VECTOR = bytes.fromhex("00040020")
ALT2 = 'alt=2, name="STM32duino bootloader v1.0  Upload to Flash 0x8002000"'

CLOCK_HEADER = bytes([165, 90, 9, 0, 3, 195, 225])
DATE_HEADER = bytes([165, 90, 10, 0, 4, 1, 80])
HOME_PAGE = bytes([165, 90, 11, 0, 0, 2, 0])
PICTURE_PAGE = bytes([165, 90, 13, 0, 0, 3, 224])
GIF_PAGE = bytes([165, 90, 15, 0, 0, 195, 65])
PICTURE_CLEAR = bytes([0xA5, 0x5A, 14, 0, 0, 3, 16])
GIF_CLEAR_18 = bytes([0xA5, 0x5A, 0x12, 0x00, 0x01, 0x05, 0x10, 0x01, 0x00])
GIF_CLEAR_19 = bytes([0xA5, 0x5A, 0x13, 0x00, 0x02, 0xC4, 0x01, 0x01, 0x00])
PICTURE_START = bytes([0xA5, 0x5A, 0x10, 0, 1, 0xC5, 0xB1, 1])
PICTURE_SIZE = bytes([0xA5, 0x5A, 0x0C, 0x78, 0, 0xC3, 0x93])
GIF_SIZE = bytes([0xA5, 0x5A, 17, 120, 0, 197, 3])


class DeviceError(Exception):
    pass


class FlashRefused(Exception):
    """Nothing was written."""


class FlashUnclear(Exception):
    """A write was started and did not finish cleanly. Do not retry automatically."""


@dataclass
class FlashOk:
    exit_code: int
    hung_after_download: bool


def repo_root():
    return Path(__file__).resolve().parents[2]


def firmware_path():
    return repo_root() / "dist" / "yunzii-b75-pro-max.bin"


def packet(cmd, payload, offset=0):
    if len(payload) > PAYLOAD_MAX:
        raise DeviceError(f"Payload is {len(payload)} bytes, the maximum is {PAYLOAD_MAX}")
    buf = bytearray(REPORT_BYTES)
    buf[0] = cmd
    buf[1] = offset & 0xFF
    buf[2] = (offset >> 8) & 0xFF
    buf[3] = len(payload)
    total = buf[0] + buf[1] + buf[2] + buf[3] + sum(payload)
    buf[4] = total & 0xFF
    buf[5] = (total >> 8) & 0xFF
    buf[7:7 + len(payload)] = payload
    return bytes([0]) + bytes(buf)


def status_byte(ack):
    if len(ack) >= 7 and ack[0] in (0x40, 0x41, 0x42):
        return ack[6]
    if len(ack) >= 8 and ack[0] == 0:
        return ack[7]
    return None


def pieces(data):
    for index in range(0, len(data), PAYLOAD_MAX):
        yield data[index:index + PAYLOAD_MAX]


def clock_steps(moment):
    weekday = moment.isoweekday()
    time_bytes = bytes([moment.hour, moment.minute, moment.second])
    date_bytes = bytes([moment.year % 100, weekday, moment.month, moment.day])
    steps = []
    for _ in range(3):
        steps.extend([
            ("info", CLOCK_HEADER),
            ("data", time_bytes),
            ("finish", b""),
            ("info", DATE_HEADER),
            ("data", date_bytes),
            ("finish", b""),
        ])
    steps.extend([("info", HOME_PAGE), ("finish", b"")])
    return steps


def picture_steps(pixels):
    _expect_panel(pixels)
    return [
        ("info", PICTURE_START),
        ("sleep", 0.30),
        ("data", PICTURE_SIZE),
        ("pixels", pixels, 0),
        ("finish", b""),
        ("info", PICTURE_PAGE),
        ("finish", b""),
    ]


def gif_steps(frames, fps):
    if not frames or len(frames) > MAX_GIF_FRAMES:
        raise DeviceError(f"A GIF needs 1 to {MAX_GIF_FRAMES} frames")
    for frame in frames:
        _expect_panel(frame)
    fps = max(1, min(30, int(fps)))
    mode = 1
    steps = [
        ("info", bytes([0xA5, 0x5A, 18, 0, 2, 4, 80, mode, 0])),
        ("data", bytes([0xA5, 0x5A, 19, 0, 2, 196, 1, mode, 0])),
        ("sleep", 0.03),
    ]
    for index, frame in enumerate(frames):
        steps.append(("data", bytes([0xA5, 0x5A, 16, 0, 3, 4, 48, 2, mode, index])))
        steps.append(("sleep", 3.0 if index % 16 == 0 else 0.03))
        steps.append(("data", GIF_SIZE))
        steps.append(("pixels", frame, 0.03))
    steps.extend([
        ("data", bytes([0xA5, 0x5A, 18, 0, 2, 4, 80, mode, len(frames)])),
        ("sleep", 0.03),
        ("data", bytes([0xA5, 0x5A, 19, 0, 2, 196, 1, mode, fps])),
        ("sleep", 0.53),
        ("finish", b""),
        ("info", GIF_PAGE),
        ("finish", b""),
    ])
    return steps


def clear_steps():
    steps = [
        ("info", GIF_CLEAR_18),
        ("finish", b""),
        ("info", GIF_CLEAR_19),
        ("finish", b""),
    ]
    for _ in range(16):
        steps.extend([("info", PICTURE_CLEAR), ("finish", b"")])
    steps.extend([("info", HOME_PAGE), ("finish", b"")])
    return steps


def home_steps():
    return [("info", HOME_PAGE), ("finish", b"")]


def _expect_panel(pixels):
    expected = PANEL[0] * PANEL[1] * 2
    if len(pixels) != expected:
        raise DeviceError(f"Picture data is {len(pixels)} bytes, expected {expected}")


def rgb565(image):
    raw = image.convert("RGB").tobytes()
    out = bytearray(PANEL[0] * PANEL[1] * 2)
    for index in range(PANEL[0] * PANEL[1]):
        red, green, blue = raw[index * 3:index * 3 + 3]
        value = ((red >> 3) << 11) | ((green >> 2) << 5) | (blue >> 3)
        out[index * 2] = (value >> 8) & 0xFF
        out[index * 2 + 1] = value & 0xFF
    return bytes(out)


def fit_panel(image):
    from PIL import Image

    fitted = image.convert("RGBA")
    fitted.thumbnail(PANEL, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", PANEL, (0, 0, 0))
    left = (PANEL[0] - fitted.width) // 2
    top = (PANEL[1] - fitted.height) // 2
    canvas.paste(fitted, (left, top), fitted)
    return canvas


def load_frames(path):
    from PIL import Image

    image = Image.open(path)
    count = min(getattr(image, "n_frames", 1), MAX_GIF_FRAMES)
    canvas = Image.new("RGBA", image.size, (0, 0, 0, 255))
    frames = []
    delays = []
    for index in range(count):
        image.seek(index)
        disposal = getattr(image, "disposal_method", 0)
        previous = canvas.copy() if disposal == 3 else None
        layer = image.convert("RGBA")
        canvas.paste(layer, (0, 0), layer)
        frames.append(rgb565(fit_panel(canvas)))
        delays.append(int(image.info.get("duration") or 100))
        if disposal == 2:
            canvas = Image.new("RGBA", image.size, (0, 0, 0, 255))
        elif disposal == 3 and previous is not None:
            canvas = previous
    positive = sorted(delay for delay in delays if delay > 0)
    typical = positive[len(positive) // 2] if positive else 100
    fps = max(1, min(30, round(1000 / typical)))
    return frames, fps


def check_firmware(path):
    data = Path(path).read_bytes()
    payload = len(data) - 16
    if data[:4] != VECTOR or not (APP_MIN <= payload <= APP_MAX):
        raise FlashRefused(
            f"This file is not an application for this keyboard ({len(data)} bytes)."
        )
    return payload


def published_sha256():
    sums = repo_root() / "SHA256SUMS"
    if not sums.is_file():
        return None
    for line in sums.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].endswith("yunzii-b75-pro-max.bin"):
            return parts[0]
    return None


def firmware_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def firmware_matches_published(path):
    path = Path(path)
    expected = published_sha256()
    if expected is None or not path.is_file():
        return False
    return firmware_sha256(path) == expected


def bootloader_ready(listing):
    text = listing or ""
    return "[1eaf:0003]" in text.lower() and ALT2 in text


def flash_command(dfu_util, path):
    return [dfu_util, "-d", "1EAF:0003", "-a", "2", "-D", str(path)]


def find_dfu_util():
    import shutil

    found = shutil.which("dfu-util")
    if found:
        return found
    candidate = Path("/opt/homebrew/bin/dfu-util")
    if candidate.is_file():
        return str(candidate)
    return None


def dfu_listing(dfu_util):
    try:
        result = subprocess.run(
            [dfu_util, "-l"],
            check=False,
            capture_output=True,
            text=True,
            timeout=4,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FlashRefused(f"Could not query dfu-util: {exc}") from exc
    return (result.stdout or "") + (result.stderr or "")


def run_flash(dfu_util, path, on_line=None):
    check_firmware(path)
    if not firmware_matches_published(path):
        raise FlashRefused("The checksum does not match SHA256SUMS. Nothing was written.")
    listing = dfu_listing(dfu_util)
    if not bootloader_ready(listing):
        raise FlashRefused(
            "The bootloader is not ready. Hold Esc, plug in the cable, release Esc."
        )
    command = flash_command(dfu_util, path)
    if "-s" in command or command[command.index("-a") + 1] != "2":
        raise FlashRefused("The write command is not the allowed one.")
    process, stream = _open_dfu(command)
    lines = []
    done = threading.Event()

    def read_output():
        for line in stream:
            lines.append(line)
            if on_line:
                on_line(line.rstrip())
            if "Download done" in line:
                done.set()

    reader = threading.Thread(target=read_output, daemon=True)
    reader.start()
    reader.join(timeout=120)
    if reader.is_alive() and done.is_set():
        _stop_dfu(process)
        reader.join(timeout=2)
        stream.close()
        return FlashOk(74, True)
    if reader.is_alive():
        _stop_dfu(process)
        reader.join(timeout=2)
        stream.close()
        raise FlashUnclear("dfu-util did not answer. It will not be retried automatically.")
    if done.is_set() and process.poll() is None:
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            _stop_dfu(process)
            stream.close()
            return FlashOk(74, True)
    code = process.wait()
    stream.close()
    output = "".join(lines)
    if "Download done" in output and code in (0, 74):
        return FlashOk(code, False)
    raise FlashUnclear(
        f"Write is unclear (exit {code}). It will not be retried automatically.\n{output.strip()}"
    )


def _open_dfu(command):
    if os.name != "posix":
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return process, process.stdout
    import pty

    master, slave = pty.openpty()
    process = subprocess.Popen(command, stdout=slave, stderr=slave, close_fds=True)
    os.close(slave)
    return process, os.fdopen(master, "r", buffering=1, errors="replace")


def _stop_dfu(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)


class Keyboard:
    def __init__(self):
        self.device = None

    def open(self):
        import hid

        matches = [
            item for item in hid.enumerate(VID, PID)
            if item.get("usage_page") == 0xFF60 and item.get("usage") == 0x61
        ]
        if not matches:
            raise DeviceError("The keyboard is not connected as an application.")
        chosen = matches[0]
        if hasattr(hid, "Device"):
            device = hid.Device(path=chosen["path"])
        else:
            device = hid.device()
            device.open_path(chosen["path"])
            device.set_nonblocking(0)
        self.device = device
        return chosen

    def close(self):
        if self.device is not None:
            self.device.close()
            self.device = None

    def send(self, cmd, payload, offset=0):
        if self.device is None:
            raise DeviceError("No connection to the keyboard.")
        written = self.device.write(packet(cmd, payload, offset))
        if written < 1:
            raise DeviceError("The keyboard did not accept the report.")
        ack = bytes(self.device.read(REPORT_BYTES, 1000))
        if status_byte(ack) == 0x0F:
            raise DeviceError("The keyboard rejected the command. Close Vial and try again.")
        if status_byte(ack) != 0x55:
            raise DeviceError("No acknowledgement from the keyboard.")
        return ack

    def run(self, steps, on_progress=None):
        total = sum(max(1, (len(item[1]) + PAYLOAD_MAX - 1) // PAYLOAD_MAX) for item in steps if item[0] == "pixels")
        total = max(total, 1)
        sent = 0
        try:
            self.open()
            for step in steps:
                kind = step[0]
                if kind == "sleep":
                    import time
                    time.sleep(step[1])
                    continue
                if kind == "pixels":
                    block_pause = step[2]
                    sent = self._send_pixels(step[1], block_pause, sent, total, on_progress)
                    continue
                cmd = {"info": 0x40, "data": 0x41, "finish": 0x42}[kind]
                self.send(cmd, step[1])
        finally:
            self.close()

    def _send_pixels(self, pixels, block_pause, sent, total, on_progress):
        import time

        for offset in range(0, len(pixels), 1024):
            block = pixels[offset:offset + 1024]
            for piece in pieces(block):
                self.send(0x41, piece)
                sent += 1
                if on_progress:
                    on_progress(sent / total)
            if block_pause:
                time.sleep(block_pause)
        return sent


def describe_keyboard():
    try:
        import hid
    except ImportError:
        return "hid"
    matches = [
        item for item in hid.enumerate(VID, PID)
        if item.get("usage_page") == 0xFF60 and item.get("usage") == 0x61
    ]
    if not matches:
        return None
    product = matches[0].get("product_string") or "YUNZII B75 PRO MAX"
    return product


def set_clock(moment=None, on_progress=None):
    Keyboard().run(clock_steps(moment or datetime.now()), on_progress)


def show_home():
    Keyboard().run(home_steps())


def show_picture(path, on_progress=None):
    frames, _fps = load_frames(path)
    Keyboard().run(picture_steps(frames[0]), on_progress)


def save_gif(path, on_progress=None):
    frames, fps = load_frames(path)
    Keyboard().run(gif_steps(frames, fps), on_progress)


def clear_display():
    Keyboard().run(clear_steps())
