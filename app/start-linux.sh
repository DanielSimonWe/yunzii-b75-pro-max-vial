#!/bin/sh
# Opens the YUNZII B75 window. The first launch installs two Python packages.
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is missing."
  echo "Ubuntu/Debian: sudo apt install python3 python3-venv python3-tk"
  echo "Fedora: sudo dnf install python3 python3-tkinter"
  read -r _
  exit 1
fi
python3 src/bootstrap.py
status=$?
if [ "$status" -ne 0 ]; then
  read -r _
fi
exit "$status"
