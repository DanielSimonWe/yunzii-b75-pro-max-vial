#!/bin/bash
# Write the application firmware once. Never touches the bootloader.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${1:-$ROOT/dist/yunzii-b75-pro-max.bin}"

if ! command -v dfu-util >/dev/null; then
  echo "dfu-util is missing. Install it: brew install dfu-util"
  exit 1
fi
if [ ! -f "$BIN" ]; then
  echo "Firmware not found: $BIN"
  exit 1
fi

python3 - "$BIN" << 'PY'
import sys
path = sys.argv[1]
data = open(path, "rb").read()
payload = len(data) - 16
if data[:4] != bytes.fromhex("00040020") or not (4096 <= payload <= 122880):
    raise SystemExit(f"This file does not look like firmware for this keyboard ({len(data)} bytes)")
print(f"File ok, application {payload} bytes")
PY

list="$(dfu-util -l 2>&1 || true)"
printf '%s\n' "$list"
if ! printf '%s\n' "$list" | grep -q '\[1eaf:0003\]'; then
  echo
  echo "The keyboard is not in the bootloader."
  echo "Close Vial, unplug the cable, hold Esc, plug the cable in, release Esc."
  echo "Then start this script again. Nothing was written."
  exit 1
fi
if ! printf '%s\n' "$list" | grep -q 'alt=2, name="STM32duino bootloader v1.0  Upload to Flash 0x8002000"'; then
  echo "Alt 2 (application at 0x08002000) was not found. Nothing was written."
  exit 1
fi

echo
echo "Writing once to alt 2. Alt 1 and a chip erase are not used."
set +e
dfu-util -d 1EAF:0003 -a 2 -D "$BIN"
rc=$?
set -e
echo "dfu-util Exit $rc"
if [ "$rc" -eq 0 ] || [ "$rc" -eq 74 ]; then
  echo "Done. Exit 74 right after the write is normal: the keyboard left the bootloader."
  echo "Do not flash again."
  exit 0
fi
echo "Write is unclear (exit $rc). It will not be retried automatically."
exit "$rc"
