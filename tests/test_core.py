import ast
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from i18n import LANGUAGES, TRANSLATIONS, Translator, translation_keys
from term_image import (
    detect_terminal_protocol,
    render_ansi_blocks,
    render_caca_ansi,
    render_rich_image,
)
from tui_core import (
    DEFAULT_MODEL,
    STYLES,
    GenerationParams,
    build_command,
    format_command,
    model_choices,
    parse_size,
    parse_steps,
    parse_strength,
    preset_model,
    validate_params,
)


ROOT = Path(__file__).resolve().parent.parent


def make_params(**overrides):
    data = dict(
        mode="generate",
        prompt="a red cube",
        negative="blurry",
        preset="fast",
        size="512x512",
        model=DEFAULT_MODEL,
        steps="25",
        output="/tmp/out.png",
    )
    data.update(overrides)
    return GenerationParams(**data)


class CoreTests(unittest.TestCase):
    def test_presets_match_generate_py(self):
        tree = ast.parse((ROOT / "generate.py").read_text(encoding="utf-8"))
        styles = None
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "STYLES":
                        styles = ast.literal_eval(node.value)
        self.assertIsNotNone(styles)
        self.assertEqual(styles, STYLES)

    def test_parse_size(self):
        self.assertEqual(parse_size("512"), (512, 512))
        self.assertEqual(parse_size("768x512"), (768, 512))
        for value in ("", "abc", "10x20", "513x512"):
            with self.assertRaises(ValueError):
                parse_size(value)

    def test_parse_steps_and_strength(self):
        self.assertEqual(parse_steps("25"), 25)
        self.assertEqual(parse_strength("0.7"), 0.7)
        with self.assertRaises(ValueError):
            parse_steps("0")
        with self.assertRaises(ValueError):
            parse_strength("1.5")

    def test_build_command_preset(self):
        params = make_params()
        cmd = build_command(params, python="/py", generate_py="/g.py")
        self.assertIn("--style", cmd)
        self.assertIn("fast", cmd)
        self.assertNotIn("--model", cmd)
        self.assertIn("--neg", cmd)
        self.assertEqual(cmd[0], "/py")
        self.assertEqual(cmd[1], "/g.py")

    def test_build_command_custom_model(self):
        params = make_params(preset="custom", model="my/model")
        cmd = build_command(params, python="/py", generate_py="/g.py")
        self.assertIn("--model", cmd)
        self.assertIn("my/model", cmd)
        self.assertNotIn("--style", cmd)

    def test_build_command_img2img(self):
        params = make_params(
            mode="img2img",
            preset="fantasy",
            init_image="/tmp/in.png",
            strength="0.55",
        )
        cmd = build_command(params, python="/py", generate_py="/g.py")
        self.assertIn("--init-image", cmd)
        self.assertIn("/tmp/in.png", cmd)
        self.assertIn("--strength", cmd)
        self.assertIn("0.55", cmd)
        self.assertIn("--style", cmd)

    def test_build_command_frozen_binary(self):
        params = make_params()
        with patch("tui_core.is_compiled", return_value=True), \
             patch("tui_core.app_dir", return_value=Path("/opt/release")):
            cmd = build_command(params)
        self.assertEqual(cmd[0], "/opt/release/generate")
        self.assertNotIn("generate.py", cmd)
        self.assertIn("--style", cmd)

    def test_validation(self):
        self.assertEqual(validate_params(make_params()), [])
        codes = [code for code, _ in validate_params(make_params(prompt="  "))]
        self.assertIn("prompt_required", codes)
        codes = [code for code, _ in validate_params(make_params(steps="0"))]
        self.assertIn("steps_invalid", codes)
        codes = [code for code, _ in validate_params(
            make_params(mode="img2img", init_image="/does/not/exist.png")
        )]
        self.assertIn("init_missing", codes)
        with tempfile.NamedTemporaryFile(suffix=".png") as handle:
            codes = [code for code, _ in validate_params(
                make_params(mode="img2img", init_image=handle.name,
                            steps="1", strength="0.5")
            )]
            self.assertIn("steps_strength_invalid", codes)

    def test_format_command_quotes(self):
        text = format_command(["/py", "a b", "--neg", "x'y"])
        self.assertIn("'a b'", text)
        self.assertIn("x", text)

    def test_preset_model(self):
        self.assertEqual(preset_model("fast"), "segmind/tiny-sd")
        self.assertEqual(preset_model("custom"), "")

    def test_model_choices(self):
        self.assertIn(DEFAULT_MODEL, model_choices())

    def test_i18n_complete(self):
        keys = translation_keys()
        for lang in LANGUAGES:
            missing = keys - set(TRANSLATIONS[lang])
            self.assertFalse(missing, "%s missing keys: %s" % (lang, sorted(missing)))
        for lang in LANGUAGES:
            translator = Translator(lang)
            self.assertTrue(translator.t("button.generate"))
            self.assertIn("x", translator.t("status.done", path="x"))

    def test_terminal_renderers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "test.png")
            from PIL import Image

            Image.new("RGB", (16, 16), (200, 20, 80)).save(path)
            rich = render_rich_image(path, 8, 4)
            self.assertEqual(len(rich.plain.splitlines()), 4)
            ansi = render_ansi_blocks(path, 8, 4)
            self.assertIn("\x1b[38;2;", ansi)
            caca = render_caca_ansi(path, 8, 4)
            self.assertTrue(caca)
            self.assertIn(detect_terminal_protocol(), ("ansi", "kitty", "iterm", "sixel"))


if __name__ == "__main__":
    unittest.main()
