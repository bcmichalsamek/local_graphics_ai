#!/usr/bin/env bash
# Build standalone release binaries with Nuitka (Python -> C -> native ELF/PE).
#
# Supported targets (build on the target OS/arch; Nuitka does not cross-compile):
#   linux-x86_64     Linux x86_64
#   windows-x86_64   Windows x86_64 (.exe)
#   linux-arm64      Linux ARM64 / aarch64 (including Raspberry Pi OS 64-bit)
#   linux-armv7      Linux ARMv7 (manual build only)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

detect_platform() {
  local os arch
  os="$(uname -s)"
  arch="$(uname -m)"

  case "$os" in
    MINGW*|MSYS*|CYGWIN*)
      echo "windows-x86_64"
      ;;
    Linux*)
      case "$arch" in
        x86_64|amd64)
          echo "linux-x86_64"
          ;;
        aarch64|arm64)
          echo "linux-arm64"
          ;;
        armv7l|armv6l)
          echo "linux-armv7"
          ;;
        *)
          echo "linux-$arch"
          ;;
      esac
      ;;
    Darwin*)
      case "$arch" in
        arm64)
          echo "macos-arm64"
          ;;
        x86_64|amd64)
          echo "macos-x86_64"
          ;;
        *)
          echo "macos-$arch"
          ;;
      esac
      ;;
    *)
      echo "unknown-$(echo "$os" | tr '[:upper:]' '[:lower:]')-$arch"
      ;;
  esac
}

PLATFORM="${PLATFORM:-$(detect_platform)}"
VENV="${VENV:-$ROOT/venv}"

case "$PLATFORM" in
  windows-x86_64)
    VENV_BIN="$VENV/Scripts"
    EXE=".exe"
    IS_WINDOWS=1
    ;;
  *)
    VENV_BIN="$VENV/bin"
    EXE=""
    IS_WINDOWS=0
    ;;
esac

PY="$VENV_BIN/python$EXE"

if [ ! -x "$PY" ]; then
  echo "Missing Python venv at $VENV" >&2
  echo "Create it first using: python -m venv venv" >&2
  exit 1
fi

# Nuitka build dependencies.
if ! "$PY" -c "import nuitka, ordered_set, zstandard" >/dev/null 2>&1; then
  echo "Installing Nuitka build dependencies into venv..."
  "$PY" -m pip install --disable-pip-version-check \
    "nuitka==4.4.4" \
    "ordered-set==4.1.0" \
    "zstandard==0.23.0"
fi

# Linux: ensure patchelf is available.
if [ "$IS_WINDOWS" = "0" ]; then
  if ! command -v patchelf >/dev/null 2>&1 && [ ! -x "$VENV_BIN/patchelf" ]; then
    echo "Installing patchelf into venv..."
    "$PY" -m pip install --disable-pip-version-check "patchelf==0.19.3.0"
  fi

  export PATH="$VENV_BIN:$PATH"
fi

VERSION="$("$PY" -c 'import tui_core; print(tui_core.VERSION)')"

OUT="$ROOT/release/$VERSION/$PLATFORM"
BUILD="$ROOT/outputs/build_nuitka/$PLATFORM"

mkdir -p "$OUT" "$BUILD"

SCRIPTS=(generate manage tui term_image)
FILES=()

# Include package metadata required by importlib.metadata.
# Some dependencies vary with platform or release (for example sniffio may
# or may not be present depending on the installed anyio/httpx versions), and
# Nuitka fails hard if metadata is requested for a missing distribution.  Ask
# the build venv which requested names are actually installed and include
# metadata only for those.
metadata_args_for() {
  local dists=()
  case "$1" in
    generate)
      dists=(
        accelerate anyio certifi charset-normalizer diffusers
        filelock fsspec h11 hf-xet httpcore httpx huggingface_hub idna Jinja2
        MarkupSafe mpmath networkx numpy packaging pillow psutil Pygments
        PyYAML regex requests rich safetensors sentencepiece sniffio sympy
        tokenizers torch tqdm transformers typing_extensions urllib3 zstandard
      )
      ;;
    manage)
      dists=(
        certifi charset-normalizer filelock hf-xet huggingface_hub idna numpy
        pillow PyYAML requests tqdm typing_extensions urllib3 zstandard
      )
      ;;
    *)
      return 0
      ;;
  esac

  "$PY" - "${dists[@]}" <<'PYTHON'
import importlib.metadata
import sys


def normalize(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")


installed = set()
for distribution in importlib.metadata.distributions():
    name = distribution.metadata.get("Name")
    if name:
        installed.add(normalize(name))

for requested in sys.argv[1:]:
    if normalize(requested) in installed:
        print(requested)
PYTHON
}

for name in "${SCRIPTS[@]}"; do
  echo "=== Building $name (v$VERSION, $PLATFORM) ==="

  NUITKA_ARGS=(
    --onefile
    --output-dir="$BUILD"
    --output-filename="$name"
    --remove-output
    --assume-yes-for-downloads
    --report="$BUILD/${name}-report.xml"
  )

  while IFS= read -r dist; do
    [ -n "$dist" ] && NUITKA_ARGS+=("--include-distribution-metadata=$dist")
  done < <(metadata_args_for "$name")

  "$PY" -m nuitka "${NUITKA_ARGS[@]}" "$name.py"

  BINARY="$BUILD/$name$EXE"

  if [ ! -f "$BINARY" ]; then
    echo "ERROR: Nuitka did not produce expected binary: $BINARY" >&2
    exit 1
  fi

  cp "$BINARY" "$OUT/$name$EXE"
  FILES+=("$name$EXE")
done

# Generate SHA256 checksums.
(
  cd "$OUT"

  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${FILES[@]}" > SHA256SUMS
  else
    "$PY" - "${FILES[@]}" <<'PYTHON'
import hashlib
import sys

lines = []

for name in sys.argv[1:]:
    with open(name, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    lines.append(f"{digest}  {name}")

with open("SHA256SUMS", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
PYTHON
  fi

  echo "Built release v$VERSION ($PLATFORM) in $OUT:"
  ls -lh "${FILES[@]}" SHA256SUMS
)

echo "Build completed successfully: $OUT"
