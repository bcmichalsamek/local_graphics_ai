"""Comic planning, layout and page composition helpers.

This module has no Textual or model dependency.  It turns a short story idea
into a deterministic storyboard, computes panel rectangles on a portrait
comic page, and composes generated panel images with optional captions or
speech bubbles using Pillow.
"""

import json
import os
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageOps

PAGE_WIDTH = 1024
PAGE_HEIGHT = 1536
PAGE_MARGIN = 28
PAGE_GUTTER = 18
PAGE_BORDER = 6

PANEL_COUNTS = ["1", "2", "3", "4", "6"]
DEFAULT_PANELS = "4"

# Row/column layout definitions.  Each row is a list of relative column
# widths; rows are currently equal height.  Keep panel counts in sync with
# PANEL_COUNTS and STORY_BEATS.
LAYOUT_SPECS = {
    "full": [[1]],
    "two_rows": [[1], [1]],
    "three_panel": [[1], [1, 1]],
    "grid_2x2": [[1, 1], [1, 1]],
    "grid_2x3": [[1, 1], [1, 1], [1, 1]],
}
LAYOUT_ORDER = ["auto", "full", "two_rows", "three_panel", "grid_2x2", "grid_2x3"]
PANEL_COUNT_LAYOUT = {
    "1": "full",
    "2": "two_rows",
    "3": "three_panel",
    "4": "grid_2x2",
    "6": "grid_2x3",
}

STORY_BEATS = {
    "1": [""],
    "2": [
        "wide establishing shot",
        "closing resolution shot",
    ],
    "3": [
        "wide establishing shot",
        "dramatic action in the middle",
        "quiet aftermath",
    ],
    "4": [
        "wide establishing shot",
        "inciting incident",
        "dramatic climax",
        "calm resolution",
    ],
    "6": [
        "wide establishing shot",
        "introducing the main subject",
        "inciting incident",
        "rising action",
        "dramatic climax",
        "calm resolution",
    ],
}

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "DejaVuSans-Bold.ttf",
    "DejaVuSans.ttf",
    "Arial Bold.ttf",
    "Arial.ttf",
]


def _resampling():
    return getattr(getattr(Image, "Resampling", Image), "LANCZOS", 1)


def choose_seed() -> int:
    """Return a human-friendly random base seed."""
    return random.SystemRandom().randint(100000, 999999)


def parse_seed(value: Any) -> Optional[int]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        seed = int(text)
    except (TypeError, ValueError):
        raise ValueError("seed must be an integer")
    if seed < 0:
        raise ValueError("seed out of range")
    return seed


def parse_panel_count(value: Any) -> int:
    text = str(value).strip()
    if text not in PANEL_COUNTS:
        raise ValueError("panels must be one of: %s" % ", ".join(PANEL_COUNTS))
    return int(text)


def resolve_layout(layout: Optional[str], panel_count: int) -> str:
    name = (layout or "auto").strip() or "auto"
    key = str(panel_count)
    if name == "auto":
        return PANEL_COUNT_LAYOUT[key]
    if name not in LAYOUT_SPECS:
        raise ValueError("unknown layout: %s" % name)
    rows = LAYOUT_SPECS[name]
    if sum(len(row) for row in rows) != panel_count:
        raise ValueError("layout does not match panel count")
    return name


def layout_rects(
    layout: str,
    page_width: int = PAGE_WIDTH,
    page_height: int = PAGE_HEIGHT,
    margin: int = PAGE_MARGIN,
    gutter: int = PAGE_GUTTER,
) -> List[Tuple[int, int, int, int]]:
    """Compute (x0, y0, x1, y1) rectangles for panels in reading order."""
    if layout not in LAYOUT_SPECS:
        raise ValueError("unknown layout: %s" % layout)
    rows = LAYOUT_SPECS[layout]
    row_count = len(rows)
    inner_w = page_width - 2 * margin
    inner_h = page_height - 2 * margin
    row_h = (inner_h - gutter * (row_count - 1)) // row_count

    rects: List[Tuple[int, int, int, int]] = []
    y = margin
    for row_index, row in enumerate(rows):
        cols = len(row)
        total_weight = sum(row) or cols
        available_w = inner_w - gutter * (cols - 1)
        x = margin
        if row_index == row_count - 1:
            h = page_height - margin - y
        else:
            h = row_h
        for col_index, weight in enumerate(row):
            if col_index == cols - 1:
                w = margin + inner_w - x
            else:
                w = int(available_w * weight / total_weight)
            rects.append((x, y, x + w, y + h))
            x += w + gutter
        y += h + gutter

    # Normalize last x edge in case of rounding drift.
    rects = [
        (x0, y0, min(x1, page_width - margin), min(y1, page_height - margin))
        for (x0, y0, x1, y1) in rects
    ]
    return rects


