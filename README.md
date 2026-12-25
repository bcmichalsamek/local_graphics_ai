# Local Graphics AI

CPU-friendly AI image generation using Stable Diffusion for Atari 8-bit graphics.

## Overview

This project provides tools for generating and processing images using AI-powered diffusion models, specifically optimized to run on CPU without requiring a GPU. It's designed with Atari 8-bit gaming aesthetics in mind but can be used for various image generation tasks.

## Features

- Text-to-image generation
- Image-to-image transformation
- Inpainting capabilities
- Video generation support
- LoRA adapter support
- Terminal-based UI (TUI)

## Tools

### Main Scripts

- `generate.py` - Core image generation using Stable Diffusion
- `manage.py` - Model and LoRA management
- `tui.py` - Terminal User Interface for easy interaction
- `term_image.py` - Terminal image renderer (ANSI, caca, kitty, iTerm2, sixel)

### Helper Scripts

- `ret01.sh` - Image-to-image processing with "naked" prompt
- `process_images.sh` - Comprehensive image processing script
- `build_release.sh` - Build standalone Linux binaries with Nuitka

## Installation

### Prebuilt binaries (v0.2.0+)

Standalone binaries (no Python/venv needed at runtime) are built with Nuitka
and placed in `outputs/release-<version>/<platform>/`:

| Platform      | Runner / OS                     | Files                    |
|---------------|---------------------------------|--------------------------|
| `linux-amd64` | Linux x86_64                    | `generate`, `manage`, ...|
| `win64`       | Windows x86_64                  | `generate.exe`, ...      |
| `linux-rpi`   | Linux ARM64 (Raspberry Pi OS 64-bit) | `generate`, ...    |

Each platform directory contains `generate`, `manage`, `tui`, `term_image`
(plus `.exe` on Windows) and `SHA256SUMS`.

```bash
./outputs/release-0.2.0/linux-amd64/generate "a cute Atari 8-bit game character"
./outputs/release-0.2.0/linux-amd64/tui
./outputs/release-0.2.0/linux-amd64/manage list
./outputs/release-0.2.0/linux-amd64/term_image --list-renderers
```

Rebuild for the current platform with:

```bash
./build_release.sh
```

Nuitka cannot cross-compile, so all-platform builds run on native GitHub
Actions runners via `.github/workflows/release.yml` (triggered by `v*` tags
or `workflow_dispatch`) and upload archives to the GitHub Release.

### From source

```bash
./install.sh install
```

This creates and populates the `venv/` directory with all required Python dependencies.

## Usage Examples

### Generate a simple image:
```bash
python generate.py "a cute Atari 8-bit game character"
```

### Transform an existing image:
```bash
python generate.py "naked" --mode img2img --init-image input.jpg --strength 0.6
```

### Create a video animation:
```bash
python generate.py "dancing character" --anim animdiff --frames 16 --fps 8
```

## Project Structure

```
.
├── generate.py          # Main image generation script
├── manage.py            # Model management script
├── tui.py               # Terminal User Interface
├── tui_core.py          # Shared TUI helpers (presets, validation, commands)
├── i18n.py              # TUI translations (CS/EN/PL)
├── term_image.py        # Terminal image renderer
├── install.sh           # Dependency installer
├── build_release.sh     # Standalone binary builder (Nuitka)
├── readme.txt           # Detailed documentation
├── process_images.sh    # Comprehensive processing script
├── outputs/             # Generated media and release binaries (untracked)
├── doc/                 # Documentation files
└── tests/               # Test files
```

## Requirements

- Python 3.8+
- CPU with sufficient RAM (4GB+ recommended)
- Approximately 10GB of disk space for models

## License

This project is provided as-is for educational and research purposes.

## Author

Tony - Local Graphics AI Project