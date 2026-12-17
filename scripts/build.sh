#!/bin/bash
# Build the vial keymap. The QMK base is downloaded into build/ and is not part of this repo.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

QMK="$ROOT/build/qmk"
QMK_URL="https://github.com/lerch-florian/QMK_VIAL_YUNZII_B75_PRO_MAX.git"
QMK_COMMIT="6ae72d3c42bd0128d529a68ad19d9c3f5fc1f9fb"

if ! command -v arm-none-eabi-gcc >/dev/null; then
  echo "arm-none-eabi-gcc is missing."
  echo "Install Arm GNU Toolchain 13.3 and put its bin directory ahead of the Homebrew compiler."
  echo "https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads"
  exit 1
fi
gcc_ver="$(arm-none-eabi-gcc --version | head -1)"
echo "Compiler: $gcc_ver"
case "$gcc_ver" in
  *\ 16.*)
    echo "This compiler cannot build the firmware. Use Arm GNU Toolchain 13.3."
    exit 1
    ;;
esac

if [ ! -d "$QMK/.git" ]; then
  mkdir -p "$ROOT/build"
  git clone "$QMK_URL" "$QMK"
  git -C "$QMK" checkout "$QMK_COMMIT"
  git -C "$QMK" submodule update --init --recursive
fi
if [ "$(git -C "$QMK" rev-parse HEAD)" != "$QMK_COMMIT" ]; then
  echo "build/qmk is not commit $QMK_COMMIT. Delete build/qmk and start again."
  exit 1
fi

echo "Copying the keyboard sources and the Vial adjustment"
rm -rf "$QMK/keyboards/smart_kb16"
cp -a "$ROOT/firmware/keyboard/smart_kb16" "$QMK/keyboards/smart_kb16"
python3 - "$QMK/tmk_core/protocol/usb_descriptor.h" << 'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text()
text = text.replace("#define RAW_EPSIZE 64", "#define RAW_EPSIZE 32", 1)
if "#define RAW_EPSIZE 32" not in text:
    raise SystemExit("RAW_EPSIZE was not found")
path.write_text(text)
PY
cat > "$QMK/util/build_id.py" << 'EOF'
def main():
    print("#define BUILD_ID ((uint32_t)0x0025047A)")


if __name__ == "__main__":
    main()
EOF

if [ ! -d "$ROOT/build/venv" ]; then
  python3 -m venv "$ROOT/build/venv"
fi
# shellcheck disable=SC1091
source "$ROOT/build/venv/bin/activate"
pip install -r "$QMK/requirements.txt"
cat > "$ROOT/build/venv/bin/qmk" << EOF
#!$ROOT/build/venv/bin/python
import os
import sys
from pathlib import Path

qmk_basepath = Path("$QMK").resolve()
os.environ.setdefault("ORIG_CWD", os.getcwd())
os.chdir(qmk_basepath)
sys.path.insert(0, str(qmk_basepath / "lib" / "python"))
os.environ["QMK_HOME"] = str(qmk_basepath)

import qmk.cli
from milc import cli
cli()
EOF
chmod +x "$ROOT/build/venv/bin/qmk"

make -C "$QMK" smart_kb16/mk25047:vial -j"$(sysctl -n hw.ncpu 2>/dev/null || echo 4)"
cp "$QMK/smart_kb16_mk25047_vial.bin" "$ROOT/build/smart_kb16_mk25047_vial.bin"
echo
echo "Done: build/smart_kb16_mk25047_vial.bin"
echo "Check: shasum -a 256 build/smart_kb16_mk25047_vial.bin"
echo "Flash: ./scripts/flash.sh build/smart_kb16_mk25047_vial.bin"
