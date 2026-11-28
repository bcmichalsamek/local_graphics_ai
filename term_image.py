"""Terminal image rendering for local_graphics_ai.

Supported renderers:
  ansi    Universal truecolor half-block renderer (works in any 24-bit terminal)
  caca    chafa/img2txt when installed, otherwise a built-in ASCII/caca fallback
  kitty   Kitty graphics protocol
  iterm   iTerm2 inline-image protocol (also works in WezTerm)
  sixel   Sixel via chafa or img2sixel

The TUI uses the ANSI renderer for its live preview because it can be embedded
in a Textual widget.  Press "p" in the TUI to suspend the app and print the
current image with the selected native protocol.
"""

import argparse
import base64
import os
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple, Union

from PIL import Image, ImageOps
from rich.text import Text

RENDERERS = ["auto", "ansi", "caca", "kitty", "iterm", "sixel"]
ANSI_RAMP = " .,:;irsXA253hMHGS#9B&@"


def _resampling():
    return getattr(getattr(Image, "Resampling", Image), "LANCZOS", 1)


def _fit_image(image: Image.Image, width: int, height: int) -> Image.Image:
    width = max(1, int(width))
    height = max(1, int(height))
    image = image.convert("RGB")
    fitted = ImageOps.contain(image, (width, height), method=_resampling())
    canvas = Image.new("RGB", (width, height), (0, 0, 0))
    x = (width - fitted.width) // 2
    y = (height - fitted.height) // 2
    canvas.paste(fitted, (x, y))
    return canvas


def _load_fitted(path: Union[str, Path], width: int, height: int) -> Image.Image:
    with Image.open(str(path)) as image:
        return _fit_image(image, width, height)


def render_rich_image(path: Union[str, Path], width: int, height: int) -> Text:
    """Render an image as a Rich Text using truecolor half blocks.

    One terminal cell stores two vertical pixels: the upper half block uses the
    top pixel as foreground and the bottom pixel as background.
    """
    width = max(1, int(width))
    height = max(1, int(height))
    pixels = _load_fitted(path, width, height * 2).load()
    text = Text(no_wrap=True, overflow="ignore")
    for y in range(0, height * 2, 2):
        for x in range(width):
            top = pixels[x, y]
            bottom = pixels[x, min(y + 1, height * 2 - 1)]
            style = "#%02x%02x%02x on #%02x%02x%02x" % (
                top[0], top[1], top[2], bottom[0], bottom[1], bottom[2]
            )
            text.append("▀", style=style)
        if y + 2 < height * 2:
            text.append("\n")
    return text


def render_ansi_blocks(path: Union[str, Path], width: int = 80, height: int = 40) -> str:
    """Render an image as an ANSI truecolor half-block string."""
    width = max(1, int(width))
    height = max(1, int(height))
    pixels = _load_fitted(path, width, height * 2).load()
    lines = []
    for y in range(0, height * 2, 2):
        line = []
        for x in range(width):
            top = pixels[x, y]
            bottom = pixels[x, min(y + 1, height * 2 - 1)]
            line.append(
                "\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm▀"
                % (top[0], top[1], top[2], bottom[0], bottom[1], bottom[2])
            )
        line.append("\x1b[0m")
        lines.append("".join(line))
    return "\n".join(lines)


def _xterm_color(r: int, g: int, b: int) -> int:
    if r == g == b:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return 232 + int((r - 8) / 247 * 24)
    return 16 + (36 * int(r / 256 * 6)) + (6 * int(g / 256 * 6)) + int(b / 256 * 6)


def render_ascii_ansi(path: Union[str, Path], width: int = 80, height: int = 40) -> str:
    """Built-in libcaca-style fallback: colored ASCII art."""
    width = max(1, int(width))
    height = max(1, int(height))
    pixels = _load_fitted(path, width, height).load()
    lines = []
    for y in range(height):
        line = []
        for x in range(width):
            r, g, b = pixels[x, y]
            lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
            char = ANSI_RAMP[min(len(ANSI_RAMP) - 1, int(lum * (len(ANSI_RAMP) - 1)))]
            line.append("\x1b[38;5;%dm%s" % (_xterm_color(r, g, b), char))
        line.append("\x1b[0m")
        lines.append("".join(line))
    return "\n".join(lines)


def _tool(name: str) -> Optional[str]:
    return shutil.which(name)


def caca_tool() -> Optional[str]:
    for name in ("chafa", "img2txt", "viu"):
        if _tool(name):
            return name
    return None


def _run_tool(args, timeout=10):
    try:
        result = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
        if result.returncode == 0 and result.stdout:
            return result.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def render_caca_ansi(path: Union[str, Path], width: int = 80, height: int = 40,
                     color: bool = True) -> str:
    """Render with libcaca/chafa when available, otherwise built-in ASCII."""
    tool = caca_tool()
    if tool == "chafa":
        args = ["chafa", "--size", "%dx%d" % (width, height), "--colors", "256",
                "--format", "symbols", str(path)]
        data = _run_tool(args)
        if data:
            return data.decode("utf-8", "replace")
    elif tool == "img2txt":
        args = ["img2txt", "-W", str(width), "-H", str(height), "-f", "ansi", str(path)]
        data = _run_tool(args)
        if data:
            return data.decode("utf-8", "replace")
    elif tool == "viu":
        args = ["viu", "-w", str(width), "-h", str(height), str(path)]
        data = _run_tool(args)
        if data:
            return data.decode("utf-8", "replace")
    return render_ascii_ansi(path, width, height)


