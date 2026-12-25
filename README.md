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

### Helper Scripts

- `ret01.sh` - Image-to-image processing with "naked" prompt
- `process_images.sh` - Comprehensive image processing script

## Installation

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
├── install.sh           # Installation script
├── readme.txt           # Detailed documentation
├── ret01.jpg            # Sample input image 1
├── ret02.jpg            # Sample input image 2
├── ret01.sh             # Processing script for ret01.jpg
├── process_images.sh    # Comprehensive processing script
├── venv/                # Python virtual environment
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