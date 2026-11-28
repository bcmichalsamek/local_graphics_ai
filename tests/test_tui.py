import os
import sys
import tempfile
import unittest

from tui import LocalGraphicsApp
from tui_core import GenerationParams, build_command


class TuiTests(unittest.IsolatedAsyncioTestCase):
    async def test_mount_and_workspaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = LocalGraphicsApp(lang="cs", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                self.assertEqual(app.query_one("#workspaces").active, "gen")
                self.assertEqual(len(list(app.query("GeneratorWorkspace"))), 2)
                self.assertEqual(app.query_one("#gen-preset").value, "fast")
                self.assertEqual(app.query_one("#gen-model").value, "segmind/tiny-sd")
                self.assertEqual(app.query_one("#gen-size").value, "512x512")

                await pilot.press("ctrl+2")
                await pilot.pause()
                self.assertEqual(app.query_one("#workspaces").active, "img2img")
                self.assertIsNotNone(app.query_one("#img2img-init"))
                self.assertIsNotNone(app.query_one("#img2img-strength"))

                await pilot.press("ctrl+1")
                await pilot.pause()
                self.assertEqual(app.query_one("#workspaces").active, "gen")

    async def test_language_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = LocalGraphicsApp(lang="cs", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                self.assertEqual(app.translator.language, "cs")
                self.assertEqual(app.query_one("#gen-generate").label, "Generovat")
                await pilot.press("ctrl+l")
                await pilot.pause()
                self.assertEqual(app.translator.language, "en")
                self.assertEqual(app.query_one("#gen-generate").label, "Generate")
                self.assertEqual(
                    app.query_one("#workspaces").get_tab("gen").label,
                    "Simple image generator",
                )
                await pilot.press("ctrl+l")
                await pilot.pause()
                self.assertEqual(app.translator.language, "pl")
                self.assertEqual(app.query_one("#gen-generate").label, "Generuj")

    async def test_preset_and_custom_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                app.query_one("#gen-preset").value = "anime"
                await pilot.pause()
                self.assertEqual(app.query_one("#gen-model").value,
                                 "nitrosocke/mo-di-diffusion")
                app.query_one("#gen-model").value = "my/custom-model"
                await pilot.pause()
                self.assertEqual(app.query_one("#gen-preset").value, "custom")

                app.query_one("#gen-preset").value = "big"
                await pilot.pause()
                self.assertEqual(app.query_one("#gen-size").value, "1024x1024")

    async def test_get_params_and_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                app.query_one("#gen-prompt").text = "a red cube"
                app.query_one("#gen-negative").text = "blurry"
                app.query_one("#gen-steps").value = "3"
                workspace = app.workspace("gen")
                params = workspace.get_params()
                self.assertEqual(params.prompt, "a red cube")
                self.assertEqual(params.negative, "blurry")
                self.assertEqual(params.mode, "generate")
                self.assertTrue(params.output.startswith(tmp))
                cmd = build_command(params)
                self.assertIn("a red cube", cmd)
                self.assertIn("--style", cmd)

    async def test_preview_widget(self):
        with tempfile.TemporaryDirectory() as tmp:
            from PIL import Image

            image_path = os.path.join(tmp, "preview.png")
            Image.new("RGB", (32, 32), (30, 120, 220)).save(image_path)
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                preview = app.query_one("#gen-preview")
                preview.set_image(image_path)
                text = preview.render()
                self.assertGreater(len(text.plain), 0)
                preview.renderer = "caca"
                text = preview.render()
                self.assertGreater(len(text.plain), 0)

    async def test_cancel_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            slow = os.path.join(tmp, "slow_generate.py")
            with open(slow, "w", encoding="utf-8") as handle:
                handle.write("import time\nprint('start')\ntime.sleep(5)\n")
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                workspace = app.workspace("gen")
                params = GenerationParams(
                    mode="generate", prompt="mock", negative="", preset="fast",
                    size="64x64", model="m", steps="1",
                    output=os.path.join(tmp, "never.png"),
                )
                app._generation_running = True
                app._generation_workspace = workspace
                for item in app._workspaces():
                    item.set_running(True)
                workspace.set_status_key("status.running")
                app.run_generation(workspace, params, [sys.executable, slow])
                await pilot.pause(0.3)
                self.assertTrue(app._generation_running)
                await pilot.press("ctrl+2")
                await pilot.pause()
                app.query_one("#img2img-cancel").press()
                for _ in range(100):
                    await pilot.pause(0.1)
                    if not app._generation_running:
                        break
                self.assertFalse(app._generation_running)
                self.assertEqual(workspace._status_key, "status.cancelled")

    async def test_generation_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "fake_generate.py")
            with open(fake, "w", encoding="utf-8") as handle:
                handle.write(
                    "import sys\n"
                    "from PIL import Image\n"
                    "out = sys.argv[sys.argv.index('--output') + 1]\n"
                    "Image.new('RGB', (32, 32), (120, 40, 90)).save(out)\n"
                    "print('fake done')\n"
                )
            out = os.path.join(tmp, "generated.png")
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                workspace = app.workspace("gen")
                params = GenerationParams(
                    mode="generate", prompt="mock", negative="", preset="fast",
                    size="64x64", model="segmind/tiny-sd", steps="1", output=out,
                )
                app._generation_running = True
                workspace.set_running(True)
                workspace.set_status_key("status.running")
                app.run_generation(
                    workspace, params, [sys.executable, fake, "mock", "--output", out]
                )
                for _ in range(100):
                    await pilot.pause(0.05)
                    if not app._generation_running:
                        break
                self.assertFalse(app._generation_running)
                self.assertTrue(os.path.isfile(out))
                self.assertEqual(workspace.current_image(), out)
                self.assertEqual(workspace._status_key, "status.done")


if __name__ == "__main__":
    unittest.main()
