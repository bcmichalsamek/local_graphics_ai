"""Core helpers for the local_graphics_ai Textual TUI.

This module deliberately has no Textual dependency so it can be tested and
reused from plain Python.  It mirrors the presets in generate.py and builds
the exact command lines used by the TUI for image, comic and video generation.
"""

import os
import random
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from comic_core import (
    LAYOUT_ORDER,
    PANEL_COUNTS,
    plan_comic,
    resolve_layout,
    write_comic_job,
    write_comic_manifest,
)

VERSION = "0.2.0"
DEFAULT_MODEL = "segmind/tiny-sd"
DEFAULT_SIZE = "512x512"
DEFAULT_STEPS = 25

VIDEO_DEFAULT_SIZE = "384x384"
VIDEO_DEFAULT_STEPS = 12
VIDEO_DEFAULT_FPS = 8
VIDEO_DEFAULT_FRAMES = "8"
VIDEO_MOTIONS = ["gentle", "story", "smooth"]
VIDEO_LENGTHS = ["8", "12", "16"]
VIDEO_GENTLE_MORPH = "gentle movement, slight motion"
VIDEO_STORY_MORPH = "dramatic transformation, evolving scene"
SD1_PRESETS = ("fast", "realistic", "porn", "anime", "fantasy")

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

DEFAULT_COMIC_MODEL = STYLES["anime"]["model"]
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


@dataclass
class VideoParams:
    prompt: str
    negative: str = ""
    preset: str = "fast"
    size: str = VIDEO_DEFAULT_SIZE
    model: str = DEFAULT_MODEL
    steps: str = str(VIDEO_DEFAULT_STEPS)
    fps: str = str(VIDEO_DEFAULT_FPS)
    frames: str = VIDEO_DEFAULT_FRAMES
    morph: str = ""
    motion: str = "gentle"
    seed: str = ""
    output: str = ""
    unsafe: bool = False
    mode: str = "video"


@dataclass
class ComicParams:
    prompt: str
    negative: str = ""
    preset: str = "anime"
    panels: str = "4"
    layout: str = "auto"
    size: str = DEFAULT_SIZE
    model: str = DEFAULT_COMIC_MODEL
    steps: str = str(DEFAULT_STEPS)
    seed: str = ""
    script: str = ""
    captions: str = ""
    output: str = ""
    unsafe: bool = False
    mode: str = "comic"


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


def parse_seed(value: str) -> Optional[int]:
    text = str(value).strip() if value is not None else ""
    if not text:
        return None
    try:
        seed = int(text)
    except (TypeError, ValueError):
        raise ValueError("seed must be an integer")
    if seed < 0:
        raise ValueError("seed out of range")
    return seed


def parse_frames(value: str) -> int:
    try:
        frames = int(value)
    except (TypeError, ValueError):
        raise ValueError("frames must be an integer")
    if frames < 2 or frames > 64:
        raise ValueError("frames out of range")
    return frames


def parse_fps(value: str) -> int:
    try:
        fps = int(value)
    except (TypeError, ValueError):
        raise ValueError("fps must be an integer")
    if fps < 1 or fps > 60:
        raise ValueError("fps out of range")
    return fps


def parse_panel_count(value: str) -> int:
    text = str(value).strip()
    if text not in PANEL_COUNTS:
        raise ValueError("panels must be one of: %s" % ", ".join(PANEL_COUNTS))
    return int(text)


def make_random_seed() -> int:
    return random.SystemRandom().randint(100000, 999999)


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


def make_video_output_path(output_dir: Path, preset: str) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    tag = preset if preset and preset != "custom" else "custom"
    return output_dir / ("video_%s_%s.mp4" % (tag, stamp))


def make_comic_project_dir(output_dir: Path, preset: str) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    tag = preset if preset and preset != "custom" else "custom"
    return output_dir / ("comic_%s_%s" % (tag, stamp))


def video_motion_config(motion: str, morph: str = "") -> Tuple[str, str]:
    """Map the zen motion choice to generate.py --anim / --morph values."""
    value = (motion or "gentle").strip()
    phrase = (morph or "").strip()
    if value == "smooth":
        return "animdiff", ""
    if value == "gentle":
        return "frames", phrase or VIDEO_GENTLE_MORPH
    if value == "story":
        return "frames", phrase or VIDEO_STORY_MORPH
    raise ValueError("invalid motion mode")


def validate_params(params) -> List[Tuple[str, str]]:
    if isinstance(params, VideoParams):
        return validate_video_params(params)
    if isinstance(params, ComicParams):
        return validate_comic_params(params)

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


def validate_video_params(params: VideoParams) -> List[Tuple[str, str]]:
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
    try:
        parse_frames(params.frames)
    except ValueError:
        errors.append(("frames_invalid", params.frames))
    try:
        parse_fps(params.fps)
    except ValueError:
        errors.append(("fps_invalid", params.fps))
    if params.motion not in VIDEO_MOTIONS:
        errors.append(("motion_invalid", params.motion))
    elif params.motion == "smooth" and params.preset in ("big", "big2", "big3"):
        errors.append(("animdiff_preset_invalid", params.preset))
    try:
        parse_seed(params.seed)
    except ValueError:
        errors.append(("seed_invalid", params.seed))
    if not params.model.strip():
        errors.append(("model_required", ""))
    return errors


