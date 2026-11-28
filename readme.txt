==============================================================================
LOCAL GRAPHICS AI
==============================================================================

Author: tony
Version: 0.2.0

CPU-friendly AI image generation using Stable Diffusion.

==============================================================================
1.  TOOLS
==============================================================================

  generate.py   Text-to-image, image-to-image, inpainting, and video
                generation via Stable Diffusion. Runs entirely on CPU.

  manage.py     Search, install, uninstall, list, and inspect HuggingFace
                models and LoRA adapters. See doc/manage.txt for details.

  tui.py        Textual terminal UI with switchable workspaces, CS/EN/PL
                interface, async generation, and terminal image previews.
                See doc/tui.txt for details.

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
  --upscale     Upscale output by Nx using Lanczos (e.g. --upscale 2)
  --lora        LoRA adapter path or HF repo ID
  --lora-scale  LoRA blend strength (0-1, default 0.8)
  --unsafe      Disable safety checker (required for NSFW)

See doc/usage.txt for complete documentation.

================================================================================
4.  TUI (tui.py)
================================================================================

  ./venv/bin/python tui.py --lang cs

Two workspaces: Simple image generator and Simple image2image.
Languages: Czech, English, Polish.
Minimal controls: preset, prompt, negative prompt, size, model, steps
(+ init image and strength for img2img).

  Ctrl+1 / Ctrl+2   switch workspace
  Ctrl+L            cycle language
  Ctrl+R            cycle terminal renderer
  Ctrl+P            render current image with the native terminal protocol
  Ctrl+Q            quit

Terminal preview supports ANSI truecolor, caca/chafa, kitty graphics, iTerm2
inline images, and sixel. See doc/tui.txt for details.
