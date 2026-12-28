==============================================================================
LOCAL GRAPHICS AI
==============================================================================

Author: tony
Version: 0.2.0

CPU-friendly AI image generation using Stable Diffusion.

==============================================================================
1.  TOOLS
==============================================================================

  generate.py   Text-to-image, image-to-image, inpainting, video, and comic
                panel batch generation via Stable Diffusion. Runs on CPU.

  manage.py     Search, install, uninstall, list, and inspect HuggingFace
                models and LoRA adapters. See doc/manage.txt for details.

  tui.py        Textual terminal UI with four Zen workspaces (Image,
                Image->Image, Comic, Video), CS/EN/PL interface, async
                generation, and terminal image previews. See doc/tui.txt.

  comic_core.py Comic storyboard planning, panel layouts, caption/speech
                lettering, and portrait page composition.

  term_image.py Standalone terminal image renderer: ANSI truecolor, caca,
                kitty graphics, iTerm2 inline images, and sixel.

==============================================================================
2.  INSTALLATION
==============================================================================

  ./install.sh install all

This creates (or reuses) the venv/ directory and installs all required
Python packages (torch, diffusers, transformers, accelerate, pillow, textual,
etc.).

Commands:
  install   Install dependencies
  check     Verify all dependencies are present
  uninstall Remove dependencies
  upgrade   Upgrade to latest compatible versions
  info      Show installed versions

Targets:
  all       All tool dependencies (default)
  imggen    Dependencies for generate.py
  tui       Dependencies for tui.py (textual)

2.1  PREBUILT BINARIES (0.2.0+)
------------------------------------------------------------------------------

Version 0.2.0 is the first release with standalone release binaries
compiled with Nuitka (Python -> C -> native ELF/PE). They run without Python
or venv/ at runtime (model downloads still go to the HuggingFace cache as
usual; video output still needs ffmpeg).

Supported targets, built on native OS/arch runners:

  linux-x86_64    Linux x86_64             generate, manage, tui, term_image
  windows-x86_64  Windows x86_64           generate.exe, manage.exe, ...
  linux-arm64     Linux ARM64 / aarch64    generate, manage, tui, term_image
                  (Raspberry Pi OS 64-bit)
  linux-armv7     Linux ARMv7              manual build only

Built binaries are written to release/<version>/<platform>/ and tracked
in git (release files are the only exception to the ignored directories):

  release/0.2.0/linux-x86_64/generate     generate.py CLI (~236 MB, Git LFS)
  release/0.2.0/linux-x86_64/manage       manage.py CLI
  release/0.2.0/linux-x86_64/tui          tui.py Textual TUI
  release/0.2.0/linux-x86_64/term_image   term_image.py renderer
  release/0.2.0/linux-x86_64/SHA256SUMS   checksums

The generate binary exceeds GitHub's 100 MB tracked-file limit, so
release/**/generate* is stored with Git LFS (see .gitattributes). The three
smaller binaries and SHA256SUMS are regular git files.

Getting the binaries:

  - Download local-graphics-ai-0.2.0-linux-x86_64.tar.gz,
    local-graphics-ai-0.2.0-windows-x86_64.zip, or
    local-graphics-ai-0.2.0-linux-arm64.tar.gz from GitHub Releases.
  - Or clone with Git LFS installed first:

      git lfs install
      git clone https://github.com/bcmichalsamek/local-graphics-ai.git
      cd local-graphics-ai
      git lfs pull

    Without git-lfs the generate file is only a pointer; if it starts with
    "version https://git-lfs.github.com/spec/v1", run git lfs install and
    git lfs pull to fetch the actual binary.

Verify checksums after downloading or cloning:

  cd release/0.2.0/linux-x86_64 && sha256sum -c SHA256SUMS

Examples (Linux x86_64):

  ./release/0.2.0/linux-x86_64/generate "a cat wearing a hat" --output cat.png
  ./release/0.2.0/linux-x86_64/tui
  ./release/0.2.0/linux-x86_64/manage list model
  ./release/0.2.0/linux-x86_64/term_image --list-renderers

Rebuild the binaries for the current platform with:

  ./build_release.sh

