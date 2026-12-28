import argparse
import json
import os
import re
import subprocess
import sys

from PIL import Image
from diffusers import DiffusionPipeline, StableDiffusionImg2ImgPipeline, StableDiffusionInpaintPipeline, AnimateDiffPipeline, MotionAdapter
import torch

def truncate_for_clip(prompt, tokenizer, max_length=None):
    if tokenizer is None:
        return prompt
    if max_length is None:
        max_length = getattr(tokenizer, 'model_max_length', 77)
    tokens = tokenizer(prompt, truncation=False, return_tensors="pt")
    n = tokens.input_ids.shape[1]
    if n > max_length:
        truncated = tokenizer.decode(tokens.input_ids[0, :max_length], skip_special_tokens=True)
        print(f"  [truncated prompt from {n} to {max_length} tokens]")
        return truncated
    return prompt

def parse_size(s):
    m = re.match(r'^(\d+)(?:x(\d+))?$', s)
    if not m:
        raise argparse.ArgumentTypeError(f"Invalid size '{s}'. Use format: WxH (e.g. 768x512) or N for square (e.g. 512)")
    w = int(m.group(1))
    h = int(m.group(2)) if m.group(2) else w
    return (w, h)

STYLES = {
    "porn":     {"model": "SG161222/Realistic_Vision_V5.1_noVAE", "unsafe": True,  "desc": "Realistic NSFW (auto --unsafe)"},
    "realistic":{"model": "SG161222/Realistic_Vision_V5.1_noVAE", "unsafe": False, "desc": "Photorealistic images"},
    "anime":    {"model": "nitrosocke/mo-di-diffusion",           "unsafe": False, "desc": "Anime/manga style"},
    "fantasy":  {"model": "Lykon/dreamshaper-8",                  "unsafe": False, "desc": "Fantasy/artistic"},
    "fast":     {"model": "segmind/tiny-sd",                      "unsafe": False, "desc": "Fast, decent quality (default)"},
    "big":      {"model": "stabilityai/stable-diffusion-xl-base-1.0", "unsafe": False, "desc": "SDXL high-res, dual CLIP, ~7GB"},
    "big2":     {"model": "PixArt-alpha/PixArt-Sigma-XL-2-1024-MS", "unsafe": False, "desc": "PixArt-Sigma T5 120tok, ~6.5GB"},
    "big3":     {"model": "kandinsky-community/kandinsky-3.1",       "unsafe": False, "desc": "Kandinsky 3.1 prior+decoder, ~7GB"},
}

STYLE_HELP = "\n".join(f"    {k:12s}  {v['desc']}" for k, v in STYLES.items())

MODEL_FAMILIES = """Use --lora PATH to load LoRA adapters (characters, styles, poses).
Examples: --lora ntc-ai/SD-LoRA-test --lora-scale 0.8

Use --anim animdiff --frames 16 for smooth video (AnimateDiff, SD 1.x only).

Model families supported:
  SD 1.x / 2.x   — CLIP 77tok, 2-5GB RAM, CPU-fast   [default, best for CPU]
  SDXL           — Dual CLIP ~154tok, 8-10GB RAM, CPU-slow
  SD 3.5 / 3     — T5+CLIP 256tok, 14+GB RAM, needs GPU
  Flux           — T5 512tok, 16+GB RAM, needs GPU
  LCM            — CLIP 77tok, 2-5GB RAM, CPU-fast (4-8 steps)
  PixArt         — T5 120tok, 6-8GB RAM, CPU-moderate
  Kandinsky      — CLIP+prior, 6-10GB RAM, CPU-moderate
  Sana           — Gemma 8ktok!, 4-6GB RAM, CPU-fast  [long prompts!]
See doc/model_types.txt for full details."""

