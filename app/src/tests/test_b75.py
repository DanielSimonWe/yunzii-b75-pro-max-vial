# SPDX-License-Identifier: GPL-2.0-or-later
"""Checks for the display packets and the one-shot firmware write."""

import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import b75


class ProtocolTest(unittest.TestCase):
    def test_packet_is_33_bytes_and_checksums(self):
        report = b75.packet(0x40, b75.PICTURE_CLEAR)
        self.assertEqual(len(report), 33)
        self.assertEqual(report[0], 0)
        self.assertEqual(report[1], 0x40)
        self.assertEqual(report[4], len(b75.PICTURE_CLEAR))
        total = 0x40 + len(b75.PICTURE_CLEAR) + sum(b75.PICTURE_CLEAR)
        self.assertEqual(report[5], total & 0xFF)
        self.assertEqual(report[6], (total >> 8) & 0xFF)

    def test_clock_uses_the_vendor_headers_three_times(self):
        moment = datetime(2026, 12, 17, 9, 8, 5)
        steps = b75.clock_steps(moment)
        payloads = [step[1] for step in steps if step[0] in ("info", "data")]
        self.assertEqual(payloads.count(b75.CLOCK_HEADER), 3)
        self.assertEqual(payloads.count(b75.DATE_HEADER), 3)
        self.assertIn(bytes([9, 8, 5]), payloads)
        self.assertIn(bytes([26, 4, 12, 17]), payloads)
        self.assertEqual(steps[-2], ("info", b75.HOME_PAGE))

    def test_gif_clear_matches_the_accepted_command(self):
        steps = b75.clear_steps()
        self.assertEqual(steps[0], ("info", b75.GIF_CLEAR_18))
        self.assertEqual(steps[2], ("info", b75.GIF_CLEAR_19))
        self.assertEqual(sum(step[0] == "info" and step[1] == b75.PICTURE_CLEAR for step in steps), 16)

    def test_pixel_pieces_reassemble(self):
        data = bytes(range(256)) * 4
        self.assertEqual(b"".join(b75.pieces(data)), data)
        self.assertTrue(all(len(piece) <= b75.PAYLOAD_MAX for piece in b75.pieces(data)))

    def test_rgb565_white_and_fit(self):
        from PIL import Image

        white = Image.new("RGB", b75.PANEL, (255, 255, 255))
        self.assertEqual(b75.rgb565(white)[:2], b"\xff\xff")
        wide = Image.new("RGB", (320, 10), (255, 0, 0))
        fitted = b75.fit_panel(wide)
        self.assertEqual(fitted.size, b75.PANEL)

    def test_picture_and_gif_steps_cover_every_pixel_byte(self):
        pixels = b"\x00\x01" * (160 * 96)
        picture = b75.picture_steps(pixels)
        self.assertEqual(picture[3][1], pixels)
        gif = b75.gif_steps([pixels, pixels], 8)
        frames = [step[1] for step in gif if step[0] == "pixels"]
        self.assertEqual(frames, [pixels, pixels])
        close = [step[1] for step in gif if step[0] == "data" and step[1][2] == 18][0]
        self.assertEqual(close[-1], 2)


class FlashTest(unittest.TestCase):
    def test_command_is_alt_2_without_a_start_address(self):
        command = b75.flash_command("dfu-util", "/tmp/yunzii.bin")
        self.assertEqual(command, ["dfu-util", "-d", "1EAF:0003", "-a", "2", "-D", "/tmp/yunzii.bin"])
        self.assertNotIn("-s", command)

    def test_bootloader_listing(self):
        ready = 'Found DFU: [1eaf:0003] alt=2, name="STM32duino bootloader v1.0  Upload to Flash 0x8002000"'
        self.assertTrue(b75.bootloader_ready(ready))
        self.assertFalse(b75.bootloader_ready(ready.replace("alt=2", "alt=1")))
        self.assertFalse(b75.bootloader_ready("Found Runtime: [28e9:31c8]"))

    def test_published_image_passes_and_a_bad_vector_does_not(self):
        path = b75.firmware_path()
        self.assertTrue(path.is_file())
        self.assertGreaterEqual(b75.check_firmware(path), b75.APP_MIN)
        self.assertTrue(b75.firmware_matches_published(path))
        with self.assertRaises(b75.FlashRefused):
            b75.check_firmware(Path(__file__))


if __name__ == "__main__":
    unittest.main()
