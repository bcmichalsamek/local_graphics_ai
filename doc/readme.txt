Generate images from text prompts using Stable Diffusion (CPU-friendly)

manage.py — companion tool for managing HuggingFace models and LoRAs.
See doc/manage.txt for full documentation.

tui.py — Textual terminal UI (CS/EN/PL) with four Zen workspaces (Image,
Image->Image, Comic, Video) and terminal image previews.  See doc/tui.txt.

term_image.py — standalone ANSI/caca/kitty/iTerm2/sixel image renderer.

Usage:
  python generate.py "your prompt" [options]

Modes:
  generate (default)   Text-to-image
  img2img              Generate variations from an input image  (--init-image)
  inpaint              Repaint masked area of an input image    (--init-image --mask)

Examples:
  python generate.py "a cat wearing a hat"
  python generate.py "fantasy landscape, mountains" --steps 30 --guidance 8
  python generate.py "portrait of a woman" --model Lykon/dreamshaper-8 --neg "blurry, ugly"
  python generate.py "cyberpunk city" --size 768x512 --seed 42 --output city.png
  python generate.py "portrait" --size 768 --model Lykon/dreamshaper-8
  python generate.py "naked woman" --style porn
  python generate.py "oil painting" --style fantasy
  python generate.py "make it oil painting" --mode img2img --init-image photo.jpg --strength 0.6
  python generate.py "replace car with bike" --mode inpaint --init-image scene.jpg --mask mask.png
  python generate.py "a paper boat" --frames 8 --morph "gentle movement, slight motion" --output boat.mp4
  python generate.py "comic panels" --panel-prompts job.json --output outputs/comic/page.png
  python tui.py --lang cs
  python tui.py --lang en --renderer caca
  python term_image.py image.png --renderer ansi
  # Terminal demo GIF captures live in webimg/ (see webimg/README.md).


Recommended models (best quality-to-speed for CPU):

  Tiny / Fast (<2GB, <30s per image):
    segmind/tiny-sd               -- 1.7GB, fastest, decent quality (default)
    nitrosocke/mo-di-diffusion    -- modern art style, ~1.5GB
    CompVis/stable-diffusion-v1-4 -- classic SD 1.4, ~1.8GB

  Medium / Balanced (2-5GB, 30-90s):
    Lykon/dreamshaper-8           -- excellent quality, versatile (~2.5GB)
    Lykon/dreamshaper-7           -- previous version, still great
    SG161222/Realistic_Vision_V5.1_noVAE  -- photorealistic, ~2.8GB

  Tips:
    --steps 20-30      Good default range
    --guidance 7-9     Higher = prompt adherence, lower = creativity
    --neg "blurry, ugly, deformed, low quality"  Improves output
    --seed 42          Reproduce same image
    --unsafe           Disable safety checker for unrestricted output
    --size 768x512     Set dimensions (WxH); single number = square
    --style porn       Quick preset: realistic NSFW (overrides --model/--unsafe)

  Note: Some models (stable-diffusion-v1-5, SDXL, etc.) require accepting
  terms on HuggingFace. Log in with: huggingface-cli login

All options:

Generate an image from a text prompt (CPU)

positional arguments:
  prompt                Text prompt

optional arguments:
  --mode {generate,img2img,inpaint}
                        Pipeline mode: generate, img2img, or inpaint (default:
                        generate)
  --init-image INIT_IMAGE
                        Input image path (required for img2img and inpaint)
  --mask MASK           Mask image path (required for inpaint). White = keep,
                        black = repaint
  --strength STRENGTH   How much to transform the image (0-1, default: 0.7).
                        Higher = more change
  --style {porn,realistic,anime,fantasy,fast,big,big2,big3}
                         Preset style (overrides --model/--unsafe). Choices:
                         porn Realistic NSFW (auto --unsafe) realistic
                         Photorealistic images anime Anime/manga style fantasy
                         Fantasy/artistic fast Fast, decent quality (default)
                         big SDXL high-res big2 PixArt-Sigma big3 Kandinsky 3.1
  --output OUTPUT       Output filename
  --panel-prompts PANEL_PROMPTS
                        JSON file with panel prompts for comic batch
                        generation
  --model MODEL         HuggingFace model ID (default: segmind/tiny-sd)
  --steps STEPS         Inference steps (default: 25, range: 10-50)
  --guidance GUIDANCE   Guidance scale (default: 7.0, range: 1-15)
  --neg NEG             Negative prompt (e.g. 'blurry, ugly, deformed')
  --size SIZE           Image size: WxH (e.g. 768x512) or N for square (e.g.
                        512). Overrides --width/--height
  --width WIDTH         Image width (default: 512)
  --height HEIGHT       Image height (default: 512)
  --seed SEED           Random seed for reproducibility
  --help                Show this help message
  --unsafe              Disable NSFW safety checker
  --frames FRAMES       Number of frames to generate (default: 1). >1 enables
                        video mode
  --morph MORPH         Text appended each frame to animate the prompt (e.g.
                        'turns into a dragon')
  --fps FPS             Frames per second for output video (default: 8)
  --anim {frames,animdiff}
                         Animation method (default: frames). animdiff = smooth
                         motion, SD 1.x only, requires motion adapter download.
  --upscale UPSCALE     Upscale output by Nx (Lanczos, e.g. --upscale 2)
  --lora LORA           LoRA adapter path or HF repo ID
  --lora-scale LORA_SCALE
                         LoRA blend strength (0-1, default: 0.8)