def _parse_caption_line(line: str) -> Tuple[str, str]:
    text = line.strip()
    if not text:
        return ("caption", "")
    match = re.match(r"^(say|speech)\s*:\s*(.+)$", text, re.IGNORECASE)
    if match:
        return ("speech", match.group(2).strip())
    return ("caption", text)


def _parse_captions(captions: Optional[str], count: int) -> List[Tuple[str, str]]:
    raw_lines = captions.splitlines() if captions else []
    result: List[Tuple[str, str]] = []
    for index in range(count):
        line = raw_lines[index] if index < len(raw_lines) else ""
        result.append(_parse_caption_line(line))
    return result


def plan_comic(
    idea: str,
    panels: Any = DEFAULT_PANELS,
    script: str = "",
    captions: str = "",
    preset: str = "anime",
    size: str = "512x512",
    steps: Any = 25,
    negative: str = "",
    seed: Any = None,
    layout: Optional[str] = "auto",
    output_dir: str = "",
    model: str = "",
) -> Dict[str, Any]:
    """Create a JSON-serializable comic manifest from a story idea."""
    story = (idea or "").strip()
    if not story:
        raise ValueError("story idea is required")
    count = parse_panel_count(panels)
    layout_name = resolve_layout(layout, count)
    base_seed = parse_seed(seed)
    if base_seed is None:
        base_seed = choose_seed()
    try:
        step_count = int(steps)
    except (TypeError, ValueError):
        raise ValueError("steps must be an integer")

    script_lines = script.splitlines() if script else []
    caption_items = _parse_captions(captions, count)
    panel_rects = layout_rects(layout_name)
    beats = STORY_BEATS[str(count)]

    panel_entries: List[Dict[str, Any]] = []
    for index in range(count):
        custom = ""
        if index < len(script_lines):
            custom = script_lines[index].strip()
        if custom:
            prompt = custom
        else:
            beat = beats[index] if index < len(beats) else ""
            prompt = story if not beat else "%s, %s" % (story, beat)
        caption_kind, caption_text = caption_items[index]
        panel_entries.append(
            {
                "index": index + 1,
                "prompt": prompt,
                "caption": caption_text,
                "caption_kind": caption_kind,
                "file": "panel_%02d.png" % (index + 1),
                "rect": list(panel_rects[index]),
            }
        )

    return {
        "version": 1,
        "idea": story,
        "preset": preset,
        "model": model,
        "negative": (negative or "").strip(),
        "steps": step_count,
        "size": size,
        "seed": base_seed,
        "layout": layout_name,
        "page": {"width": PAGE_WIDTH, "height": PAGE_HEIGHT},
        "output_dir": str(output_dir) if output_dir else "",
        "panels": panel_entries,
    }


