# Terminal demo captures

This directory holds short terminal GIF recordings referenced from the
project documentation. Add the captured files here using the names below so
the README and docs stay in sync:

| File | Suggested capture | What it shows |
|------|-------------------|---------------|
| `tui-demo.gif` | `python tui.py --lang en` | The four Zen tabs: `Image`, `Image→Image`, `Comic`, and `Video`, including live preview and status/log panels |
| `cli-demo.gif` | `python generate.py "a paper boat" --frames 8 --output boat.mp4` (and a panel-batch run) | `generate.py` image/video output, `--panel-prompts` comic batch generation, and the resulting files |
| `caca-demo.gif` | `python tui.py --lang en --renderer caca` and `python term_image.py image.png --renderer caca` | Terminal caca/chafa previews in the TUI and standalone renderer |
| `image-viewer-demo.gif` | `python term_image.py image.png --width 80 --height 40` and `Ctrl+P` in the TUI | Native terminal image viewing with ANSI, kitty, iTerm2, or sixel protocols |

Suggested workflows to record:

```bash
# TUI tour: Image -> Image->Image -> Comic -> Video
./venv/bin/python tui.py --lang en

# CLI image, video, and comic panel batch
./venv/bin/python generate.py "a paper boat at sunset" --output outputs/boat.png
./venv/bin/python generate.py "a paper boat" --frames 8 --fps 8 \
  --morph "gentle movement, slight motion" --output outputs/boat.mp4
./venv/bin/python generate.py "comic panels" --panel-prompts job.json \
  --output outputs/comic/page.png --style anime

# Terminal caca renderer
./venv/bin/python tui.py --lang en --renderer caca
./venv/bin/python term_image.py outputs/boat.png --renderer caca

# Image viewer / native preview
./venv/bin/python term_image.py outputs/boat.png --width 80 --height 40
# Inside the TUI press Ctrl+P to suspend it and print the current image.
```

When a GIF is added, embed it in the root `README.md` (or link it from the
relevant doc) using the matching filename, for example:

```markdown
![TUI demo](webimg/tui-demo.gif)
```

Keep captures short (5-15 seconds), reasonably sized (under ~5 MB), and avoid
recording NSFW model output.