USAGE = f"""Generate images from text prompts using Stable Diffusion / diffusion models

Usage:
  python generate.py "your prompt" [options]

Modes:
  generate (default)   Text-to-image
  img2img              Generate variations from an input image  (--init-image)
  inpaint              Repaint masked area of an input image    (--init-image --mask)

Examples:
  python generate.py "a cat wearing a hat"
  python generate.py "fantasy landscape" --steps 30 --guidance 8
  python generate.py "portrait" --model Lykon/dreamshaper-8 --neg "blurry, ugly"
  python generate.py "cyberpunk city" --size 768x512 --seed 42 --output city.png
  python generate.py "naked woman" --style porn
  python generate.py "oil painting" --style fantasy
  python generate.py "make it oil painting" --mode img2img --init-image photo.jpg --strength 0.6
  python generate.py "replace car with bike" --mode inpaint --init-image scene.jpg --mask mask.png
  python generate.py "detailed scene" --upscale 2
  python generate.py "fast result" --model SimianLuo/LCM_Dreamshaper_v7 --steps 4
  python manage.py search lora "character"
  python generate.py "portrait of a woman" --lora ntc-ai/SD-LoRA-test --lora-scale 0.7
  python generate.py "dancing character" --anim animdiff --frames 16 --fps 8

{MODEL_FAMILIES}
All options:
"""

parser = argparse.ArgumentParser(
    description="Generate an image from a text prompt (CPU)",
    usage=argparse.SUPPRESS,
    add_help=False,
)
parser.add_argument("prompt", type=str, nargs="?", default=None, help="Text prompt")
parser.add_argument("--mode", type=str, default="generate", choices=["generate", "img2img", "inpaint"],
                    help="Pipeline mode: generate, img2img, or inpaint (default: generate)")
parser.add_argument("--init-image", type=str, default=None,
                    help="Input image path (required for img2img and inpaint)")
parser.add_argument("--mask", type=str, default=None,
                    help="Mask image path (required for inpaint). White = keep, black = repaint")
parser.add_argument("--strength", type=float, default=0.7,
                    help="How much to transform the image (0-1, default: 0.7). Higher = more change")
parser.add_argument("--style", type=str, default=None, choices=list(STYLES.keys()),
                    help=f"Preset style (overrides --model/--unsafe). Choices:\n{STYLE_HELP}")
parser.add_argument("--output", type=str, default="output.png", help="Output filename")
parser.add_argument("--panel-prompts", type=str, default=None,
                    help="JSON file with panel prompts for comic batch generation")
parser.add_argument("--model", type=str, default="segmind/tiny-sd",
                    help="HuggingFace model ID (default: segmind/tiny-sd)")
parser.add_argument("--steps", type=int, default=25,
                    help="Inference steps (default: 25, range: 10-50)")
parser.add_argument("--guidance", type=float, default=7.0,
                    help="Guidance scale (default: 7.0, range: 1-15)")
parser.add_argument("--neg", type=str, default=None,
                    help="Negative prompt (e.g. 'blurry, ugly, deformed')")
parser.add_argument("--size", type=parse_size, default=None,
                    help="Image size: WxH (e.g. 768x512) or N for square (e.g. 512). Overrides --width/--height")
parser.add_argument("--width", type=int, default=512, help="Image width (default: 512)")
parser.add_argument("--height", type=int, default=512, help="Image height (default: 512)")
parser.add_argument("--seed", type=int, default=None, help="Random seed for reproducibility")
parser.add_argument("--help", action="store_true", help="Show this help message")
parser.add_argument("--unsafe", action="store_true", help="Disable NSFW safety checker")
parser.add_argument("--anim", type=str, default="frames", choices=["frames", "animdiff"],
                    help="Animation method: frames (slideshow) or animdiff (AnimateDiff, smooth motion)")
parser.add_argument("--frames", type=int, default=1,
                    help="Number of frames to generate (default: 1). >1 enables video mode")
parser.add_argument("--morph", type=str, default=None,
                    help="Text appended each frame to animate the prompt (e.g. 'turns into a dragon')")
