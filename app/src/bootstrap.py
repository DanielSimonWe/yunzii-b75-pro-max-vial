# SPDX-License-Identifier: GPL-2.0-or-later
"""Prepare the local Python packages, then open the window.

The three launchers in the parent folder call this file. It uses only the
Python standard library, so it can run before hidapi and pillow are installed.
"""

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VENV = ROOT / "build" / "app-venv"
REQUIREMENTS = HERE / "requirements.txt"
WINDOW = HERE / "yunzii_b75.py"

REASONS = {
    "hidapi": "talks to the keyboard over USB",
    "pillow": "opens PNG, JPG, and GIF files",
}

TK_NOTE = """\
This window needs Python's tkinter, which is not installed.
  macOS: install Python 3 from https://www.python.org/downloads/
  Windows: install Python 3 from the same page and include tcl/tk
  Ubuntu/Debian: sudo apt install python3-tk python3-venv
  Fedora: sudo dnf install python3 python3-tkinter
"""


def venv_python():
    if os.name == "nt":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def can_import(python, statement):
    if not Path(python).is_file():
        return False
    try:
        result = subprocess.run(
            [str(python), "-c", statement],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return False
    return result.returncode == 0


def requirement_names():
    names = []
    for raw in REQUIREMENTS.read_text().splitlines():
        name = raw.split("#", 1)[0].strip()
        if name:
            names.append(name)
    return names


def agreed_to_install(python):
    names = requirement_names()
    listing = "\n".join(f"  {name:12} {REASONS.get(name.lower(), '')}".rstrip() for name in names)
    venv_command = f"{sys.executable} -m venv {VENV}"
    pip_command = f"{python} -m pip install -r {REQUIREMENTS}"
    print(
        "The window needs Python packages that are not installed yet.\n"
        "Nothing will be installed unless you agree.\n\n"
        "Packages, from app/src/requirements.txt:\n"
        f"{listing}\n\n"
        "They would be downloaded from PyPI into this project only:\n"
        f"  {VENV}\n\n"
        "Commands that would run:\n"
        f"  {venv_command}\n"
        f"  {pip_command}\n\n"
        "No other program on this computer is changed."
    )
    if python.is_file():
        print("The local Python folder already exists, so only the package command would run.")
    answer = input("\nInstall these packages now? [y/N] ").strip().lower()
    return answer in ("y", "yes")


def main():
    if not can_import(sys.executable, "import tkinter"):
        print(TK_NOTE)
        return 1
    python = venv_python()
    missing = not python.is_file() or not can_import(python, "import hid, PIL")
    if missing:
        if not agreed_to_install(python):
            print("Nothing was installed. The window stays closed.")
            return 1
        if not python.is_file():
            VENV.parent.mkdir(parents=True, exist_ok=True)
            subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
        if not can_import(python, "import tkinter"):
            print(TK_NOTE)
            return 1
        subprocess.check_call([str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)])
    elif not can_import(python, "import tkinter"):
        print(TK_NOTE)
        return 1
    if sys.platform == "darwin":
        current = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
        homebrew = "/opt/homebrew/lib"
        if homebrew not in current.split(":"):
            os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = homebrew + ((":" + current) if current else "")
    os.execv(str(python), [str(python), str(WINDOW), *sys.argv[1:]])


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"Setup failed (exit {exc.returncode}).")
        raise SystemExit(exc.returncode) from exc
