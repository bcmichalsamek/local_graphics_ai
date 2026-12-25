"""Core helpers for the local_graphics_ai Textual TUI.

This module deliberately has no Textual dependency so it can be tested and
reused from plain Python.  It mirrors the presets in generate.py and builds
the exact command line used by the TUI.
"""

import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

VERSION = "0.2.0"
DEFAULT_MODEL = "segmind/tiny-sd"
DEFAULT_SIZE = "512x512"
DEFAULT_STEPS = 25

# Keep this table in sync with STYLES in generate.py.
# tests/test_core.py compares both tables automatically.
STYLES = {
    "porn": {
        "model": "SG161222/Realistic_Vision_V5.1_noVAE",
        "unsafe": True,
        "desc": "Realistic NSFW (auto --unsafe)",
    },
    "realistic": {
        "model": "SG161222/Realistic_Vision_V5.1_noVAE",
        "unsafe": False,
        "desc": "Photorealistic images",
    },
    "anime": {
        "model": "nitrosocke/mo-di-diffusion",
        "unsafe": False,
        "desc": "Anime/manga style",
    },
    "fantasy": {
        "model": "Lykon/dreamshaper-8",
        "unsafe": False,
        "desc": "Fantasy/artistic",
    },
    "fast": {
        "model": "segmind/tiny-sd",
        "unsafe": False,
        "desc": "Fast, decent quality (default)",
    },
    "big": {
        "model": "stabilityai/stable-diffusion-xl-base-1.0",
        "unsafe": False,
        "desc": "SDXL high-res, dual CLIP, ~7GB",
    },
    "big2": {
        "model": "PixArt-alpha/PixArt-Sigma-XL-2-1024-MS",
        "unsafe": False,
        "desc": "PixArt-Sigma T5 120tok, ~6.5GB",
    },
    "big3": {
        "model": "kandinsky-community/kandinsky-3.1",
        "unsafe": False,
        "desc": "Kandinsky 3.1 prior+decoder, ~7GB",
    },
}

PRESET_ORDER = ["custom", "fast", "realistic", "porn", "anime", "fantasy", "big", "big2", "big3"]

SIZE_PRESETS = [
    "512x512",
    "768x512",
    "512x768",
    "768x768",
    "1024x1024",
    "640x640",
    "384x384",
]

KNOWN_MODELS = [
    DEFAULT_MODEL,
    "SG161222/Realistic_Vision_V5.1_noVAE",
    "Lykon/dreamshaper-8",
    "Lykon/dreamshaper-7",
    "nitrosocke/mo-di-diffusion",
    "CompVis/stable-diffusion-v1-4",
    "runwayml/stable-diffusion-v1-5",
    "stabilityai/stable-diffusion-xl-base-1.0",
    "PixArt-alpha/PixArt-Sigma-XL-2-1024-MS",
    "kandinsky-community/kandinsky-3.1",
]

def is_compiled() -> bool:
    """Return True when running from a Nuitka/standalone frozen binary."""
    return "__compiled__" in globals() or bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    """Directory containing the application (or the release binary)."""
    if is_compiled():
        return Path(sys.argv[0]).resolve().parent
    return Path(__file__).resolve().parent


GENERATE_PY = app_dir() / "generate.py"


@dataclass
class GenerationParams:
    mode: str
    prompt: str
    negative: str
    preset: str
    size: str
    model: str
    steps: str
    output: str
    init_image: str = ""
    strength: str = "0.70"
    unsafe: bool = False


def parse_size(value: str) -> Tuple[int, int]:
    match = re.match(r"^(\d+)(?:x(\d+))?$", value.strip())
    if not match:
        raise ValueError("size must be WxH or N")
    width = int(match.group(1))
    height = int(match.group(2)) if match.group(2) else width
    if width < 64 or height < 64 or width > 4096 or height > 4096:
        raise ValueError("size out of range")
    if width % 8 or height % 8:
        raise ValueError("size must be divisible by 8")
    return width, height


def parse_steps(value: str) -> int:
    try:
        steps = int(value)
    except (TypeError, ValueError):
        raise ValueError("steps must be an integer")
    if steps < 1 or steps > 100:
        raise ValueError("steps out of range")
    return steps


