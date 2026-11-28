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

tui_pkgs=(
  textual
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
  echo "  tui       Dependencies for the Textual TUI (tui.py)"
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

install_pkgs() {
  local label="$1"
  shift
  echo "Installing $label dependencies..."
  venv_pip install "$@"
}

check_pkgs() {
  local label="$1"
  shift
  echo "Checking $label dependencies..."
  for pkg in "$@"; do
    iname="${import_names[$pkg]:-$pkg}"
    if "$VENV_DIR/bin/python" -c "import importlib; importlib.import_module('$iname')" 2>/dev/null; then
      echo "  [OK] $pkg"
    else
      echo "  [MISSING] $pkg"
    fi
  done
}

uninstall_pkgs() {
  local label="$1"
  shift
  echo "Uninstalling $label dependencies..."
  venv_pip uninstall -y "$@"
}

upgrade_pkgs() {
  local label="$1"
  shift
  echo "Upgrading $label dependencies..."
  venv_pip install --upgrade "$@"
}

info_pkgs() {
  local label="$1"
  shift
  echo "$label dependencies:"
  for pkg in "$@"; do
    ver="$("$VENV_DIR/bin/pip" show "$pkg" 2>/dev/null | grep -i "^Version:" | awk '{print $2}')"
    if [ -n "$ver" ]; then
      echo "  $pkg == $ver"
    else
      echo "  $pkg (not installed)"
    fi
  done
}

cmd_install() {
  local target="${1:-all}"
  case "$target" in
    all)
      install_pkgs imggen "${imggen_pkgs[@]}"
      install_pkgs tui "${tui_pkgs[@]}"
      ;;
    imggen) install_pkgs imggen "${imggen_pkgs[@]}" ;;
    tui)    install_pkgs tui "${tui_pkgs[@]}" ;;
    *) echo "Unknown target: $target"; exit 1 ;;
  esac
}

cmd_check() {
  local target="${1:-all}"
  case "$target" in
    all)
      check_pkgs imggen "${imggen_pkgs[@]}"
      check_pkgs tui "${tui_pkgs[@]}"
      ;;
    imggen) check_pkgs imggen "${imggen_pkgs[@]}" ;;
    tui)    check_pkgs tui "${tui_pkgs[@]}" ;;
    *) echo "Unknown target: $target"; exit 1 ;;
  esac
}

cmd_uninstall() {
  local target="${1:-all}"
  case "$target" in
    all)
      uninstall_pkgs imggen "${imggen_pkgs[@]}"
      uninstall_pkgs tui "${tui_pkgs[@]}"
      ;;
    imggen) uninstall_pkgs imggen "${imggen_pkgs[@]}" ;;
    tui)    uninstall_pkgs tui "${tui_pkgs[@]}" ;;
    *) echo "Unknown target: $target"; exit 1 ;;
  esac
}

cmd_upgrade() {
  local target="${1:-all}"
  case "$target" in
    all)
      upgrade_pkgs imggen "${imggen_pkgs[@]}"
      upgrade_pkgs tui "${tui_pkgs[@]}"
      ;;
    imggen) upgrade_pkgs imggen "${imggen_pkgs[@]}" ;;
    tui)    upgrade_pkgs tui "${tui_pkgs[@]}" ;;
    *) echo "Unknown target: $target"; exit 1 ;;
  esac
}

cmd_info() {
  local target="${1:-all}"
  echo "Project: local_graphics_ai"
  echo "Virtual env: $VENV_DIR"
  echo "Python: $($PYTHON --version 2>&1)"
  echo ""
  case "$target" in
    all)
      info_pkgs imggen "${imggen_pkgs[@]}"
      echo ""
      info_pkgs tui "${tui_pkgs[@]}"
      ;;
    imggen) info_pkgs imggen "${imggen_pkgs[@]}" ;;
    tui)    info_pkgs tui "${tui_pkgs[@]}" ;;
    *) echo "Unknown target: $target"; exit 1 ;;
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
