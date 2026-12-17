# SPDX-License-Identifier: GPL-2.0-or-later
"""Window for the YUNZII B75 PRO MAX: clock, pictures, and one firmware write."""

import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, ttk

REPO_URL = "https://github.com/DanielSimonWe/yunzii-b75-pro-max-vial"

import b75


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YUNZII B75 PRO MAX")
        self.resizable(False, False)
        self.busy = False
        self.hold_until = 0
        self.image_path = None
        self.preview_image = None
        self.bootloader = False
        self.keyboard = None
        self._build()
        self.after(200, self.refresh)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self):
        pad = {"padx": 14, "pady": 6}
        frame = ttk.Frame(self, padding=8)
        frame.grid(row=0, column=0, sticky="nsew")

        ttk.Label(frame, text="YUNZII B75 PRO MAX", font=("Helvetica", 18, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=14, pady=(10, 0)
        )
        ttk.Label(
            frame,
            text="Unofficial tool for this keyboard. Not from Yunzii.",
        ).grid(row=1, column=0, columnspan=3, sticky="w", padx=14)
        self.repo_link = ttk.Label(
            frame,
            text=REPO_URL,
            cursor="hand2",
            font=("Helvetica", 12, "underline"),
        )
        self.repo_link.grid(row=2, column=0, columnspan=3, sticky="w", padx=14, pady=(0, 4))
        self.repo_link.bind("<Button-1>", lambda _event: webbrowser.open(REPO_URL))

        self.status = tk.StringVar(value="Looking for the keyboard…")
        ttk.Label(frame, textvariable=self.status, wraplength=500).grid(
            row=3, column=0, columnspan=2, sticky="w", **pad
        )
        ttk.Button(frame, text="Refresh", command=self.refresh).grid(
            row=3, column=2, sticky="e", padx=14
        )

        clock = ttk.LabelFrame(frame, text="Clock", padding=10)
        clock.grid(row=4, column=0, columnspan=3, sticky="ew", padx=14, pady=6)
        ttk.Label(clock, text="Sets the display clock from this computer.").grid(row=0, column=0, columnspan=2, sticky="w")
        self.clock_button = ttk.Button(clock, text="Set time", command=self.on_clock)
        self.clock_button.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.home_button = ttk.Button(clock, text="Show clock page", command=self.on_home)
        self.home_button.grid(row=1, column=1, sticky="w", padx=8, pady=(8, 0))

        picture = ttk.LabelFrame(frame, text="Picture", padding=10)
        picture.grid(row=5, column=0, columnspan=3, sticky="ew", padx=14, pady=6)
        self.file_label = tk.StringVar(value="No file yet")
        ttk.Button(picture, text="Choose file", command=self.on_choose).grid(row=0, column=0, sticky="w")
        ttk.Label(picture, textvariable=self.file_label).grid(row=0, column=1, columnspan=2, sticky="w", padx=8)
        self.preview = ttk.Label(picture)
        self.preview.grid(row=1, column=0, columnspan=3, sticky="w", pady=8)
        self.show_button = ttk.Button(picture, text="Show", command=self.on_show)
        self.show_button.grid(row=2, column=0, sticky="w")
        self.save_button = ttk.Button(picture, text="Save on device", command=self.on_save)
        self.save_button.grid(row=2, column=1, sticky="w", padx=8)
        self.clear_button = ttk.Button(picture, text="Clear", command=self.on_clear)
        self.clear_button.grid(row=2, column=2, sticky="w")
        self.picture_hint = ttk.Label(
            picture,
            wraplength=480,
            text=(
                "PNG, JPG, and GIF all work. The button decides what happens, not the file type.\n\n"
                "Show sends only the first frame. It is gone after you unplug, and an animated GIF does not play.\n\n"
                "Save on device stores a GIF that stays after you unplug. A photo becomes one frame. "
                "An animated GIF keeps up to 24 frames at the speed of the file.\n\n"
                "On the keyboard: Fn+8 clock, Fn+9 shown picture, Fn+0 saved GIF. "
                "Clear removes both. The Yunzii startup film stays. "
                "Every file is fitted to 160×96 and centered on black."
            ),
        )
        self.picture_hint.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))

        firmware = ttk.LabelFrame(frame, text="Firmware", padding=10)
        firmware.grid(row=6, column=0, columnspan=3, sticky="ew", padx=14, pady=(6, 4))
        self.firmware_label = tk.StringVar(value="")
        ttk.Label(firmware, textvariable=self.firmware_label, wraplength=480).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(
            firmware,
            wraplength=480,
            text="Hold Esc, plug in the cable, release Esc. The window then writes the application once. Bootloader, display chip, radio, and receiver are left alone.",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=6)
        self.flash_button = ttk.Button(firmware, text="Write firmware", command=self.on_flash)
        self.flash_button.grid(row=2, column=0, sticky="w")

        self.progress = ttk.Progressbar(frame, length=500, mode="determinate", maximum=100)
        self.progress.grid(row=7, column=0, columnspan=3, sticky="ew", padx=14, pady=(4, 12))
        self._set_firmware_label()
        self._set_enabled(False)

    def _set_firmware_label(self):
        path = b75.firmware_path()
        if not path.is_file():
            self.firmware_label.set("The firmware file is missing.")
            return
        if b75.firmware_matches_published(path):
            self.firmware_label.set("Ready: dist/yunzii-b75-pro-max.bin, checksum matches.")
        else:
            self.firmware_label.set("The checksum of dist/yunzii-b75-pro-max.bin does not match. Nothing will be written.")

    def refresh(self):
        if not self.busy:
            self._poll()
        self.after(2000, self.refresh)

    def _poll(self):
        product = b75.describe_keyboard()
        dfu = b75.find_dfu_util()
        listing = ""
        if dfu:
            try:
                listing = b75.dfu_listing(dfu)
            except b75.FlashRefused:
                listing = ""
        self.bootloader = b75.bootloader_ready(listing)
        self.keyboard = product if product not in (None, "hid") else None
        if time.time() >= self.hold_until:
            if self.bootloader:
                self.status.set("Bootloader ready. The firmware can be written once.")
            elif product == "hid":
                self.status.set("This tool needs the Python packages hidapi and pillow.")
            elif product:
                self.status.set(f"Keyboard ready: {product}. Close Vial first.")
            elif dfu is None:
                self.status.set("No keyboard found. Install dfu-util as well if you want to write firmware.")
            else:
                self.status.set("No keyboard found. Check the cable.")
        self._set_enabled(not self.busy)

    def _set_enabled(self, allow):
        keyboard_on = allow and bool(self.keyboard)
        image_on = keyboard_on and self.image_path is not None
        for button, enabled in (
            (self.clock_button, keyboard_on),
            (self.home_button, keyboard_on),
            (self.show_button, image_on),
            (self.save_button, image_on),
            (self.clear_button, keyboard_on),
            (self.flash_button, allow and self.bootloader and b75.firmware_matches_published(b75.firmware_path())),
        ):
            button.state(["!disabled"] if enabled else ["disabled"])

    def _work(self, label, action):
        if self.busy:
            return
        self.busy = True
        self._set_enabled(False)
        self.progress["value"] = 0
        self.status.set(label)

        def progress(fraction):
            self.after(0, lambda: self.progress.configure(value=int(fraction * 100)))

        def runner():
            try:
                message = action(progress) or "Done."
            except (b75.DeviceError, b75.FlashRefused, b75.FlashUnclear, OSError, ImportError) as exc:
                message = str(exc)
                self.after(0, lambda message=message: self._done(message))
                return
            self.after(0, lambda message=message: self._done(message))

        threading.Thread(target=runner, daemon=True).start()

    def _done(self, message):
        self.busy = False
        self.progress["value"] = 0
        self.hold_until = time.time() + 8
        self.status.set(message)
        self._poll()

    def on_clock(self):
        self._work("Setting the clock…", lambda _progress: b75.set_clock())

    def on_home(self):
        self._work("Opening the clock page…", lambda _progress: b75.show_home())

    def on_choose(self):
        chosen = filedialog.askopenfilename(
            title="Choose a picture",
            filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.webp"), ("All files", "*.*")],
        )
        if not chosen:
            return
        self.image_path = Path(chosen)
        self.file_label.set(self.image_path.name)
        try:
            from PIL import Image, ImageTk

            preview = b75.fit_panel(Image.open(self.image_path))
            preview = preview.resize((320, 192), Image.Resampling.NEAREST)
            self.preview_image = ImageTk.PhotoImage(preview)
            self.preview.configure(image=self.preview_image)
        except OSError as exc:
            self.status.set(f"Could not open the picture: {exc}")
            self.image_path = None
        self._set_enabled(not self.busy)

    def on_show(self):
        path = self.image_path
        self._work("Showing the picture…", lambda progress: b75.show_picture(path, progress))

    def on_save(self):
        path = self.image_path
        self._work("Saving on the device…", lambda progress: b75.save_gif(path, progress))

    def on_clear(self):
        self._work("Clearing the stored picture…", lambda _progress: b75.clear_display())

    def on_flash(self):
        dfu = b75.find_dfu_util()
        if not dfu:
            self.status.set("dfu-util is missing. On a Mac: brew install dfu-util")
            return

        def action(progress):
            def line(text):
                self.after(0, lambda text=text: self.status.set(text))

            result = b75.run_flash(dfu, b75.firmware_path(), line)
            progress(1)
            if result.hung_after_download:
                return "Written. The keyboard left the bootloader. Do not flash again."
            return "Firmware written. Do not flash again."

        self._work("Writing the firmware once…", action)

    def _close(self):
        self.destroy()


def main():
    app = App()
    if "--self-test" in sys.argv:
        app.update_idletasks()
        titles = (
            str(app.clock_button.cget("text")),
            str(app.save_button.cget("text")),
            str(app.flash_button.cget("text")),
        )
        expected = ("Set time", "Save on device", "Write firmware")
        hint = str(app.picture_hint.cget("text"))
        repo = str(app.repo_link.cget("text"))
        if titles != expected or "first frame" not in hint or "24 frames" not in hint or repo != REPO_URL:
            raise SystemExit(f"Window is incomplete: {titles}")
        app.after(100, app.destroy)
    app.mainloop()


if __name__ == "__main__":
    main()
