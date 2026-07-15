==============================================================================
LOCAL GRAPHICS AI
==============================================================================

Author: tony
Version: 0.1.1

CPU-friendly AI image generation using Stable Diffusion.

==============================================================================
1.  TOOLS
==============================================================================

  generate.py   Text-to-image, image-to-image, inpainting, and video
                generation via Stable Diffusion. Runs entirely on CPU.

==============================================================================
2.  INSTALLATION
==============================================================================

  ./install.sh install all

This creates (or reuses) the venv/ directory and installs all required
Python packages (torch, diffusers, transformers, accelerate, pillow, etc.).

Commands:
  install   Install dependencies
  check     Verify all dependencies are present
  uninstall Remove dependencies
  upgrade   Upgrade to latest compatible versions
  info      Show installed versions

Targets:
  all       All tool dependencies (default)
  imggen    Dependencies for generate.py only (currently same as all)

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