def parse_strength(value: str) -> float:
    try:
        strength = float(value)
    except (TypeError, ValueError):
        raise ValueError("strength must be a number")
    if not 0.0 < strength <= 1.0:
        raise ValueError("strength out of range")
    return strength


def preset_model(preset: str) -> str:
    if preset in STYLES:
        return STYLES[preset]["model"]
    return ""


def preset_is_unsafe(preset: str) -> bool:
    return bool(STYLES.get(preset, {}).get("unsafe", False))


def cached_models() -> List[str]:
    """Return model ids found in the local HuggingFace cache."""
    cache = os.path.expanduser("~/.cache/huggingface/hub")
    if not os.path.isdir(cache):
        return []
    models = []
    for name in os.listdir(cache):
        if not name.startswith("models--"):
            continue
        repo = name[len("models--"):].replace("--", "/")
        if repo and repo not in models:
            models.append(repo)
    return sorted(models)


def model_choices() -> List[str]:
    seen = set()
    result = []
    for model in KNOWN_MODELS + cached_models():
        if model and model not in seen:
            seen.add(model)
            result.append(model)
    return result


def default_output_dir() -> Path:
    return Path.cwd() / "outputs"


def make_output_path(output_dir: Path, mode: str, preset: str) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    tag = preset if preset and preset != "custom" else "custom"
    return output_dir / ("%s_%s_%s.png" % (mode, tag, stamp))


def validate_params(params: GenerationParams) -> List[Tuple[str, str]]:
    errors = []
    if not params.prompt.strip():
        errors.append(("prompt_required", ""))
    try:
        parse_size(params.size)
    except ValueError:
        errors.append(("size_invalid", params.size))
    try:
        parse_steps(params.steps)
    except ValueError:
        errors.append(("steps_invalid", params.steps))
    if params.mode == "img2img":
        if not params.init_image.strip():
            errors.append(("init_required", ""))
        elif not os.path.isfile(os.path.expanduser(params.init_image.strip())):
            errors.append(("init_missing", params.init_image.strip()))
        try:
            strength = parse_strength(params.strength)
        except ValueError:
            strength = None
            errors.append(("strength_invalid", params.strength))
        try:
            steps = parse_steps(params.steps)
        except ValueError:
            steps = None
        if strength is not None and steps is not None and steps * strength < 1:
            errors.append(("steps_strength_invalid", ""))
    if not params.model.strip():
        errors.append(("model_required", ""))
    return errors


def build_command(params: GenerationParams, python: Optional[str] = None,
                  generate_py: Optional[Path] = None) -> List[str]:
    """Build the generate.py command line for a TUI request."""
    if python is None and generate_py is None and is_compiled():
        exe_name = "generate.exe" if os.name == "nt" else "generate"
        generate_bin = app_dir() / exe_name
        cmd = [str(generate_bin)]
    else:
        python = python or sys.executable
        generate_py = Path(generate_py or GENERATE_PY)
        cmd = [python, str(generate_py)]

    cmd += [
        params.prompt,
        "--mode",
        params.mode,
        "--output",
        params.output,
        "--size",
        params.size,
        "--steps",
        str(parse_steps(params.steps)),
    ]

    if params.preset and params.preset != "custom" and params.preset in STYLES:
        # generate.py applies --style after parsing, so it overrides --model.
        cmd += ["--style", params.preset]
    else:
        cmd += ["--model", params.model.strip()]

    if params.negative.strip():
        cmd += ["--neg", params.negative.strip()]

    if params.mode == "img2img":
        cmd += [
            "--init-image",
            os.path.expanduser(params.init_image.strip()),
            "--strength",
            "%.2f" % parse_strength(params.strength),
        ]

    if params.unsafe and not preset_is_unsafe(params.preset):
        cmd.append("--unsafe")

    return cmd


def format_command(cmd: List[str]) -> str:
    """Human-readable shell-ish command for the log."""
    parts = []
    for part in cmd:
        if re.search(r"[\s\"'$`]", part):
            parts.append("'%s'" % part.replace("'", "'\\''"))
        else:
            parts.append(part)
    return " ".join(parts)
