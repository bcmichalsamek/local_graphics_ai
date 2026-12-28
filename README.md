# Local Graphics AI

[![Release](https://img.shields.io/badge/release-v0.2.0-blue.svg)](https://github.com/bcmichalsamek/local-graphics-ai/releases)
[![Python](https://img.shields.io/badge/python-3.8%2B-3776AB.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platforms-linux--x86_64%20%7C%20windows--x86_64%20%7C%20linux--arm64-lightgrey.svg)](#prebuilt-binaries)

CPU-friendly local AI image and short-video generation using Stable Diffusion
and HuggingFace Diffusers. Runs entirely on CPU — no GPU required (SDXL,
PixArt, Kandinsky, Flux, SD 3.x and other larger families can be used on
machines with more RAM/GPU).

Includes a full CLI, an interactive Textual terminal UI, terminal image
preview rendering, model/LoRA management, and standalone release binaries
compiled with Nuitka.

## Features

- **Text-to-image** generation with SD 1.x, SDXL, PixArt-Sigma, Kandinsky 3.1, and other Diffusers pipelines
- **Image-to-image** and **inpainting** (`--mode img2img` / `inpaint`)
- **Style presets** — `fast`, `realistic`, `anime`, `fantasy`, `porn`, `big` (SDXL), `big2` (PixArt-Sigma), `big3` (Kandinsky 3.1)
- **LoRA adapters** — character/style/pose LoRAs from HuggingFace or local files
- **Video / animation** — `.mp4` output (with extension validation), CPU-friendly `frames` mode for gentle motion/morphing by default, and explicit `--anim animdiff` for smooth AnimateDiff motion (SD 1.x)
- **Comic pages** — one portrait page from a story idea: smart panel prompts/layouts (1, 2, 3, 4, or 6 panels), optional captions/speech bubbles, and `--panel-prompts job.json` batch generation that reuses one model load
- **Upscaling** (`--upscale N`), seeds, negative prompts, custom sizes
- **Textual TUI** (`tui.py`) — four Zen workspaces (`Image`, `Image→Image`, `Comic`, `Video`), CS/EN/PL UI, async generation, cancellation, live preview, and frame-cycling video previews
- **Terminal renderer** (`term_image.py`) — ANSI truecolor, caca/chafa, kitty graphics, iTerm2 inline images, sixel
- **Model manager** (`manage.py`) — search, install, list, inspect, remove HuggingFace models and LoRAs
- **Standalone binaries** — `generate`, `manage`, `tui`, `term_image` compiled with Nuitka for Linux x86_64, Windows x86_64, and Linux ARM64 (Raspberry Pi OS 64-bit)

## Screenshots and demos

Terminal demo GIFs live in [`webimg/`](webimg/). Use these filenames when
adding captures so the documentation stays in sync:

| Demo | File | Shows |
|------|------|-------|
| TUI tour | `webimg/tui-demo.gif` | The four-tab Textual UI: `Image`, `Image→Image`, `Comic`, and `Video` |
| CLI workflow | `webimg/cli-demo.gif` | `generate.py` image/video output and `--panel-prompts` comic batch generation |
| Terminal caca | `webimg/caca-demo.gif` | `--renderer caca` previews in the TUI and `term_image.py --renderer caca` |
| Image viewer | `webimg/image-viewer-demo.gif` | `term_image.py` and TUI `Ctrl+P` native terminal image viewing (ANSI/kitty/iTerm2/sixel) |

See [`webimg/README.md`](webimg/README.md) for suggested recording commands.

## Prebuilt binaries (v0.2.0+)

Version **0.2.0** is the first release shipping standalone binaries. They do
not need Python or a venv at runtime; model weights are downloaded on first
use into `~/.cache/huggingface/hub`.

| Platform | Target | Runner | Files |
|----------|--------|--------|-------|
| `linux-x86_64` | Linux x86_64 | `ubuntu-22.04` | `generate`, `manage`, `tui`, `term_image` |
| `windows-x86_64` | Windows x86_64 | `windows-latest` | `generate.exe`, `manage.exe`, `tui.exe`, `term_image.exe` |
| `linux-arm64` | Linux ARM64 / aarch64 (Raspberry Pi OS 64-bit) | `ubuntu-24.04-arm` | `generate`, `manage`, `tui`, `term_image` |

Tracked local builds live in `release/<version>/<platform>/` with
`SHA256SUMS`. Cross-platform builds are produced by
[`.github/workflows/release.yml`](.github/workflows/release.yml) on native
runners (Nuitka does not cross-compile) and attached to GitHub Releases as:

- `local-graphics-ai-0.2.0-linux-x86_64.tar.gz`
- `local-graphics-ai-0.2.0-windows-x86_64.zip`
- `local-graphics-ai-0.2.0-linux-arm64.tar.gz`

### Download or clone with Git LFS

The easiest way to get the binaries is to download the platform archive from
the [GitHub Releases](https://github.com/bcmichalsamek/local-graphics-ai/releases)
page — no Git or Git LFS required.

The `generate` binary is ~236 MB (the other three are 13–25 MB), so
`release/**/generate*` is stored in **Git LFS** (see `.gitattributes`); the
smaller binaries are regular git files. To check out the repository with all
binaries:

```bash
# Install Git LFS once per machine, then clone normally
git lfs install
git clone https://github.com/bcmichalsamek/local-graphics-ai.git
cd local-graphics-ai
git lfs pull
```

If `release/0.2.0/linux-x86_64/generate` is a small text file starting with
`version https://git-lfs.github.com/spec/v1`, the LFS object was not fetched;
run `git lfs install && git lfs pull` to materialize it. Without Git LFS the
source and the three smaller binaries are still usable.

Verify the downloads with the included checksums:

```bash
cd release/0.2.0/linux-x86_64 && sha256sum -c SHA256SUMS
```

```bash
# Linux x86_64 examples
./release/0.2.0/linux-x86_64/generate "a cute Atari 8-bit game character" --output hero.png
./release/0.2.0/linux-x86_64/tui
./release/0.2.0/linux-x86_64/manage list model
./release/0.2.0/linux-x86_64/term_image --list-renderers
```

> Video output (`--frames` / `--anim animdiff`) still requires `ffmpeg` on
> `PATH` (`apt install ffmpeg`). Model weights are not bundled in the binaries.

## From source

Requirements: Python 3.8+ (CI tests Python 3.11 and 3.12), ~10 GB disk for
models, 4 GB+ RAM recommended (CPU-only works; larger model families need
more RAM/GPU).

```bash
git clone https://github.com/bcmichalsamek/local-graphics-ai.git
cd local-graphics-ai
./install.sh install all
```

`install.sh` creates/uses `venv/` and installs dependencies:

| Command | Purpose |
|---------|---------|
| `./install.sh install [all\|imggen\|tui]` | Install dependencies |
| `./install.sh check [all\|imggen\|tui]` | Verify dependencies |
| `./install.sh upgrade [all\|imggen\|tui]` | Upgrade dependencies |
| `./install.sh info [all\|imggen\|tui]` | Show installed versions |
| `./install.sh uninstall [all\|imggen\|tui]` | Remove dependencies |

## Usage

### Generate an image

```bash
python generate.py "a cat wearing a hat"
python generate.py "fantasy landscape" --style fantasy --size 768x512
python generate.py "portrait" --model Lykon/dreamshaper-8 --neg "blurry, ugly"
python generate.py "cyberpunk city" --size 768x512 --seed 42 --upscale 2 --output city.png
```

### Image-to-image and inpainting

```bash
python generate.py "make it oil painting" --mode img2img \
  --init-image input.png --strength 0.6

python generate.py "replace car with bike" --mode inpaint \
  --init-image scene.png --mask mask.png
```

### LoRA adapters

```bash
python generate.py "portrait of a woman" --lora ntc-ai/SD-LoRA-test --lora-scale 0.7
python manage.py search lora "character"
python manage.py install lora some/lora-repo
```

### Comic pages

The TUI **Comic** tab is the quickest way to make a one-page comic: enter a
story idea, pick a panel count, and optionally expand **Advanced** for a
layout, per-panel script, captions/speech bubbles, model, steps, negative
prompt, and seed. The TUI writes `comic.json` and `job.json`, generates all
panels with one model load, and composes `page.png`.

For scripted panel generation, pass a JSON job file to `generate.py`:

```json
{
  "prompts": [
    "wide establishing shot of a small robot finding a lost star",
    "dramatic close-up as the robot lifts the star",
    "calm resolution, star glowing above the robot's home"
  ],
  "seed": 123456
}
```

```bash
python generate.py "comic panels" --panel-prompts job.json \
  --output outputs/comic/page.png --style anime --size 512x512
```

With an image extension such as `--output outputs/comic/page.png`, panels are
saved as `panel_01.png`, `panel_02.png`, ... in that directory. With a
directory-style output path, panels are saved into that directory instead.
The TUI's `comic_core.py` helper then lays out the panels, draws optional
caption boxes/speech bubbles, and writes the 1024×1536 portrait page.

### Video / animation

```bash
# CPU-friendly frames mode with gentle prompt morphing (all models)
python generate.py "dancing character" --frames 16 \
  --morph "gentle movement, slight motion" --fps 8 --output dance.mp4

# Smooth motion with AnimateDiff (SD 1.x models)
python generate.py "dancing character" --anim animdiff --frames 16 --fps 8 --output dance.mp4
```

Video output must use a video extension such as `.mp4`. Stale `frame_*.png`
files are removed before each run, parent directories are created
automatically, and a failed `ffmpeg` stitch exits non-zero while keeping the
generated frames.

In the TUI **Video** tab, the default is CPU-friendly `Gentle change`
(frames mode with a gentle morph phrase); `Smooth (AnimateDiff)` is an
explicit option for SD 1.x presets. After stitching, the preview cycles
through the generated frames.

### Terminal UI

```bash
python tui.py --lang en
./release/0.2.0/linux-x86_64/tui --lang en
```

Tabs: `Image`, `Image→Image`, `Comic`, `Video` — switch with the tabs or
`Ctrl+1`..`Ctrl+4`.

### Terminal image preview

```bash
python term_image.py --list-renderers
python term_image.py outputs/gallery_p02/dune_1.png --width 80 --height 40
```

### Manage models and LoRAs

```bash
python manage.py search model "stable diffusion"
python manage.py install model segmind/tiny-sd
python manage.py list model
python manage.py info model segmind/tiny-sd
python manage.py uninstall model segmind/tiny-sd
python manage.py clean
```

## Style presets

| Style | Model | Notes |
|-------|-------|-------|
| `fast` | `segmind/tiny-sd` | Default, CPU-friendly |
| `realistic` | `SG161222/Realistic_Vision_V5.1_noVAE` | Photorealistic |
| `porn` | `SG161222/Realistic_Vision_V5.1_noVAE` | Realistic NSFW (enables `--unsafe`) |
| `anime` | `nitrosocke/mo-di-diffusion` | Anime/manga |
| `fantasy` | `Lykon/dreamshaper-8` | Fantasy/artistic |
| `big` | `stabilityai/stable-diffusion-xl-base-1.0` | SDXL, ~7 GB |
| `big2` | `PixArt-alpha/PixArt-Sigma-XL-2-1024-MS` | PixArt-Sigma, ~6.5 GB |
| `big3` | `kandinsky-community/kandinsky-3.1` | Kandinsky 3.1, ~7 GB |

## Building release binaries

```bash
./build_release.sh
```

- Uses [Nuitka](https://nuitka.net/) to compile Python to C and then to a
  single native executable per CLI (`--onefile`).
- Detects the current platform (`linux-x86_64`, `windows-x86_64`,
  `linux-arm64`, `linux-armv7`) or accepts `PLATFORM=<target>`.
- Installs build tools (`nuitka`, `ordered-set`, `zstandard`, `patchelf` on
  Linux) into `venv/` if missing.
- Writes binaries and checksums to `release/<version>/<platform>/` and build
  reports to `outputs/build_nuitka/<platform>/`.
- Includes distribution metadata for the libraries that query package
  versions at import time (`diffusers`, `transformers`, `torch`, etc.).
- `release/**/generate*` is tracked with Git LFS. Run `git lfs install` once
  per clone before committing rebuilt binaries; the other binaries are small
  enough for regular git.

All-platform CI builds run on native GitHub Actions runners when a `v*` tag
is pushed (or via manual `workflow_dispatch`):

- `ubuntu-22.04` → `linux-x86_64`
- `windows-latest` → `windows-x86_64`
- `ubuntu-24.04-arm` → `linux-arm64` (ARM64)

> Building `generate` with Nuitka takes a long time (tens of minutes to a few
> hours depending on CPU cores), so CI release runs are intentionally kept on
> native runners and are best started with a tag or manual dispatch.

## Tests

```bash
./venv/bin/python -m unittest discover -s tests
```

## Documentation

- [`doc/usage.txt`](doc/usage.txt) — full usage guide (EN; CZ/HTML versions in `doc/`)
- [`doc/tui.txt`](doc/tui.txt) — Textual TUI guide
- [`doc/manage.txt`](doc/manage.txt) — model/LoRA manager
- [`doc/model_types.txt`](doc/model_types.txt) — supported model families
- [`doc/changelog.txt`](doc/changelog.txt) — version history
- [`doc/release_0.2.0.txt`](doc/release_0.2.0.txt) — 0.2.0 release notes
- [`webimg/README.md`](webimg/README.md) — suggested terminal GIF captures
- [`readme.txt`](readme.txt) — classic plain-text documentation

## Project structure

```
.
├── generate.py          # Image/video generation CLI
├── manage.py            # HuggingFace model/LoRA manager
├── tui.py               # Textual terminal UI (Image, Image→Image, Comic, Video)
├── tui_core.py          # Shared presets, validation, command builder
├── comic_core.py        # Comic storyboard, layouts, batch job, page composition
├── i18n.py              # CS/EN/PL translations
├── term_image.py        # Terminal image renderer
├── install.sh           # Dependency installer
├── build_release.sh     # Nuitka standalone binary builder
├── release/             # Tracked release binaries + checksums (generate in Git LFS)
├── .gitattributes       # Git LFS rules for release/**/generate*
├── webimg/              # Terminal demo GIF captures
├── doc/                 # Documentation
├── tests/               # Unit tests
├── .github/workflows/   # CI: tests + cross-platform release builds
├── outputs/             # Generated media (untracked)
├── output/ work/ input/ project/ local/  # Local working dirs (untracked)
└── venv/                # Python environment (untracked)
```

## Responsible use

This project includes NSFW style presets. Use it only with consent, in
compliance with applicable laws and the terms of the models you download.
Generated images/videos should be labelled as AI-generated where required.

## License

MIT — see [LICENSE](LICENSE).

## Author

Bc. Michal Samek, bc.michal.samek+that-strange-a+gmail+dot+com