parser.add_argument("--fps", type=int, default=8,
                    help="Frames per second for output video (default: 8)")
parser.add_argument("--upscale", type=int, default=None,
                    help="Upscale output by Nx after generation (e.g. --upscale 2). Uses Lanczos.")
parser.add_argument("--lora", type=str, default=None,
                    help="LoRA adapter path or HF repo ID (e.g. ntc-ai/SD-LoRA-test, or local path)")
parser.add_argument("--lora-scale", type=float, default=0.8,
                    help="LoRA blend strength (0-1, default: 0.8)")
args = parser.parse_args()

if args.help or (not args.prompt and not args.panel_prompts):
    print(USAGE)
    parser.print_help()
    sys.exit(0)

if args.style:
    s = STYLES[args.style]
    args.model = s["model"]
    if s["unsafe"]:
        args.unsafe = True

if args.mode in ("img2img", "inpaint") and not args.init_image:
    print("Error: --init-image is required for img2img and inpaint modes")
    sys.exit(1)

if args.mode == "inpaint" and not args.mask:
    print("Error: --mask is required for inpaint mode")
    sys.exit(1)

if args.size:
    args.width, args.height = args.size

is_video = args.frames > 1
is_animdiff = args.anim == "animdiff" and is_video

try:
    base_pipe = DiffusionPipeline.from_pretrained(args.model, torch_dtype=torch.float32)
except Exception as e:
    print(f"\nError loading model '{args.model}': {e}")
    print()
    print("Possible fixes:")
    print("  1. Check the model name is correct (see doc/model_types.txt)")
    print("  2. If the model requires authentication:")
    print("     huggingface-cli login")
    print(f"  3. Use the default model instead:")
    print(f"     python {sys.argv[0]} \"{args.prompt}\" --model segmind/tiny-sd")
    sys.exit(1)

pipe_type = type(base_pipe).__name__
if args.mode == "img2img":
    if pipe_type == "StableDiffusionPipeline":
        from diffusers import StableDiffusionImg2ImgPipeline
        pipe = StableDiffusionImg2ImgPipeline.from_pipe(base_pipe)
    else:
        print(f"img2img not supported for {pipe_type}, falling back to generate")
        pipe = base_pipe
elif args.mode == "inpaint":
    if pipe_type == "StableDiffusionPipeline":
        from diffusers import StableDiffusionInpaintPipeline
        pipe = StableDiffusionInpaintPipeline.from_pipe(base_pipe)
    else:
        print(f"inpaint not supported for {pipe_type}, falling back to generate")
        pipe = base_pipe
else:
    pipe = base_pipe

pipe = pipe.to("cpu")
pipe.enable_attention_slicing()
if args.unsafe:
    sc = getattr(pipe, 'safety_checker', None)
    if sc is not None:
        pipe.safety_checker = None

if args.lora:
    try:
        pipe.load_lora_weights(args.lora)
        pipe.fuse_lora(lora_scale=args.lora_scale)
        print(f"LoRA loaded: {args.lora} (scale={args.lora_scale})")
    except Exception as e:
        print(f"Error loading LoRA '{args.lora}': {e}")
        print("  Use: python manage.py search lora <query>  to find LoRAs")

init_image = None
if args.init_image:
    init_image = Image.open(args.init_image).convert("RGB")
    init_image = init_image.resize((args.width, args.height))

mask_image = None
if args.mask:
    mask_image = Image.open(args.mask).convert("RGB").resize((args.width, args.height))

