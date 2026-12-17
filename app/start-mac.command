#!/bin/bash
# Opens the YUNZII B75 window. The first launch installs two Python packages.
set -u
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null; then
  echo "Python 3 is missing."
  echo "Install it from https://www.python.org/downloads/"
  read -r _
  exit 1
fi
python3 src/bootstrap.py
status=$?
if [ "$status" -ne 0 ]; then
  read -r _
fi
exit "$status"
