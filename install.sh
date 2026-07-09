#!/usr/bin/env bash
set -euo pipefail

VENV_DIR="$(cd "$(dirname "$0")" && pwd)/venv"
PYTHON="python3"

imggen_pkgs=(
  torch
  diffusers
  transformers
  accelerate
  pillow
  huggingface_hub
  sentencepiece
  safetensors
  tqdm
)

# pip package name -> Python import name mapping (only needed when they differ)
declare -A import_names=(
  [pillow]=PIL
)

usage() {
  echo "Usage: $(basename "$0") <cmd> [what]"
  echo ""
  echo "Commands:"
  echo "  install   Install dependencies"
  echo "  check     Verify dependencies are installed"
  echo "  uninstall Remove dependencies"
  echo "  upgrade   Upgrade dependencies"
  echo "  info      Show dependency info"
  echo ""
  echo "Targets (what):"
  echo "  all       Operate on all targets (default)"
  echo "  imggen    Dependencies for image generation (generate.py)"
  exit 1
}

ensure_venv() {
  if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    $PYTHON -m venv "$VENV_DIR"
  fi
}

venv_pip() {
  ensure_venv
  "$VENV_DIR/bin/pip" "$@"
}

cmd_install() {
  local target="${1:-all}"
  case "$target" in
    all|imggen)
      echo "Installing imggen dependencies..."
      venv_pip install "${imggen_pkgs[@]}"
      ;;
    *)
      echo "Unknown target: $target"
      exit 1
      ;;
  esac
}

cmd_check() {
  local target="${1:-all}"
  case "$target" in
    all|imggen)
      echo "Checking imggen dependencies..."
      for pkg in "${imggen_pkgs[@]}"; do
        iname="${import_names[$pkg]:-$pkg}"
        if "$VENV_DIR/bin/python" -c "import importlib; importlib.import_module('$iname')" 2>/dev/null; then
          echo "  [OK] $pkg"
        else
          echo "  [MISSING] $pkg"
        fi
      done
      ;;
    *)
      echo "Unknown target: $target"
      exit 1
      ;;
  esac
}

cmd_uninstall() {
  local target="${1:-all}"
  case "$target" in
    all|imggen)
      echo "Uninstalling imggen dependencies..."
      venv_pip uninstall -y "${imggen_pkgs[@]}"
      ;;
    *)
      echo "Unknown target: $target"
      exit 1
      ;;
  esac
}

cmd_upgrade() {
  local target="${1:-all}"
  case "$target" in
    all|imggen)
      echo "Upgrading imggen dependencies..."
      venv_pip install --upgrade "${imggen_pkgs[@]}"
      ;;
    *)
      echo "Unknown target: $target"
      exit 1
      ;;
  esac
}

cmd_info() {
  local target="${1:-all}"
  echo "Project: local_graphics_ai"
  echo "Virtual env: $VENV_DIR"
  echo "Python: $($PYTHON --version 2>&1)"
  echo ""
  case "$target" in
    all|imggen)
      echo "imggen dependencies:"
      for pkg in "${imggen_pkgs[@]}"; do
        ver="$("$VENV_DIR/bin/pip" show "$pkg" 2>/dev/null | grep -i "^Version:" | awk '{print $2}')"
        if [ -n "$ver" ]; then
          echo "  $pkg == $ver"
        else
          echo "  $pkg (not installed)"
        fi
      done
      ;;
    *)
      echo "Unknown target: $target"
      exit 1
      ;;
  esac
}

cmd="${1:-}"
what="${2:-all}"

case "$cmd" in
  install)   cmd_install "$what" ;;
  check)     cmd_check "$what" ;;
  uninstall) cmd_uninstall "$what" ;;
  upgrade)   cmd_upgrade "$what" ;;
  info)      cmd_info "$what" ;;
  *)         usage ;;
esac