def write_comic_manifest(manifest: Dict[str, Any], project_dir: Any) -> Path:
    project = Path(project_dir)
    project.mkdir(parents=True, exist_ok=True)
    path = project / "comic.json"
    path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def write_comic_job(manifest: Dict[str, Any], project_dir: Any) -> Path:
    project = Path(project_dir)
    project.mkdir(parents=True, exist_ok=True)
    job = {
        "prompts": [panel["prompt"] for panel in manifest["panels"]],
        "seed": manifest.get("seed"),
    }
    path = project / "job.json"
    path.write_text(
        json.dumps(job, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def load_font(size: int):
    size = max(8, int(size))
    for candidate in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(candidate, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _text_length(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    try:
        return int(draw.textlength(text, font=font))
    except Exception:
        box = draw.textbbox((0, 0), text, font=font)
        return int(box[2] - box[0])


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> List[str]:
    """Wrap text into lines no wider than max_width where possible."""
    max_width = max(20, int(max_width))
    lines: List[str] = []
    for paragraph in text.splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = ""
        for word in words:
            candidate = word if not current else current + " " + word
            if _text_length(draw, candidate, font) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def _fit_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    max_height: int,
    start_size: int,
) -> Tuple[Any, List[str], int]:
    font = load_font(start_size)
    lines = wrap_text(draw, text, font, max_width)
    size = start_size
    for candidate_size in range(max(10, start_size), 9, -2):
        font = load_font(candidate_size)
        lines = wrap_text(draw, text, font, max_width)
        line_height = candidate_size + max(3, candidate_size // 5)
        if line_height * len(lines) <= max_height:
            size = candidate_size
            break
        size = candidate_size
    line_height = size + max(3, size // 5)
    return font, lines, line_height


def _draw_lettering(
    draw: ImageDraw.ImageDraw,
    rect: Tuple[int, int, int, int],
    kind: str,
    text: str,
) -> None:
    if not text.strip():
        return
    x0, y0, x1, y1 = rect
    cell_w = x1 - x0
    cell_h = y1 - y0
    inset = max(12, cell_w // 24)
    border = max(2, cell_w // 250)

    if kind == "speech":
        max_width = max(40, int((cell_w - 2 * inset) * 0.58))
        max_height = max(30, int(cell_h * 0.48))
        start_size = max(14, min(34, cell_w // 17))
        font, lines, line_height = _fit_lines(
            draw, text, max_width, max_height, start_size
        )
        text_width = max((_text_length(draw, line, font) for line in lines), default=0)
        text_height = line_height * len(lines)
        padding = max(10, start_size // 2)
        box_w = min(cell_w - 2 * inset, text_width + 2 * padding)
        box_h = text_height + 2 * padding
        bx0 = x0 + inset
        by0 = y0 + inset
        bx1 = min(x1 - inset, bx0 + box_w)
        by1 = min(y1 - inset, by0 + box_h)

        # Tail pointing down toward the speaker.
        tail_x = bx0 + int(box_w * 0.24)
        tail_tip = min(y1 - inset, by1 + max(16, start_size))
        draw.polygon(
            [
                (tail_x, by1 - 2),
                (tail_x - max(7, start_size // 4), tail_tip),
                (tail_x + max(10, start_size // 3), by1 - 2),
            ],
            fill=(255, 255, 255),
            outline=(20, 20, 20),
        )
        draw.rounded_rectangle(
            (bx0, by0, bx1, by1),
            radius=max(10, start_size),
            fill=(255, 255, 255),
            outline=(20, 20, 20),
            width=border,
        )
        text_top = by0 + padding
        for line in lines:
            line_w = _text_length(draw, line, font)
            draw.text(
                (bx0 + max(0, (box_w - line_w) // 2), text_top),
                line,
                fill=(15, 15, 15),
                font=font,
            )
            text_top += line_height
        return

    # Caption box anchored at the bottom of the panel.
    max_width = max(40, cell_w - 2 * inset - 2 * max(8, cell_w // 50))
    max_height = max(24, int(cell_h * 0.30))
    start_size = max(13, min(30, cell_w // 20))
    font, lines, line_height = _fit_lines(
        draw, text, max_width, max_height, start_size
    )
    text_width = max((_text_length(draw, line, font) for line in lines), default=0)
    text_height = line_height * len(lines)
    padding = max(8, start_size // 2)
    box_w = min(cell_w - 2 * inset, text_width + 2 * padding)
    box_h = text_height + 2 * padding
    bx0 = x0 + inset
    by1 = y1 - inset
    by0 = max(y0 + inset, by1 - box_h)
    bx1 = bx0 + box_w
    draw.rectangle(
        (bx0, by0, bx1, by1),
        fill=(255, 247, 214),
        outline=(20, 20, 20),
        width=border,
    )
    text_top = by0 + padding
    for line in lines:
        draw.text(
            (bx0 + padding, text_top),
            line,
            fill=(15, 15, 15),
            font=font,
        )
        text_top += line_height


def compose_comic_page(
    manifest: Dict[str, Any],
    project_dir: Any,
    output_name: str = "page.png",
) -> Path:
    """Compose panel images from manifest into a single portrait comic page."""
    project = Path(project_dir)
    page = manifest.get("page", {})
    width = int(page.get("width", PAGE_WIDTH))
    height = int(page.get("height", PAGE_HEIGHT))
    canvas = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    panels = manifest.get("panels", [])
    if not panels:
        raise ValueError("comic manifest has no panels")

    rects = layout_rects(str(manifest.get("layout", "auto")), width, height)
    for index, panel in enumerate(panels):
        if index >= len(rects):
            break
        rect = rects[index]
        if "rect" in panel and len(panel["rect"]) == 4:
            rect = tuple(int(v) for v in panel["rect"])
        x0, y0, x1, y1 = rect
        cell_w = max(1, x1 - x0)
        cell_h = max(1, y1 - y0)
        panel_path = project / str(panel.get("file", "panel_%02d.png" % (index + 1)))
        if not panel_path.is_file():
            raise FileNotFoundError("missing comic panel: %s" % panel_path)
        with Image.open(str(panel_path)) as source:
            image = ImageOps.fit(
                source.convert("RGB"),
                (cell_w, cell_h),
                method=_resampling(),
                centering=(0.5, 0.5),
            )
        canvas.paste(image, (x0, y0))
        draw.rectangle(
            (x0, y0, x1 - 1, y1 - 1),
            outline=(15, 15, 15),
            width=PAGE_BORDER,
        )
        _draw_lettering(
            draw,
            rect,
            str(panel.get("caption_kind", "caption")),
            str(panel.get("caption", "")),
        )

    output_path = project / output_name
    canvas.save(str(output_path))
    return output_path