The script installs pinned Nuitka build dependencies (nuitka 4.4.4) into
venv/ if missing, builds fresh binaries into release/<version>/<platform>/,
writes Nuitka reports to outputs/build_nuitka/<platform>/, and regenerates
SHA256SUMS. Run "git lfs install" once per clone before committing rebuilt
binaries so generate goes through LFS.

Nuitka does not cross-compile. All-platform releases are built by the GitHub
Actions workflow .github/workflows/release.yml on native runners
(ubuntu-22.04, windows-latest, ubuntu-24.04-arm) on v* tags or manual
dispatch, and uploaded as archives to the GitHub Release.

==============================================================================
3.  USAGE (generate.py)
==============================================================================

  python generate.py "your prompt" [options]

Modes:
  generate (default)   Text-to-image
  img2img              Generate variations from an input image
  inpaint              Repaint a masked area

Examples:
  python generate.py "a cat wearing a hat"
  python generate.py "fantasy landscape, mountains" --steps 30
  python generate.py "portrait" --model Lykon/dreamshaper-8 --neg "blurry"
  python generate.py "naked woman" --style porn
  python generate.py "make it oil painting" --mode img2img --init-image photo.jpg
  python generate.py "replace car with bike" --mode inpaint --init-image scene.jpg --mask mask.png
  python generate.py "animation" --frames 12 --morph "getting closer" --fps 8 --output video.mp4
  python generate.py "comic panels" --panel-prompts job.json --output outputs/comic/page.png

Key options:
  --mode        Pipeline: generate, img2img, inpaint (default: generate)
  --init-image  Input image path (required for img2img and inpaint)
  --mask        Mask image path (required for inpaint)
  --strength    How much to transform (0-1, default 0.7)
  --style       Preset: fast, realistic, porn, anime, fantasy, big (SDXL), big2 (PixArt), big3 (Kandinsky)
  --model       HuggingFace model ID (default: segmind/tiny-sd)
  --steps       Denoising steps (default: 25)
  --guidance    Prompt adherence (default: 7.0, range 1-15)
  --neg         Negative prompt (what to avoid)
  --size        WxH or single number for square (overrides --width/--height)
  --width       Width in pixels (default: 512)
  --height      Height in pixels (default: 512)
  --seed        Reproducibility seed
  --frames      Frame count (>1 enables video mode)
  --morph       Text appended each frame for animation
  --fps         Video framerate (default: 8)
  --anim        Animation method: frames (slideshow, default) or animdiff (AnimateDiff, smooth)
  --panel-prompts JSON file with panel prompts for comic batch generation
  --upscale     Upscale output by Nx using Lanczos (e.g. --upscale 2)
  --lora        LoRA adapter path or HF repo ID
  --lora-scale  LoRA blend strength (0-1, default 0.8)
  --unsafe      Disable safety checker (required for NSFW)

See doc/usage.txt for complete documentation.

================================================================================
4.  TUI (tui.py)
================================================================================

  ./venv/bin/python tui.py --lang cs

Four Zen workspaces:
  Image          text-to-image with prompt, preset, size, model, steps
  Image->Image   img2img with input image and strength
  Comic          story idea -> portrait comic page (panel count/preset;
                 optional script, layout, captions/speech in Advanced)
  Video          prompt -> short .mp4 (gentle frames/morph by default;
                 Smooth AnimateDiff is an explicit option)

Languages: Czech, English, Polish.

  Ctrl+1 / Ctrl+2 / Ctrl+3 / Ctrl+4   switch workspace
  Ctrl+L                              cycle language
  Ctrl+R                              cycle terminal renderer
  Ctrl+P                              render current image with native protocol
  Ctrl+Q                              quit

Terminal preview supports ANSI truecolor, caca/chafa, kitty graphics, iTerm2
inline images, and sixel. Video preview cycles through generated frames.
Comic panels are generated in one model load via `generate.py
--panel-prompts`, then composed into page.png with captions/speech bubbles.

Video output must use a video extension such as .mp4; stale frames are
removed before each run and a failed ffmpeg stitch keeps the frames and exits
non-zero. Terminal demo GIF captures live in webimg/ (see README.md and
webimg/README.md). See doc/tui.txt for details.
