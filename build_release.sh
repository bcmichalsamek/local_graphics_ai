#!/usr/bin/env bash
# Build standalone release binaries with Nuitka (Python -> C -> native ELF/PE).
#
# Supported targets (build on the target OS/arch; Nuitka does not cross-compile):
#   linux-amd64   Linux x86_64
#   win64         Windows x86_64 (.exe)
#   linux-rpi     Linux ARM64 / aarch64 (Raspberry Pi OS 64-bit)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

detect_platform() {
  local os arch
  os="$(uname -s)"
  arch="$(uname -m)"
  case "$os" in
    MINGW*|MSYS*|CYGWIN*) echo "win64" ;;
    Linux*)
      case "$arch" in
        x86_64|amd64) echo "linux-amd64" ;;
        aarch64|arm64) echo "linux-rpi" ;;
        armv7l|armv6l) echo "linux-rpi-armv7" ;;
        *) echo "linux-$arch" ;;
      esac
      ;;
    Darwin*)
      case "$arch" in
        arm64) echo "macos-arm64" ;;
        *) echo "macos-$arch" ;;
      esac
      ;;
    *) echo "unknown-$(echo "$os" | tr '[:upper:]' '[:lower:]')-$arch" ;;
  esac
}

PLATFORM="${PLATFORM:-$(detect_platform)}"
VENV="${VENV:-$ROOT/venv}"

case "$PLATFORM" in
  win64)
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
PIP="$VENV_BIN/pip$EXE"

if [ ! -x "$PY" ]; then
  echo "Missing venv at $VENV. Run: ./install.sh install all" >&2
  exit 1
fi

# Nuitka build dependencies (bundled into the venv, not required at runtime).
if ! "$PY" -c "import nuitka, ordered_set, zstandard" >/dev/null 2>&1; then
  echo "Installing Nuitka build dependencies into venv..."
  "$PIP" install --disable-pip-version-check \
    "nuitka==4.4.4" "ordered-set==4.1.0" "zstandard==0.23.0"
fi
if [ "$IS_WINDOWS" = "0" ] && ! command -v "$VENV_BIN/patchelf" >/dev/null 2>&1; then
  echo "Installing patchelf into venv..."
  "$PIP" install --disable-pip-version-check "patchelf==0.19.3.0"
fi
if [ "$IS_WINDOWS" = "0" ]; then
  export PATH="$VENV_BIN:$PATH"
fi

VERSION="$("$PY" -c 'import tui_core; print(tui_core.VERSION)')"
OUT="$ROOT/release/$VERSION/$PLATFORM"
BUILD="$ROOT/outputs/build_nuitka/$PLATFORM"
mkdir -p "$OUT" "$BUILD"

SCRIPTS=(generate manage tui term_image)
FILES=()

# Nuitka onefile does not bundle .dist-info directories automatically. Packages
# such as diffusers, transformers, accelerate and torch read package versions
# through importlib.metadata at import time, so include the metadata for the
# distributions they depend on. (metadata must only be requested for packages
# whose modules are actually part of that binary)
metadata_args_for() {
  case "$1" in
    generate)
      printf '%s\n' \
        accelerate anyio certifi charset-normalizer diffusers exceptiongroup \
        filelock fsspec h11 hf-xet httpcore httpx huggingface_hub idna Jinja2 \
        MarkupSafe mpmath networkx numpy packaging pillow psutil Pygments \
        PyYAML regex requests rich safetensors sentencepiece sniffio sympy \
        tokenizers torch tqdm transformers typing_extensions urllib3 zstandard
      ;;
    manage)
      printf '%s\n' \
        certifi charset-normalizer filelock hf-xet huggingface_hub idna numpy \
        pillow PyYAML requests tqdm typing_extensions urllib3 zstandard
      ;;
    *)
      ;;
  esac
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
  cp "$BUILD/$name$EXE" "$OUT/$name$EXE"
  FILES+=("$name$EXE")
done

(
  cd "$OUT"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${FILES[@]}" > SHA256SUMS
  else
    "$PY" - "${FILES[@]}" <<'PY'
import hashlib, sys
lines = []
for name in sys.argv[1:]:
    with open(name, "rb") as f:
        lines.append("%s  %s" % (hashlib.sha256(f.read()).hexdigest(), name))
with open("SHA256SUMS", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
PY
  fi
  echo "Built release v$VERSION ($PLATFORM) in $OUT:"
  ls -lh "${FILES[@]}" SHA256SUMS
)