if args.panel_prompts:
    if args.mode != "generate":
        print("Error: --panel-prompts requires --mode generate")
        sys.exit(1)
    try:
        with open(args.panel_prompts, "r", encoding="utf-8") as handle:
            job = json.load(handle)
        prompts = [str(item) for item in job.get("prompts", [])]
    except Exception as exc:
        print(f"Error loading panel prompts '{args.panel_prompts}': {exc}")
        sys.exit(1)
    if not prompts:
        print("Error: --panel-prompts file contains no prompts")
        sys.exit(1)

    if args.output.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
        panel_dir = os.path.dirname(args.output) or "."
    else:
        panel_dir = args.output
    os.makedirs(panel_dir, exist_ok=True)
    base_seed = job.get("seed")
    batch_negative = truncate_for_clip(args.neg, pipe.tokenizer) if args.neg else None
    total_panels = len(prompts)
    for panel_index, raw_prompt in enumerate(prompts, start=1):
        frame_prompt = truncate_for_clip(raw_prompt, pipe.tokenizer)
        panel_generator = None
        if base_seed is not None:
            panel_generator = torch.Generator(device="cpu").manual_seed(
                int(base_seed) + panel_index - 1
            )
        print(
            f"PANEL {panel_index}/{total_panels}: "
            f"\"{frame_prompt[:60]}{'...' if len(frame_prompt) > 60 else ''}\""
        )
        panel_kwargs = {
            "prompt": frame_prompt,
            "num_inference_steps": args.steps,
            "guidance_scale": args.guidance,
            "width": args.width,
            "height": args.height,
            "generator": panel_generator,
        }
        if batch_negative:
            panel_kwargs["negative_prompt"] = batch_negative
        image = pipe(**panel_kwargs).images[0]
        panel_path = os.path.join(panel_dir, f"panel_{panel_index:02d}.png")
        image.save(panel_path)
        print(f"Saved panel {panel_index}/{total_panels} to {panel_path}")
    print(f"Comic panels complete: {panel_dir}")
    sys.exit(0)

if is_video:
    video_ext = os.path.splitext(args.output)[1].lower()
    if video_ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        print(
            f"Error: video output '{args.output}' must use a video extension such as .mp4"
        )
        sys.exit(1)
    out_dir = os.path.splitext(args.output)[0]
    os.makedirs(out_dir, exist_ok=True)
    # Remove stale frames so ffmpeg never stitches leftovers from a previous run.
    for stale_name in os.listdir(out_dir):
        if stale_name.startswith("frame_") and stale_name.endswith(".png"):
            try:
                os.remove(os.path.join(out_dir, stale_name))
            except OSError:
                pass
    video_parent = os.path.dirname(args.output)
    if video_parent:
        os.makedirs(video_parent, exist_ok=True)

    if is_animdiff and type(base_pipe).__name__ != "StableDiffusionPipeline":
        print(f"AnimateDiff requires SD 1.x model, got {type(base_pipe).__name__}. Falling back to frames.")
        is_animdiff = False

    if is_animdiff:
        print("Loading motion adapter (first download may take a while)...")
        adapter = MotionAdapter.from_pretrained("guoyww/animatediff-motion-adapter-v1-5-2")
        pipe = AnimateDiffPipeline.from_pipe(base_pipe, motion_adapter=adapter)
        pipe = pipe.to("cpu")
        pipe.enable_attention_slicing()
        if args.unsafe:
            sc = getattr(pipe, 'safety_checker', None)
            if sc is not None:
                pipe.safety_checker = None
        print(f"AnimateDiff ready, generating {args.frames} frames...")
        gen = torch.Generator(device="cpu").manual_seed(args.seed) if args.seed is not None else None
        frame_prompt = truncate_for_clip(args.prompt, pipe.tokenizer)
        result = pipe(
            prompt=frame_prompt,
            num_frames=args.frames,
            num_inference_steps=args.steps,
            guidance_scale=args.guidance,
            width=args.width,
            height=args.height,
            generator=gen,
            negative_prompt=args.neg,
        )
        frames_list = result.frames[0]
        for i, frame in enumerate(frames_list):
            frame_path = os.path.join(out_dir, f"frame_{i:04d}.png")
            frame.save(frame_path)
        print(f"\nFrames saved to {out_dir}/")
    else:
        print(f"Generating {args.frames} frames...")
        for i in range(args.frames):
            frame_seed = args.seed + i if args.seed else None
            gen = torch.Generator(device="cpu").manual_seed(frame_seed) if frame_seed is not None else None

            if args.morph:
                frame_prompt = args.prompt + ", " + ", ".join([args.morph] * (i + 1))
            else:
                frame_prompt = args.prompt

            frame_prompt = truncate_for_clip(frame_prompt, pipe.tokenizer)

            frame_path = os.path.join(out_dir, f"frame_{i:04d}.png")
            print(f"  Frame {i+1}/{args.frames}: \"{frame_prompt[:60]}{'...' if len(frame_prompt) > 60 else ''}\"")

            pipe(
                prompt=frame_prompt,
                num_inference_steps=args.steps,
                guidance_scale=args.guidance,
                width=args.width,
                height=args.height,
                generator=gen,
                negative_prompt=args.neg,
            ).images[0].save(frame_path)

        print(f"\nFrames saved to {out_dir}/")

    video_path = args.output
    frames_pattern = os.path.join(out_dir, "frame_%04d.png")
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-framerate", str(args.fps), "-i", frames_pattern,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", video_path,
    ]
    try:
        result = subprocess.run(
            ffmpeg_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )
    except FileNotFoundError:
        print("ffmpeg not found. Install it to stitch frames: apt install ffmpeg")
        print(f"Frames saved to {out_dir}/")
        sys.exit(1)
    if result.returncode == 0 and os.path.isfile(video_path):
        print(f"Video saved to {video_path}")
        sys.exit(0)
    print("ffmpeg failed to stitch video frames.")
    if result.stderr:
        detail = result.stderr.decode("utf-8", "replace").strip().splitlines()
        if detail:
            print(detail[-1])
    print(f"Frames saved to {out_dir}/")
    sys.exit(1)