def validate_comic_params(params: ComicParams) -> List[Tuple[str, str]]:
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
    try:
        count = parse_panel_count(params.panels)
    except ValueError:
        count = None
        errors.append(("panels_invalid", params.panels))
    if count is not None:
        try:
            resolve_layout(params.layout, count)
        except ValueError:
            errors.append(("layout_invalid", params.layout))
    try:
        parse_seed(params.seed)
    except ValueError:
        errors.append(("seed_invalid", params.seed))
    if not params.model.strip():
        errors.append(("model_required", ""))
    return errors


def _generate_base_cmd(python: Optional[str] = None,
                       generate_py: Optional[Path] = None) -> List[str]:
    if python is None and generate_py is None and is_compiled():
        exe_name = "generate.exe" if os.name == "nt" else "generate"
        generate_bin = app_dir() / exe_name
        return [str(generate_bin)]
    python = python or sys.executable
    generate_py = Path(generate_py or GENERATE_PY)
    return [python, str(generate_py)]


def _append_model_args(cmd: List[str], preset: str, model: str,
                       unsafe: bool = False) -> None:
    if preset and preset != "custom" and preset in STYLES:
        # generate.py applies --style after parsing, so it overrides --model.
        cmd.extend(["--style", preset])
    else:
        cmd.extend(["--model", model.strip()])
    if unsafe and not preset_is_unsafe(preset):
        cmd.append("--unsafe")


def build_command(params, python: Optional[str] = None,
                  generate_py: Optional[Path] = None) -> List[str]:
    """Build the generate.py command line for a TUI request."""
    if isinstance(params, VideoParams):
        return build_video_command(params, python=python, generate_py=generate_py)
    if isinstance(params, ComicParams):
        return build_comic_command(params, python=python, generate_py=generate_py)

    cmd = _generate_base_cmd(python=python, generate_py=generate_py)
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

    _append_model_args(cmd, params.preset, params.model, params.unsafe)

    if params.negative.strip():
        cmd += ["--neg", params.negative.strip()]

    if params.mode == "img2img":
        cmd += [
            "--init-image",
            os.path.expanduser(params.init_image.strip()),
            "--strength",
            "%.2f" % parse_strength(params.strength),
        ]

    return cmd


def build_video_command(params: VideoParams, python: Optional[str] = None,
                        generate_py: Optional[Path] = None) -> List[str]:
    cmd = _generate_base_cmd(python=python, generate_py=generate_py)
    anim, morph = video_motion_config(params.motion, params.morph)
    cmd += [
        params.prompt,
        "--mode",
        "generate",
        "--output",
        params.output,
        "--size",
        params.size,
        "--steps",
        str(parse_steps(params.steps)),
        "--frames",
        str(parse_frames(params.frames)),
        "--fps",
        str(parse_fps(params.fps)),
        "--anim",
        anim,
    ]
    _append_model_args(cmd, params.preset, params.model, params.unsafe)
    if params.negative.strip():
        cmd += ["--neg", params.negative.strip()]
    if anim == "frames" and morph:
        cmd += ["--morph", morph]
    seed = parse_seed(params.seed)
    if seed is not None:
        cmd += ["--seed", str(seed)]
    return cmd


def build_comic_command(params: ComicParams, python: Optional[str] = None,
                        generate_py: Optional[Path] = None) -> List[str]:
    project = Path(params.output)
    job_path = project / "job.json"
    page_path = project / "page.png"
    cmd = _generate_base_cmd(python=python, generate_py=generate_py)
    cmd += [
        params.prompt,
        "--mode",
        "generate",
        "--output",
        str(page_path),
        "--panel-prompts",
        str(job_path),
        "--size",
        params.size,
        "--steps",
        str(parse_steps(params.steps)),
    ]
    _append_model_args(cmd, params.preset, params.model, params.unsafe)
    if params.negative.strip():
        cmd += ["--neg", params.negative.strip()]
    return cmd


def prepare_comic_generation(params: ComicParams) -> Dict:
    """Plan a comic and write its manifest/job files into the project dir."""
    project = Path(params.output)
    project.mkdir(parents=True, exist_ok=True)
    if params.preset in STYLES and params.preset != "custom":
        resolved_model = preset_model(params.preset)
    else:
        resolved_model = params.model.strip()
    manifest = plan_comic(
        idea=params.prompt,
        panels=params.panels,
        script=params.script,
        captions=params.captions,
        preset=params.preset if params.preset in STYLES else "custom",
        size=params.size,
        steps=parse_steps(params.steps),
        negative=params.negative,
        seed=params.seed,
        layout=params.layout,
        output_dir=str(project),
        model=resolved_model,
    )
    write_comic_manifest(manifest, project)
    write_comic_job(manifest, project)
    return manifest


def format_command(cmd: List[str]) -> str:
    """Human-readable shell-ish command for the log."""
    parts = []
    for part in cmd:
        if re.search(r"[\s\"'$`]", part):
            parts.append("'%s'" % part.replace("'", "'\\''"))
        else:
            parts.append(part)
    return " ".join(parts)