def detect_terminal_protocol() -> str:
    env = os.environ
    term = env.get("TERM", "").lower()
    program = env.get("TERM_PROGRAM", "").lower()
    if env.get("KITTY_WINDOW_ID") or "kitty" in term or "kitty" in program:
        return "kitty"
    if program in ("iterm.app", "wezterm") or "iterm" in program:
        return "iterm"
    if "sixel" in term or "sixel" in program or program in ("mlterm", "foot") or "foot" in term:
        return "sixel"
    return "ansi"


def protocol_available(protocol: str) -> bool:
    if protocol in ("ansi", "auto", "caca"):
        return True
    if protocol == "kitty":
        return detect_terminal_protocol() == "kitty"
    if protocol == "iterm":
        return detect_terminal_protocol() == "iterm"
    if protocol == "sixel":
        return bool(_tool("chafa") or _tool("img2sixel"))
    return False


def _png_bytes(path: Union[str, Path]) -> Tuple[bytes, int, int]:
    with Image.open(str(path)) as image:
        image = image.convert("RGB")
        width, height = image.size
        from io import BytesIO

        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue(), width, height


def render_kitty(path: Union[str, Path], width: int, height: int) -> str:
    data, px_w, px_h = _png_bytes(path)
    payload = base64.b64encode(data).decode("ascii")
    chunks = [payload[i:i + 4096] for i in range(0, len(payload), 4096)] or [""]
    out = []
    for index, chunk in enumerate(chunks):
        more = 1 if index < len(chunks) - 1 else 0
        if index == 0:
            out.append(
                "\x1b_Ga=T,f=100,q=2,s=%d,v=%d,c=%d,r=%d,m=%d;%s\x1b\\"
                % (px_w, px_h, width, height, more, chunk)
            )
        else:
            out.append("\x1b_Gm=%d;%s\x1b\\" % (more, chunk))
    return "".join(out)


def render_iterm(path: Union[str, Path], width: int, height: int) -> str:
    data, _, _ = _png_bytes(path)
    payload = base64.b64encode(data).decode("ascii")
    return (
        "\x1b]1337;File=inline=1;preserveAspectRatio=1;"
        "width=%d;height=%d:%s\x07" % (width, height, payload)
    )


def render_sixel(path: Union[str, Path], width: int, height: int) -> Optional[bytes]:
    if _tool("chafa"):
        data = _run_tool(["chafa", "--format", "sixel", "--size",
                          "%dx%d" % (width, height), str(path)])
        if data:
            return data
    if _tool("img2sixel"):
        data = _run_tool(["img2sixel", "-w", str(width), "-h", str(height), str(path)])
        if data:
            return data
    return None


def render_image(path: Union[str, Path], width: int = 80, height: int = 40,
                 renderer: str = "auto") -> Union[str, bytes]:
    """Render an image for direct terminal output."""
    renderer = renderer or "auto"
    if renderer == "auto":
        renderer = detect_terminal_protocol()
    if renderer == "caca":
        return render_caca_ansi(path, width, height)
    if renderer == "ansi":
        return render_ansi_blocks(path, width, height)
    if renderer == "kitty":
        return render_kitty(path, width, height)
    if renderer == "iterm":
        return render_iterm(path, width, height)
    if renderer == "sixel":
        data = render_sixel(path, width, height)
        if data is not None:
            return data
        return render_ansi_blocks(path, width, height)
    return render_ansi_blocks(path, width, height)


def renderer_summary() -> str:
    protocol = detect_terminal_protocol()
    tool = caca_tool() or "built-in ASCII"
    return "terminal=%s caca=%s" % (protocol, tool)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Render an image in the terminal (ANSI, caca, kitty, iTerm2, sixel)."
    )
    parser.add_argument("image", nargs="?", help="Image file to render")
    parser.add_argument("--width", type=int, default=80, help="Width in terminal cells")
    parser.add_argument("--height", type=int, default=40, help="Height in terminal cells")
    parser.add_argument("--renderer", choices=RENDERERS, default="auto",
                        help="Renderer (default: auto-detect)")
    parser.add_argument("--list-renderers", action="store_true",
                        help="Show detected terminal support and exit")
    args = parser.parse_args(argv)

    if args.list_renderers:
        print(renderer_summary())
        for name in RENDERERS:
            print("  %-6s %s" % (name, "yes" if protocol_available(name) else "no"))
        return 0

    if not args.image:
        parser.error("image is required unless --list-renderers is used")
    if not os.path.isfile(args.image):
        print("Image not found: %s" % args.image, file=sys.stderr)
        return 1

    output = render_image(args.image, args.width, args.height, args.renderer)
    if isinstance(output, bytes):
        sys.stdout.buffer.write(output)
        sys.stdout.buffer.write(b"\n")
        sys.stdout.buffer.flush()
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