generator = None
if args.seed is not None:
    generator = torch.Generator(device="cpu").manual_seed(args.seed)

args.prompt = truncate_for_clip(args.prompt, pipe.tokenizer)

kwargs = {
    "prompt": args.prompt,
    "num_inference_steps": args.steps,
    "guidance_scale": args.guidance,
    "generator": generator,
}

if args.mode == "generate":
    kwargs["width"] = args.width
    kwargs["height"] = args.height
elif args.mode == "img2img":
    kwargs["image"] = init_image
    kwargs["strength"] = args.strength
elif args.mode == "inpaint":
    kwargs["image"] = init_image
    kwargs["mask_image"] = mask_image
    kwargs["strength"] = args.strength
    kwargs["width"] = args.width
    kwargs["height"] = args.height

if args.neg:
    args.neg = truncate_for_clip(args.neg, pipe.tokenizer)
    kwargs["negative_prompt"] = args.neg

print(f"Mode: {args.mode}")
if args.style:
    print(f"Style: {args.style}" if not args.unsafe else f"Style: {args.style} (unsafe)")
print(f"Model: {args.model}")
print(f"Prompt: \"{args.prompt}\"")
print(f"Steps: {args.steps} | Guidance: {args.guidance} | Size: {args.width}x{args.height}")
if args.mode != "generate":
    print(f"Init: {args.init_image} | Strength: {args.strength}")
if args.mode == "inpaint":
    print(f"Mask: {args.mask}")
if args.neg:
    print(f"Negative: \"{args.neg}\"")
if args.seed:
    print(f"Seed: {args.seed}")

image = pipe(**kwargs).images[0]

if args.upscale:
    w, h = image.size
    new_size = (w * args.upscale, h * args.upscale)
    print(f"Upscaling {image.size} → {new_size} ({args.upscale}x)")
    image = image.resize(new_size, Image.LANCZOS)

output_parent = os.path.dirname(args.output)
if output_parent:
    os.makedirs(output_parent, exist_ok=True)
image.save(args.output)
print(f"Saved to {args.output}")
