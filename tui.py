"""Textual TUI for local_graphics_ai.

Workspaces:
  1. Image generator (text to image)
  2. Image2Image (init image + strength)
  3. Comic (story idea -> portrait comic page)
  4. Video (prompt -> short mp4 with frame preview)

Languages: Czech, English, Polish.
Terminal preview: ANSI truecolor, caca/chafa, kitty, iTerm2, sixel.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Grid, Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.widget import Widget
from textual.widgets import (
    Button,
    Collapsible,
    Footer,
    Header,
    Input,
    Label,
    RichLog,
    Select,
    Static,
    TabbedContent,
    TabPane,
    TextArea,
)

from comic_core import LAYOUT_ORDER, PANEL_COUNTS, compose_comic_page
from i18n import LANGUAGE_NAMES, LANGUAGES, Translator
from term_image import (
    RENDERERS,
    caca_tool,
    detect_terminal_protocol,
    protocol_available,
    render_caca_ansi,
    render_image,
    render_rich_image,
    renderer_summary,
)
from tui_core import (
    DEFAULT_COMIC_MODEL,
    DEFAULT_MODEL,
    DEFAULT_SIZE,
    DEFAULT_STEPS,
    PRESET_ORDER,
    SD1_PRESETS,
    SIZE_PRESETS,
    STYLES,
    VIDEO_DEFAULT_FPS,
    VIDEO_DEFAULT_FRAMES,
    VIDEO_DEFAULT_SIZE,
    VIDEO_DEFAULT_STEPS,
    VIDEO_LENGTHS,
    VIDEO_MOTIONS,
    ComicParams,
    GenerationParams,
    VideoParams,
    app_dir,
    build_command,
    default_output_dir,
    format_command,
    make_comic_project_dir,
    make_output_path,
    make_random_seed,
    make_video_output_path,
    parse_fps,
    prepare_comic_generation,
    preset_model,
    validate_params,
)


class GenerateRequested(Message):
    def __init__(self, workspace: "WorkspaceBase") -> None:
        self.workspace = workspace
        super().__init__()


class ImagePreview(Widget):
    """Live image/frame preview inside the TUI.

    The live preview always uses the ANSI half-block renderer (or the caca
    renderer when selected).  Native kitty/iTerm2/sixel output is available
    with the "p" binding, which suspends the TUI and prints to the terminal.
    """

    def __init__(self, translator: Translator, **kwargs) -> None:
        super().__init__(**kwargs)
        self._ = translator
        self.image_path = ""
        self.frame_paths: List[str] = []
        self.frame_index = 0
        self.renderer = "auto"

    def set_image(self, path: str) -> None:
        self.image_path = path
        self.frame_paths = []
        self.frame_index = 0
        self.refresh()

    def set_images(self, paths: List[str]) -> None:
        cleaned = [path for path in paths if path and os.path.isfile(path)]
        self.frame_paths = cleaned
        self.frame_index = 0
        self.image_path = cleaned[0] if cleaned else ""
        self.refresh()

    def advance_frame(self) -> None:
        if len(self.frame_paths) <= 1:
            return
        self.frame_index = (self.frame_index + 1) % len(self.frame_paths)
        self.image_path = self.frame_paths[self.frame_index]
        self.refresh()

    def current_frame_label(self) -> str:
        if len(self.frame_paths) > 1:
            return "%d/%d" % (self.frame_index + 1, len(self.frame_paths))
        return ""

    def clear(self) -> None:
        self.image_path = ""
        self.frame_paths = []
        self.frame_index = 0
        self.refresh()

    def render(self) -> Text:
        if not self.image_path or not os.path.isfile(self.image_path):
            return Text(self._("preview.empty"), style="dim")
        width = max(10, self.size.width or 40)
        height = max(4, self.size.height or 12)
        if self.renderer == "caca":
            try:
                rendered = Text.from_ansi(render_caca_ansi(self.image_path, width, height))
                rendered.no_wrap = True
                return rendered
            except Exception:
                pass
        try:
            return render_rich_image(self.image_path, width, height)
        except Exception as exc:
            return Text("Preview error: %s" % exc, style="red")


class WorkspaceBase(Container):
    """Shared form state, side preview, log, status and process plumbing."""

    def __init__(self, prefix: str, translator: Translator,
                 output_dir: Path, **kwargs) -> None:
        kwargs.setdefault("classes", "workspace")
        super().__init__(**kwargs)
        self.prefix = prefix
        self._ = translator
        self.output_dir = output_dir
        self.mode = prefix
        self._updating_model = False
        self._status_key = "status.ready"
        self._status_args = {}
        self._preview_timer = None
        self._generate_label_key = "button.generate"

    def _wid(self, name: str) -> str:
        return "%s-%s" % (self.prefix, name)

    def compose_side(self) -> ComposeResult:
        yield Label(self._("preview.title"), id=self._wid("preview-label"))
        yield ImagePreview(self._, id=self._wid("preview"), classes="preview")
        yield Label(self._("log.title"), id=self._wid("log-label"))
        yield RichLog(
            max_lines=2000,
            min_width=20,
            wrap=True,
            id=self._wid("log"),
            classes="log",
        )

    def on_mount(self) -> None:
        self.set_status_key("status.ready")
        self.append_log(self._("workspace.%s.desc" % self.mode))

    def get_params(self):
        raise NotImplementedError

    def prepare_generation(self, params) -> None:
        """Optional hook to write job/manifest files before generation."""

    def finalize_result(self, params) -> Optional[str]:
        """Finalize output and set preview; return main output path or None."""
        if os.path.isfile(params.output):
            self.set_preview(params.output)
            return params.output
        return None

    def handle_output_line(self, line: str) -> None:
        self.append_log(line)

    def set_running(self, running: bool) -> None:
        self.query_one("#" + self._wid("generate"), Button).disabled = running
        self.query_one("#" + self._wid("cancel"), Button).disabled = not running
        if running:
            self.stop_preview_timer()

    def set_status_key(self, key: str, kind: str = "info", **kwargs) -> None:
        self._status_key = key
        self._status_args = kwargs
        self._update_status(self._(key, **kwargs), kind)

    def set_status_text(self, text: str, kind: str = "info") -> None:
        self._status_key = ""
        self._status_args = {}
        self._update_status(text, kind)

    def _update_status(self, text: str, kind: str) -> None:
        status = self.query_one("#" + self._wid("status"), Static)
        status.update(text)
        color = {
            "error": "red",
            "success": "green",
            "warning": "yellow",
        }.get(kind)
        status.styles.color = color

    def append_log(self, text: str) -> None:
        self.query_one("#" + self._wid("log"), RichLog).write(text)

    def set_preview(self, path: str) -> None:
        self.query_one("#" + self._wid("preview"), ImagePreview).set_image(path)

    def set_preview_frames(self, paths: List[str], fps: int = 8) -> None:
        preview = self.query_one("#" + self._wid("preview"), ImagePreview)
        preview.set_images(paths)
        self.stop_preview_timer()
        if len(paths) > 1:
            display_fps = max(1, min(int(fps), 4))
            self._preview_timer = self.set_interval(
                1.0 / display_fps, self._advance_preview
            )

    def _advance_preview(self) -> None:
        try:
            preview = self.query_one("#" + self._wid("preview"), ImagePreview)
            preview.advance_frame()
            label = preview.current_frame_label()
            if label and self._status_key == "":
                # Keep any progress text stable; frame indicator is in the log.
                pass
        except Exception:
            pass

    def stop_preview_timer(self) -> None:
        if self._preview_timer is not None:
            try:
                self._preview_timer.stop()
            except Exception:
                pass
            self._preview_timer = None

    def on_unmount(self) -> None:
        self.stop_preview_timer()

    def set_renderer(self, renderer: str) -> None:
        preview = self.query_one("#" + self._wid("preview"), ImagePreview)
        preview.renderer = renderer
        preview.refresh()

    def current_image(self) -> str:
        return self.query_one("#" + self._wid("preview"), ImagePreview).image_path

    def focus_prompt(self) -> None:
        self.query_one("#" + self._wid("prompt"), TextArea).focus()

    def _sync_preset_model(self, preset: str) -> None:
        if preset and preset != "custom" and preset in STYLES:
            self._updating_model = True
            self.query_one("#" + self._wid("model"), Input).value = preset_model(preset)
            self._updating_model = False
        if preset in ("big", "big2", "big3"):
            size = self.query_one("#" + self._wid("size"), Select)
            if size.value == DEFAULT_SIZE:
                size.value = "1024x1024"

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id != self._wid("preset"):
            return
        self._sync_preset_model(str(event.value))

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != self._wid("model") or self._updating_model:
            return
        preset = self.query_one("#" + self._wid("preset"), Select)
        current = preset.value
        if current is Select.BLANK or current is None:
            return
        if current != "custom" and event.value.strip() != preset_model(str(current)):
            preset.value = "custom"

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == self._wid("generate"):
            self.post_message(GenerateRequested(self))
        elif event.button.id == self._wid("cancel"):
            app = self.app
            if hasattr(app, "cancel_generation"):
                app.cancel_generation()
        elif event.button.id == self._wid("preview-button"):
            app = self.app
            if hasattr(app, "preview_in_terminal"):
                app.preview_in_terminal(self)

    def retranslate(self) -> None:
        self.query_one("#" + self._wid("generate"), Button).label = self._(
            self._generate_label_key
        )
        self.query_one("#" + self._wid("cancel"), Button).label = self._("button.cancel")
        self.query_one("#" + self._wid("preview-button"), Button).label = self._(
            "button.preview"
        )
        self.query_one("#" + self._wid("preview-label"), Label).update(
            self._("preview.title")
        )
        self.query_one("#" + self._wid("log-label"), Label).update(self._("log.title"))
        if self._status_key:
            self.set_status_key(self._status_key, **self._status_args)


class GeneratorWorkspace(WorkspaceBase):
    """Image generator / image2image form + preview + log."""

    def __init__(self, mode: str, prefix: str, translator: Translator,
                 output_dir: Path, **kwargs) -> None:
        super().__init__(prefix, translator, output_dir, **kwargs)
        self.mode = mode

    def compose(self) -> ComposeResult:
        preset_options = [(self._("preset.%s" % key), key) for key in PRESET_ORDER]
        size_options = [(size, size) for size in SIZE_PRESETS]

        with Vertical(classes="form"):
            with VerticalScroll(classes="fields"):
                with Horizontal(classes="promptrow"):
                    with Vertical(classes="field promptfield"):
                        yield Label(self._("field.prompt"), id=self._wid("prompt-label"))
                        yield TextArea(
                            "",
                            placeholder=self._("field.prompt.placeholder"),
                            classes="prompt",
                            id=self._wid("prompt"),
                        )
                    with Vertical(classes="field negfield"):
                        yield Label(self._("field.negative"), id=self._wid("negative-label"))
                        yield TextArea(
                            "",
                            placeholder=self._("field.negative.placeholder"),
                            classes="negative",
                            id=self._wid("negative"),
                        )

                with Grid(classes="grid2"):
                    with Vertical(classes="field"):
                        yield Label(self._("field.preset"), id=self._wid("preset-label"))
                        yield Select(
                            preset_options,
                            value="fast",
                            allow_blank=False,
                            id=self._wid("preset"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("field.size"), id=self._wid("size-label"))
                        yield Select(
                            size_options,
                            value=DEFAULT_SIZE,
                            allow_blank=False,
                            id=self._wid("size"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("field.model"), id=self._wid("model-label"))
                        yield Input(
                            value=DEFAULT_MODEL,
                            placeholder=self._("field.model.placeholder"),
                            id=self._wid("model"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("field.steps"), id=self._wid("steps-label"))
                        yield Input(
                            value=str(DEFAULT_STEPS),
                            placeholder="25",
                            id=self._wid("steps"),
                        )

                if self.mode == "img2img":
                    with Horizontal(classes="promptrow"):
                        with Vertical(classes="field promptfield"):
                            yield Label(self._("field.init_image"), id=self._wid("init-label"))
                            yield Input(
                                "",
                                placeholder=self._("field.init_image.placeholder"),
                                id=self._wid("init"),
                            )
                        with Vertical(classes="field negfield"):
                            yield Label(self._("field.strength"), id=self._wid("strength-label"))
                            yield Input(
                                "0.70",
                                placeholder="0.70",
                                id=self._wid("strength"),
                            )

            with Horizontal(classes="actions"):
                yield Button(
                    self._("button.generate"),
                    variant="primary",
                    id=self._wid("generate"),
                )
                yield Button(
                    self._("button.cancel"),
                    variant="error",
                    id=self._wid("cancel"),
                    disabled=True,
                )
                yield Button(
                    self._("button.preview"),
                    variant="default",
                    id=self._wid("preview-button"),
                )

            yield Static(self._("status.ready"), classes="status", id=self._wid("status"))

        with Vertical(classes="side"):
            yield from self.compose_side()

    def get_params(self) -> GenerationParams:
        preset = self.query_one("#" + self._wid("preset"), Select).value
        if preset is Select.BLANK or preset is None:
            preset = "fast"
        prompt = self.query_one("#" + self._wid("prompt"), TextArea).text
        negative = self.query_one("#" + self._wid("negative"), TextArea).text
        size = self.query_one("#" + self._wid("size"), Select).value
        if size is Select.BLANK or size is None:
            size = DEFAULT_SIZE
        model = self.query_one("#" + self._wid("model"), Input).value
        steps = self.query_one("#" + self._wid("steps"), Input).value
        init_image = ""
        strength = "0.70"
        if self.mode == "img2img":
            init_image = self.query_one("#" + self._wid("init"), Input).value
            strength = self.query_one("#" + self._wid("strength"), Input).value
        output = str(make_output_path(self.output_dir, self.mode, str(preset)))
        return GenerationParams(
            mode=self.mode,
            prompt=prompt,
            negative=negative,
            preset=str(preset),
            size=str(size),
            model=model,
            steps=steps,
            output=output,
            init_image=init_image,
            strength=strength,
        )

    def retranslate(self) -> None:
        for name, key in (
            ("prompt-label", "field.prompt"),
            ("negative-label", "field.negative"),
            ("preset-label", "field.preset"),
            ("size-label", "field.size"),
            ("model-label", "field.model"),
            ("steps-label", "field.steps"),
        ):
            self.query_one("#" + self._wid(name), Label).update(self._(key))
        if self.mode == "img2img":
            self.query_one("#" + self._wid("init-label"), Label).update(self._("field.init_image"))
            self.query_one("#" + self._wid("strength-label"), Label).update(self._("field.strength"))

        self.query_one("#" + self._wid("prompt"), TextArea).placeholder = self._(
            "field.prompt.placeholder"
        )
        self.query_one("#" + self._wid("negative"), TextArea).placeholder = self._(
            "field.negative.placeholder"
        )
        self.query_one("#" + self._wid("model"), Input).placeholder = self._(
            "field.model.placeholder"
        )
        if self.mode == "img2img":
            self.query_one("#" + self._wid("init"), Input).placeholder = self._(
                "field.init_image.placeholder"
            )

        preset = self.query_one("#" + self._wid("preset"), Select)
        current_preset = preset.value
        preset.set_options(
            [(self._("preset.%s" % key), key) for key in PRESET_ORDER]
        )
        if current_preset is not Select.BLANK and current_preset is not None:
            preset.value = current_preset
        super().retranslate()


class ComicWorkspace(WorkspaceBase):
    """Zen comic workspace: story idea + smart storyboard + portrait page."""

    def __init__(self, translator: Translator, output_dir: Path,
                 **kwargs) -> None:
        super().__init__("comic", translator, output_dir, **kwargs)
        self.mode = "comic"
        self._generate_label_key = "button.create_comic"
        self._manifest: Optional[Dict] = None

    def compose(self) -> ComposeResult:
        preset_options = [(self._("preset.%s" % key), key) for key in PRESET_ORDER]
        size_options = [(size, size) for size in SIZE_PRESETS]
        panel_options = [
            (self._("comic.panels.%s" % count), count) for count in PANEL_COUNTS
        ]
        layout_options = [
            (self._("comic.layout.%s" % name), name) for name in LAYOUT_ORDER
        ]
        with Vertical(classes="form"):
            with VerticalScroll(classes="fields"):
                with Vertical(classes="field"):
                    yield Label(self._("comic.story"), id=self._wid("prompt-label"))
                    yield TextArea(
                        "",
                        placeholder=self._("comic.story.placeholder"),
                        classes="prompt",
                        id=self._wid("prompt"),
                    )
                with Grid(classes="grid2"):
                    with Vertical(classes="field"):
                        yield Label(self._("field.preset"), id=self._wid("preset-label"))
                        yield Select(
                            preset_options,
                            value="anime",
                            allow_blank=False,
                            id=self._wid("preset"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("comic.panels"), id=self._wid("panels-label"))
                        yield Select(
                            panel_options,
                            value="4",
                            allow_blank=False,
                            id=self._wid("panels"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("field.size"), id=self._wid("size-label"))
                        yield Select(
                            size_options,
                            value=DEFAULT_SIZE,
                            allow_blank=False,
                            id=self._wid("size"),
                        )
                with Collapsible(
                    title=self._("label.advanced"),
                    collapsed=True,
                    id=self._wid("advanced"),
                    classes="advanced",
                ):
                    with Vertical(classes="field"):
                        yield Label(self._("comic.layout"), id=self._wid("layout-label"))
                        yield Select(
                            layout_options,
                            value="auto",
                            allow_blank=False,
                            id=self._wid("layout"),
                        )
                    with Grid(classes="grid2"):
                        with Vertical(classes="field"):
                            yield Label(self._("field.model"), id=self._wid("model-label"))
                            yield Input(
                                value=DEFAULT_COMIC_MODEL,
                                placeholder=self._("field.model.placeholder"),
                                id=self._wid("model"),
                            )
                        with Vertical(classes="field"):
                            yield Label(self._("field.steps"), id=self._wid("steps-label"))
                            yield Input(
                                value=str(DEFAULT_STEPS),
                                placeholder="25",
                                id=self._wid("steps"),
                            )
                        with Vertical(classes="field"):
                            yield Label(self._("field.negative"), id=self._wid("negative-label"))
                            yield Input(
                                "",
                                placeholder=self._("field.negative.placeholder"),
                                id=self._wid("negative"),
                            )
                        with Vertical(classes="field"):
                            yield Label(self._("comic.seed"), id=self._wid("seed-label"))
                            yield Input(
                                "",
                                placeholder=self._("comic.seed.placeholder"),
                                id=self._wid("seed"),
                            )
                    with Vertical(classes="field"):
                        yield Label(self._("comic.script"), id=self._wid("script-label"))
                        yield TextArea(
                            "",
                            placeholder=self._("comic.script.placeholder"),
                            id=self._wid("script"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("comic.captions"), id=self._wid("captions-label"))
                        yield TextArea(
                            "",
                            placeholder=self._("comic.captions.placeholder"),
                            id=self._wid("captions"),
                        )

            with Horizontal(classes="actions"):
                yield Button(
                    self._("button.create_comic"),
                    variant="primary",
                    id=self._wid("generate"),
                )
                yield Button(
                    self._("button.cancel"),
                    variant="error",
                    id=self._wid("cancel"),
                    disabled=True,
                )
                yield Button(
                    self._("button.preview"),
                    variant="default",
                    id=self._wid("preview-button"),
                )
            yield Static(self._("status.ready"), classes="status", id=self._wid("status"))
        with Vertical(classes="side"):
            yield from self.compose_side()

    def get_params(self) -> ComicParams:
        preset = self.query_one("#" + self._wid("preset"), Select).value
        if preset is Select.BLANK or preset is None:
            preset = "anime"
        size = self.query_one("#" + self._wid("size"), Select).value
        if size is Select.BLANK or size is None:
            size = DEFAULT_SIZE
        panels = self.query_one("#" + self._wid("panels"), Select).value
        if panels is Select.BLANK or panels is None:
            panels = "4"
        layout = self.query_one("#" + self._wid("layout"), Select).value
        if layout is Select.BLANK or layout is None:
            layout = "auto"
        project_dir = make_comic_project_dir(self.output_dir, str(preset))
        return ComicParams(
            prompt=self.query_one("#" + self._wid("prompt"), TextArea).text,
            negative=self.query_one("#" + self._wid("negative"), Input).value,
            preset=str(preset),
            panels=str(panels),
            layout=str(layout),
            size=str(size),
            model=self.query_one("#" + self._wid("model"), Input).value,
            steps=self.query_one("#" + self._wid("steps"), Input).value,
            seed=self.query_one("#" + self._wid("seed"), Input).value,
            script=self.query_one("#" + self._wid("script"), TextArea).text,
            captions=self.query_one("#" + self._wid("captions"), TextArea).text,
            output=str(project_dir),
        )

    def prepare_generation(self, params: ComicParams) -> None:
        self._manifest = prepare_comic_generation(params)
        self.append_log(self._("msg.comic.plan", layout=self._manifest["layout"],
                               seed=self._manifest["seed"]))

    def finalize_result(self, params: ComicParams) -> Optional[str]:
        if not self._manifest:
            return None
        try:
            page_path = compose_comic_page(self._manifest, params.output)
        except Exception as exc:
            self.append_log("Comic compose error: %s" % exc)
            return None
        if page_path.is_file():
            self.set_preview(str(page_path))
            return str(page_path)
        return None

    def handle_output_line(self, line: str) -> None:
        self.append_log(line)
        stripped = line.strip()
        if stripped.startswith("PANEL "):
            self.set_status_text(stripped)

    def retranslate(self) -> None:
        labels = (
            ("prompt-label", "comic.story"),
            ("preset-label", "field.preset"),
            ("panels-label", "comic.panels"),
            ("size-label", "field.size"),
            ("layout-label", "comic.layout"),
            ("model-label", "field.model"),
            ("steps-label", "field.steps"),
            ("negative-label", "field.negative"),
            ("seed-label", "comic.seed"),
            ("script-label", "comic.script"),
            ("captions-label", "comic.captions"),
        )
        for name, key in labels:
            self.query_one("#" + self._wid(name), Label).update(self._(key))

        self.query_one("#" + self._wid("prompt"), TextArea).placeholder = self._(
            "comic.story.placeholder"
        )
        self.query_one("#" + self._wid("script"), TextArea).placeholder = self._(
            "comic.script.placeholder"
        )
        self.query_one("#" + self._wid("captions"), TextArea).placeholder = self._(
            "comic.captions.placeholder"
        )
        self.query_one("#" + self._wid("negative"), Input).placeholder = self._(
            "field.negative.placeholder"
        )
        self.query_one("#" + self._wid("model"), Input).placeholder = self._(
            "field.model.placeholder"
        )
        self.query_one("#" + self._wid("seed"), Input).placeholder = self._(
            "comic.seed.placeholder"
        )

        preset = self.query_one("#" + self._wid("preset"), Select)
        current_preset = preset.value
        preset.set_options(
            [(self._("preset.%s" % key), key) for key in PRESET_ORDER]
        )
        if current_preset is not Select.BLANK and current_preset is not None:
            preset.value = current_preset

        panels = self.query_one("#" + self._wid("panels"), Select)
        current_panels = panels.value
        panels.set_options(
            [(self._("comic.panels.%s" % count), count) for count in PANEL_COUNTS]
        )
        if current_panels is not Select.BLANK and current_panels is not None:
            panels.value = current_panels

        layout = self.query_one("#" + self._wid("layout"), Select)
        current_layout = layout.value
        layout.set_options(
            [(self._("comic.layout.%s" % name), name) for name in LAYOUT_ORDER]
        )
        if current_layout is not Select.BLANK and current_layout is not None:
            layout.value = current_layout

        self.query_one("#" + self._wid("advanced"), Collapsible).title = self._(
            "label.advanced"
        )
        super().retranslate()


class VideoWorkspace(WorkspaceBase):
    """Zen video workspace: prompt + motion/length presets + frame preview."""

    def __init__(self, translator: Translator, output_dir: Path,
                 **kwargs) -> None:
        super().__init__("video", translator, output_dir, **kwargs)
        self.mode = "video"
        self._generate_label_key = "button.create_video"

    def compose(self) -> ComposeResult:
        preset_options = [(self._("preset.%s" % key), key) for key in PRESET_ORDER]
        size_options = [(size, size) for size in SIZE_PRESETS]
        motion_options = [
            (self._("video.motion.%s" % name), name) for name in VIDEO_MOTIONS
        ]
        length_options = [
            (self._("video.length.%s" % frames), frames) for frames in VIDEO_LENGTHS
        ]
        with Vertical(classes="form"):
            with VerticalScroll(classes="fields"):
                with Vertical(classes="field"):
                    yield Label(self._("field.prompt"), id=self._wid("prompt-label"))
                    yield TextArea(
                        "",
                        placeholder=self._("video.prompt.placeholder"),
                        classes="prompt",
                        id=self._wid("prompt"),
                    )
                with Grid(classes="grid2"):
                    with Vertical(classes="field"):
                        yield Label(self._("video.motion"), id=self._wid("motion-label"))
                        yield Select(
                            motion_options,
                            value="gentle",
                            allow_blank=False,
                            id=self._wid("motion"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("video.length"), id=self._wid("length-label"))
                        yield Select(
                            length_options,
                            value=VIDEO_DEFAULT_FRAMES,
                            allow_blank=False,
                            id=self._wid("length"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("field.preset"), id=self._wid("preset-label"))
                        yield Select(
                            preset_options,
                            value="fast",
                            allow_blank=False,
                            id=self._wid("preset"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("field.size"), id=self._wid("size-label"))
                        yield Select(
                            size_options,
                            value=VIDEO_DEFAULT_SIZE,
                            allow_blank=False,
                            id=self._wid("size"),
                        )
                with Collapsible(
                    title=self._("label.advanced"),
                    collapsed=True,
                    id=self._wid("advanced"),
                    classes="advanced",
                ):
                    with Vertical(classes="field"):
                        yield Label(self._("video.change"), id=self._wid("morph-label"))
                        yield Input(
                            "",
                            placeholder=self._("video.change.placeholder"),
                            id=self._wid("morph"),
                        )
                    with Vertical(classes="field"):
                        yield Label(self._("field.negative"), id=self._wid("negative-label"))
                        yield Input(
                            "",
                            placeholder=self._("field.negative.placeholder"),
                            id=self._wid("negative"),
                        )
                    with Grid(classes="grid2"):
                        with Vertical(classes="field"):
                            yield Label(self._("field.model"), id=self._wid("model-label"))
                            yield Input(
                                value=DEFAULT_MODEL,
                                placeholder=self._("field.model.placeholder"),
                                id=self._wid("model"),
                            )
                        with Vertical(classes="field"):
                            yield Label(self._("field.steps"), id=self._wid("steps-label"))
                            yield Input(
                                value=str(VIDEO_DEFAULT_STEPS),
                                placeholder="12",
                                id=self._wid("steps"),
                            )
                        with Vertical(classes="field"):
                            yield Label(self._("video.fps"), id=self._wid("fps-label"))
                            yield Input(
                                value=str(VIDEO_DEFAULT_FPS),
                                placeholder="8",
                                id=self._wid("fps"),
                            )
                        with Vertical(classes="field"):
                            yield Label(self._("video.seed"), id=self._wid("seed-label"))
                            yield Input(
                                value=str(make_random_seed()),
                                placeholder="auto",
                                id=self._wid("seed"),
                            )

            with Horizontal(classes="actions"):
                yield Button(
                    self._("button.create_video"),
                    variant="primary",
                    id=self._wid("generate"),
                )
                yield Button(
                    self._("button.cancel"),
                    variant="error",
                    id=self._wid("cancel"),
                    disabled=True,
                )
                yield Button(
                    self._("button.preview"),
                    variant="default",
                    id=self._wid("preview-button"),
                )
            yield Static(self._("status.ready"), classes="status", id=self._wid("status"))
        with Vertical(classes="side"):
            yield from self.compose_side()

    def on_mount(self) -> None:
        super().on_mount()
        if not shutil.which("ffmpeg"):
            self.append_log(self._("video.ffmpeg_missing"))
            self.set_status_text(self._("video.ffmpeg_missing"), "warning")

    def get_params(self) -> VideoParams:
        preset = self.query_one("#" + self._wid("preset"), Select).value
        if preset is Select.BLANK or preset is None:
            preset = "fast"
        size = self.query_one("#" + self._wid("size"), Select).value
        if size is Select.BLANK or size is None:
            size = VIDEO_DEFAULT_SIZE
        motion = self.query_one("#" + self._wid("motion"), Select).value
        if motion is Select.BLANK or motion is None:
            motion = "gentle"
        frames = self.query_one("#" + self._wid("length"), Select).value
        if frames is Select.BLANK or frames is None:
            frames = VIDEO_DEFAULT_FRAMES
        output = str(make_video_output_path(self.output_dir, str(preset)))
        return VideoParams(
            prompt=self.query_one("#" + self._wid("prompt"), TextArea).text,
            negative=self.query_one("#" + self._wid("negative"), Input).value,
            preset=str(preset),
            size=str(size),
            model=self.query_one("#" + self._wid("model"), Input).value,
            steps=self.query_one("#" + self._wid("steps"), Input).value,
            fps=self.query_one("#" + self._wid("fps"), Input).value,
            frames=str(frames),
            morph=self.query_one("#" + self._wid("morph"), Input).value,
            motion=str(motion),
            seed=self.query_one("#" + self._wid("seed"), Input).value,
            output=output,
        )

    def prepare_generation(self, params: VideoParams) -> None:
        if not shutil.which("ffmpeg"):
            self.append_log(self._("video.ffmpeg_missing"))

    def on_select_changed(self, event: Select.Changed) -> None:
        super().on_select_changed(event)
        if event.select.id == self._wid("motion"):
            if str(event.value) == "smooth":
                preset = self.query_one("#" + self._wid("preset"), Select)
                current = preset.value
                if current is not Select.BLANK and current is not None:
                    if str(current) not in SD1_PRESETS:
                        preset.value = "fast"
                        self.notify(
                            self._("video.motion.smooth_sd1"),
                            severity="warning",
                        )

    def finalize_result(self, params: VideoParams) -> Optional[str]:
        if not os.path.isfile(params.output):
            return None
        frames_dir = Path(os.path.splitext(params.output)[0])
        frames: List[str] = []
        if frames_dir.is_dir():
            frames = [str(path) for path in sorted(frames_dir.glob("frame_*.png"))]
        if frames:
            try:
                fps = parse_fps(params.fps)
            except Exception:
                fps = VIDEO_DEFAULT_FPS
            self.set_preview_frames(frames, fps)
        return params.output

    def handle_output_line(self, line: str) -> None:
        self.append_log(line)
        stripped = line.strip()
        if stripped.startswith("Frame "):
            self.set_status_text(stripped)

    def retranslate(self) -> None:
        labels = (
            ("prompt-label", "field.prompt"),
            ("motion-label", "video.motion"),
            ("length-label", "video.length"),
            ("preset-label", "field.preset"),
            ("size-label", "field.size"),
            ("morph-label", "video.change"),
            ("negative-label", "field.negative"),
            ("model-label", "field.model"),
            ("steps-label", "field.steps"),
            ("fps-label", "video.fps"),
            ("seed-label", "video.seed"),
        )
        for name, key in labels:
            self.query_one("#" + self._wid(name), Label).update(self._(key))

        self.query_one("#" + self._wid("prompt"), TextArea).placeholder = self._(
            "video.prompt.placeholder"
        )
        self.query_one("#" + self._wid("morph"), Input).placeholder = self._(
            "video.change.placeholder"
        )
        self.query_one("#" + self._wid("negative"), Input).placeholder = self._(
            "field.negative.placeholder"
        )
        self.query_one("#" + self._wid("model"), Input).placeholder = self._(
            "field.model.placeholder"
        )

        motion = self.query_one("#" + self._wid("motion"), Select)
        current_motion = motion.value
        motion.set_options(
            [(self._("video.motion.%s" % name), name) for name in VIDEO_MOTIONS]
        )
        if current_motion is not Select.BLANK and current_motion is not None:
            motion.value = current_motion

        length = self.query_one("#" + self._wid("length"), Select)
        current_length = length.value
        length.set_options(
            [(self._("video.length.%s" % frames), frames) for frames in VIDEO_LENGTHS]
        )
        if current_length is not Select.BLANK and current_length is not None:
            length.value = current_length

        preset = self.query_one("#" + self._wid("preset"), Select)
        current_preset = preset.value
        preset.set_options(
            [(self._("preset.%s" % key), key) for key in PRESET_ORDER]
        )
        if current_preset is not Select.BLANK and current_preset is not None:
            preset.value = current_preset

        self.query_one("#" + self._wid("advanced"), Collapsible).title = self._(
            "label.advanced"
        )
        super().retranslate()


class LocalGraphicsApp(App):
    CSS = """
    Screen {
        background: $surface;
    }

    #topbar {
        height: 3;
        dock: top;
        padding: 0 1;
        background: $panel;
        align: left middle;
    }

    #topbar Label {
        width: auto;
        margin: 0 1 0 0;
        content-align: left middle;
    }

    #topbar Select {
        width: 20;
        margin: 0 2 0 0;
    }

    #renderer-info {
        width: 1fr;
        color: $text-muted;
        content-align: right middle;
    }

    TabbedContent {
        height: 1fr;
    }

    .workspace {
        layout: horizontal;
        height: 1fr;
        padding: 1;
    }

    .form {
        width: 1fr;
        min-width: 34;
        padding: 0 1 0 0;
    }

    .fields {
        height: 1fr;
    }

    .side {
        width: 1fr;
        min-width: 30;
    }

    .hint {
        color: $text-muted;
        margin-bottom: 1;
    }

    .field {
        height: auto;
    }

    .field Label {
        height: 1;
    }

    .promptrow {
        height: auto;
    }

    .promptfield {
        width: 1fr;
        margin-right: 1;
    }

    .negfield {
        width: 1fr;
    }

    .grid2 {
        grid-size: 2;
        grid-columns: 1fr 1fr;
        grid-gutter: 0 1;
        height: auto;
        margin-bottom: 1;
    }

    TextArea {
        height: 5;
        border: round $primary;
    }

    TextArea.negative {
        height: 4;
    }

    Input {
        height: 1;
        border: none;
        background: $boost;
    }

    Select {
        height: 3;
        width: 1fr;
        border: none;
        background: $boost;
        color: $text;
    }

    Collapsible {
        margin-top: 1;
        height: auto;
    }

    .advanced TextArea {
        height: 3;
    }

    .actions {
        height: 3;
        margin-top: 1;
    }

    .actions Button {
        margin-right: 1;
    }

    .status {
        width: 1fr;
        min-height: 1;
        color: $text-muted;
    }

    ImagePreview {
        height: 1fr;
        min-height: 8;
        border: round $accent;
        padding: 0 1;
        overflow: hidden;
    }

    .log {
        height: 9;
        border: round $primary;
        margin-top: 1;
    }
    """

    BINDINGS = [
        Binding("ctrl+1", "show_generate", "Image", priority=True),
        Binding("ctrl+2", "show_img2img", "Image2Image", priority=True),
        Binding("ctrl+3", "show_comic", "Comic", priority=True),
        Binding("ctrl+4", "show_video", "Video", priority=True),
        Binding("ctrl+l", "cycle_language", "Language", priority=True),
        Binding("ctrl+r", "cycle_renderer", "Renderer", priority=True),
        Binding("ctrl+p", "preview_terminal", "Preview", priority=True),
        Binding("ctrl+q", "quit", "Quit", priority=True),
    ]

    def __init__(self, lang: str = "cs", renderer: str = "auto",
                 output_dir: Optional[str] = None) -> None:
        super().__init__()
        self.translator = Translator(lang)
        self.renderer_mode = renderer if renderer in RENDERERS else "auto"
        self.output_dir = Path(output_dir) if output_dir else default_output_dir()
        self.current_process = None
        self._generation_running = False
        self._generation_workspace = None
        self._cancel_requested = False

    def _(self, key: str, **kwargs) -> str:
        return self.translator.t(key, **kwargs)

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="topbar"):
            yield Label(self._("app.language"), id="lang-label")
            yield Select(
                [(LANGUAGE_NAMES[lang], lang) for lang in LANGUAGES],
                value=self.translator.language,
                allow_blank=False,
                id="lang-select",
            )
            yield Label(self._("app.renderer"), id="renderer-label")
            yield Select(
                [(self._("renderer.%s" % name), name) for name in RENDERERS],
                value=self.renderer_mode,
                allow_blank=False,
                id="renderer-select",
            )
            yield Static(renderer_summary(), id="renderer-info")
        with TabbedContent(initial="gen", id="workspaces"):
            with TabPane(self._("workspace.generate"), id="gen"):
                yield GeneratorWorkspace("generate", "gen", self.translator, self.output_dir)
            with TabPane(self._("workspace.img2img"), id="img2img"):
                yield GeneratorWorkspace("img2img", "img2img", self.translator, self.output_dir)
            with TabPane(self._("workspace.comic"), id="comic"):
                yield ComicWorkspace(self.translator, self.output_dir)
            with TabPane(self._("workspace.video"), id="video"):
                yield VideoWorkspace(self.translator, self.output_dir)
        yield Footer()

    def on_mount(self) -> None:
        self.title = self._("app.title")
        self.sub_title = self._("app.subtitle")
        self._update_renderer_info()
        self.query_one("#gen-prompt", TextArea).focus()
        self.query_one("#gen-log", RichLog).write(self._("msg.keys"))
        self.query_one("#gen-log", RichLog).write(self._("msg.preview_hint"))

    def _workspaces(self) -> List[WorkspaceBase]:
        return list(self.query(WorkspaceBase))

    def workspace(self, mode: str) -> WorkspaceBase:
        for workspace in self._workspaces():
            if workspace.prefix == mode:
                return workspace
        raise KeyError("unknown workspace: %s" % mode)

    def _active_workspace(self) -> Optional[WorkspaceBase]:
        try:
            pane_id = self.query_one("#workspaces", TabbedContent).active
        except Exception:
            return None
        for workspace in self._workspaces():
            if workspace.prefix == pane_id:
                return workspace
        return None

    def _update_renderer_info(self) -> None:
        info = "%s · %s" % (self._("status.renderer", renderer=self._("renderer.%s" % self.renderer_mode)),
                            renderer_summary())
        self.query_one("#renderer-info", Static).update(info)

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "lang-select":
            self.translator.set_language(str(event.value))
            self.retranslate()
        elif event.select.id == "renderer-select":
            self.renderer_mode = str(event.value)
            for workspace in self._workspaces():
                workspace.set_renderer(self.renderer_mode)
            self._update_renderer_info()
            self.notify(self._("msg.renderer_set",
                               renderer=self._("renderer.%s" % self.renderer_mode)))

    def retranslate(self) -> None:
        self.title = self._("app.title")
        self.sub_title = self._("app.subtitle")
        self.query_one("#lang-label", Label).update(self._("app.language"))
        self.query_one("#renderer-label", Label).update(self._("app.renderer"))
        renderer_select = self.query_one("#renderer-select", Select)
        renderer_select.set_options(
            [(self._("renderer.%s" % name), name) for name in RENDERERS]
        )
        renderer_select.value = self.renderer_mode
        self._update_renderer_info()

        tabs = self.query_one("#workspaces", TabbedContent)
        tabs.get_tab("gen").label = self._("workspace.generate")
        tabs.get_tab("img2img").label = self._("workspace.img2img")
        tabs.get_tab("comic").label = self._("workspace.comic")
        tabs.get_tab("video").label = self._("workspace.video")

        for workspace in self._workspaces():
            workspace.retranslate()

    def action_show_generate(self) -> None:
        self.query_one("#workspaces", TabbedContent).active = "gen"
        self.query_one("#gen-prompt", TextArea).focus()

    def action_show_img2img(self) -> None:
        self.query_one("#workspaces", TabbedContent).active = "img2img"
        self.query_one("#img2img-prompt", TextArea).focus()

    def action_show_comic(self) -> None:
        self.query_one("#workspaces", TabbedContent).active = "comic"
        self.query_one("#comic-prompt", TextArea).focus()

    def action_show_video(self) -> None:
        self.query_one("#workspaces", TabbedContent).active = "video"
        self.query_one("#video-prompt", TextArea).focus()

    def action_cycle_language(self) -> None:
        index = LANGUAGES.index(self.translator.language)
        language = LANGUAGES[(index + 1) % len(LANGUAGES)]
        self.query_one("#lang-select", Select).value = language

    def action_cycle_renderer(self) -> None:
        index = RENDERERS.index(self.renderer_mode)
        renderer = RENDERERS[(index + 1) % len(RENDERERS)]
        self.query_one("#renderer-select", Select).value = renderer

    def action_preview_terminal(self) -> None:
        workspace = self._active_workspace()
        if workspace is not None:
            self.preview_in_terminal(workspace)

    def preview_in_terminal(self, workspace: WorkspaceBase) -> None:
        path = workspace.current_image()
        if not path or not os.path.isfile(path):
            self.notify(self._("preview.no_image"), severity="warning")
            return
        renderer = self.renderer_mode
        if renderer not in ("auto", "ansi", "caca") and not protocol_available(renderer):
            self.notify(self._("msg.not_available",
                               name=self._("renderer.%s" % renderer)),
                        severity="warning")
            renderer = "ansi"
        try:
            with self.suspend():
                output = render_image(path, 80, 40, renderer)
                if isinstance(output, bytes):
                    sys.stdout.buffer.write(output)
                    sys.stdout.buffer.write(b"\n")
                    sys.stdout.buffer.flush()
                else:
                    print(output)
                try:
                    input(self._("preview.press_enter"))
                except EOFError:
                    pass
        except Exception as exc:
            self.notify("Preview failed: %s" % exc, severity="error")

    def on_generate_requested(self, event: GenerateRequested) -> None:
        if self._generation_running:
            self.notify(self._("msg.running_one"), severity="warning")
            return
        workspace = event.workspace
        params = workspace.get_params()
        errors = validate_params(params)
        if errors:
            key, detail = errors[0]
            message = self._("validation.%s" % key, value=detail)
            workspace.set_status_text(message, "error")
            workspace.append_log(message)
            self.notify(message, severity="error")
            return

        try:
            workspace.prepare_generation(params)
        except Exception as exc:
            message = "Preparation failed: %s" % exc
            workspace.set_status_text(message, "error")
            workspace.append_log(message)
            self.notify(message, severity="error")
            return

        cmd = build_command(params)
        self._generation_running = True
        self._generation_workspace = workspace
        self._cancel_requested = False
        for item in self._workspaces():
            item.set_running(True)
        workspace.set_status_key("status.running")
        workspace.append_log(self._("msg.command", command=format_command(cmd)))
        self.run_generation(workspace, params, cmd)

    @work(thread=True, exclusive=True, group="generation")
    def run_generation(self, workspace: WorkspaceBase,
                       params, cmd: List[str]) -> None:
        code = -1
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                cwd=str(app_dir()),
            )
            self.current_process = process
            if process.stdout is not None:
                try:
                    for line in process.stdout:
                        self.call_from_thread(workspace.handle_output_line, line.rstrip())
                        if self._cancel_requested:
                            process.terminate()
                            break
                finally:
                    process.stdout.close()
            code = process.wait()
        except Exception as exc:
            self.call_from_thread(workspace.append_log, "ERROR: %s" % exc)
        finally:
            self.current_process = None
        self.call_from_thread(self._generation_finished, workspace, params, code)

    def _generation_finished(self, workspace: WorkspaceBase,
                             params, code: int) -> None:
        self._generation_running = False
        self._generation_workspace = None
        for item in self._workspaces():
            item.set_running(False)
        if self._cancel_requested:
            workspace.set_status_key("status.cancelled", "warning")
            workspace.append_log(self._("msg.cancelled"))
            self._cancel_requested = False
            return
        result_path = workspace.finalize_result(params) if code == 0 else None
        if code == 0 and result_path:
            workspace.set_status_key("status.done", "success", path=result_path)
            workspace.append_log(self._("msg.saved", path=result_path))
            self.notify(self._("msg.saved", path=result_path), severity="information")
        else:
            workspace.set_status_key("status.error", "error", code=code)
            workspace.append_log(self._("msg.exit_code", code=code))
            if code == 0:
                workspace.append_log(self._("msg.no_output"))
            self.notify(self._("status.error", code=code), severity="error")

    def cancel_generation(self) -> None:
        if not self._generation_running:
            return
        self._cancel_requested = True
        workspace = self._generation_workspace or self._active_workspace()
        if workspace is not None:
            workspace.set_status_key("status.cancelling", "warning")
        process = self.current_process
        if process is not None:
            try:
                process.terminate()
            except Exception:
                pass

    def on_unmount(self) -> None:
        process = self.current_process
        if process is not None:
            try:
                process.terminate()
            except Exception:
                pass


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Textual TUI for local_graphics_ai (CS/EN/PL)."
    )
    parser.add_argument("--lang", choices=LANGUAGES, default="cs",
                        help="UI language (default: cs)")
    parser.add_argument("--renderer", choices=RENDERERS, default="auto",
                        help="Terminal image renderer (default: auto)")
    parser.add_argument("--output-dir", default=None,
                        help="Directory for generated images (default: ./outputs)")
    parser.add_argument("--list-renderers", action="store_true",
                        help="Show terminal image support and exit")
    parser.add_argument("--version", action="store_true", help="Show version and exit")
    args = parser.parse_args(argv)

    if args.version:
        from tui_core import VERSION

        print(VERSION)
        return 0
    if args.list_renderers:
        print(renderer_summary())
        print("detected protocol: %s" % detect_terminal_protocol())
        print("caca tool: %s" % (caca_tool() or "built-in ASCII fallback"))
        for name in RENDERERS:
            print("  %-6s %s" % (name, "yes" if protocol_available(name) else "no"))
        return 0

    app = LocalGraphicsApp(lang=args.lang, renderer=args.renderer,
                           output_dir=args.output_dir)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
