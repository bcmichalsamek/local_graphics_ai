import json
import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from comic_core import (
    PAGE_HEIGHT,
    PAGE_WIDTH,
    compose_comic_page,
    layout_rects,
    plan_comic,
    resolve_layout,
)
from tui import LocalGraphicsApp
from tui_core import (
    VIDEO_DEFAULT_FRAMES,
    VIDEO_GENTLE_MORPH,
    ComicParams,
    VideoParams,
    build_command,
    prepare_comic_generation,
    validate_params,
)


class VideoCoreTests(unittest.TestCase):
    def test_video_command_gentle_defaults(self):
        params = VideoParams(
            prompt="a paper boat",
            output="/tmp/boat.mp4",
            seed="42",
        )
        self.assertEqual(validate_params(params), [])
        cmd = build_command(params, python="/py", generate_py="/g.py")
        self.assertEqual(cmd[:2], ["/py", "/g.py"])
        self.assertIn("--frames", cmd)
        self.assertEqual(cmd[cmd.index("--frames") + 1], VIDEO_DEFAULT_FRAMES)
        self.assertIn("--anim", cmd)
        self.assertEqual(cmd[cmd.index("--anim") + 1], "frames")
        self.assertIn("--morph", cmd)
        self.assertEqual(cmd[cmd.index("--morph") + 1], VIDEO_GENTLE_MORPH)
        self.assertIn("--seed", cmd)
        self.assertEqual(cmd[cmd.index("--seed") + 1], "42")
        self.assertTrue(params.output.endswith(".mp4"))

    def test_video_smooth_ignores_morph_and_rejects_big_preset(self):
        params = VideoParams(
            prompt="dancing robot",
            output="/tmp/robot.mp4",
            motion="smooth",
            morph="should be ignored",
            preset="fast",
        )
        cmd = build_command(params, python="/py", generate_py="/g.py")
        self.assertEqual(cmd[cmd.index("--anim") + 1], "animdiff")
        self.assertNotIn("--morph", cmd)

        bad = VideoParams(
            prompt="dancing robot",
            output="/tmp/robot.mp4",
            motion="smooth",
            preset="big",
        )
        codes = [code for code, _ in validate_params(bad)]
        self.assertIn("animdiff_preset_invalid", codes)

    def test_video_validation(self):
        params = VideoParams(
            prompt="x",
            output="/tmp/x.mp4",
            frames="1",
            fps="0",
            seed="-2",
            motion="nope",
        )
        codes = [code for code, _ in validate_params(params)]
        for expected in ("frames_invalid", "fps_invalid", "seed_invalid", "motion_invalid"):
            self.assertIn(expected, codes)


class ComicCoreTests(unittest.TestCase):
    def test_plan_comic_storyboard_and_layout(self):
        manifest = plan_comic(
            "a small robot finds a star",
            panels="4",
            seed="123",
            captions='Once upon a time\nsay: Hello there!',
        )
        self.assertEqual(manifest["seed"], 123)
        self.assertEqual(manifest["layout"], "grid_2x2")
        self.assertEqual(len(manifest["panels"]), 4)
        self.assertIn("inciting incident", manifest["panels"][1]["prompt"])
        self.assertEqual(manifest["panels"][0]["caption_kind"], "caption")
        self.assertEqual(manifest["panels"][0]["caption"], "Once upon a time")
        self.assertEqual(manifest["panels"][1]["caption_kind"], "speech")
        self.assertEqual(manifest["panels"][1]["caption"], "Hello there!")

        rects = layout_rects("grid_2x2")
        self.assertEqual(len(rects), 4)
        for x0, y0, x1, y1 in rects:
            self.assertTrue(0 <= x0 < x1 <= PAGE_WIDTH)
            self.assertTrue(0 <= y0 < y1 <= PAGE_HEIGHT)

    def test_layout_validation(self):
        self.assertEqual(resolve_layout("auto", 3), "three_panel")
        with self.assertRaises(ValueError):
            resolve_layout("grid_2x2", 3)
        with self.assertRaises(ValueError):
            plan_comic("idea", panels="5")

    def test_prepare_and_compose_comic_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "comic"
            params = ComicParams(
                prompt="a small robot finds a star",
                preset="anime",
                panels="4",
                layout="auto",
                size="64x64",
                model="nitrosocke/mo-di-diffusion",
                steps="1",
                seed="77",
                captions="Caption one\nsay: Hello!",
                output=str(project),
            )
            self.assertEqual(validate_params(params), [])
            manifest = prepare_comic_generation(params)
            self.assertTrue((project / "comic.json").is_file())
            self.assertTrue((project / "job.json").is_file())
            job = json.loads((project / "job.json").read_text(encoding="utf-8"))
            self.assertEqual(len(job["prompts"]), 4)
            self.assertEqual(job["seed"], 77)

            for panel in manifest["panels"]:
                Image.new("RGB", (64, 64), (60, 120, 180)).save(
                    project / panel["file"]
                )
            page = compose_comic_page(manifest, project)
            self.assertTrue(page.is_file())
            with Image.open(page) as image:
                self.assertEqual(image.size, (PAGE_WIDTH, PAGE_HEIGHT))

            cmd = build_command(params, python="/py", generate_py="/g.py")
            self.assertIn("--panel-prompts", cmd)
            self.assertTrue(cmd[cmd.index("--output") + 1].endswith("page.png"))


class TuiFeatureTests(unittest.IsolatedAsyncioTestCase):
    async def test_four_tabs_and_shortcuts(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                tabs = app.query_one("#workspaces")
                self.assertEqual(tabs.get_tab("gen").label, "Image")
                self.assertEqual(tabs.get_tab("img2img").label, "Image→Image")
                self.assertEqual(tabs.get_tab("comic").label, "Comic")
                self.assertEqual(tabs.get_tab("video").label, "Video")
                self.assertIsNotNone(app.query_one("#comic-prompt"))
                self.assertIsNotNone(app.query_one("#video-prompt"))

                await pilot.press("ctrl+3")
                await pilot.pause()
                self.assertEqual(tabs.active, "comic")
                await pilot.press("ctrl+4")
                await pilot.pause()
                self.assertEqual(tabs.active, "video")
                self.assertEqual(app.query_one("#video-motion").value, "gentle")
                self.assertEqual(app.query_one("#video-length").value, "8")

    async def test_comic_workspace_params_and_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                await pilot.press("ctrl+3")
                await pilot.pause()
                app.query_one("#comic-prompt").text = "a robot finds a star"
                app.query_one("#comic-seed").value = "12"
                workspace = app.workspace("comic")
                params = workspace.get_params()
                self.assertEqual(validate_params(params), [])
                workspace.prepare_generation(params)
                project = Path(params.output)
                manifest = json.loads(
                    (project / "comic.json").read_text(encoding="utf-8")
                )
                for panel in manifest["panels"]:
                    Image.new("RGB", (64, 64), (10, 80, 140)).save(
                        project / panel["file"]
                    )
                result = workspace.finalize_result(params)
                self.assertIsNotNone(result)
                self.assertTrue(os.path.isfile(result))
                self.assertEqual(workspace.current_image(), result)

    async def test_video_workspace_params_and_frame_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = LocalGraphicsApp(lang="en", renderer="ansi", output_dir=tmp)
            async with app.run_test() as pilot:
                await pilot.pause()
                await pilot.press("ctrl+4")
                await pilot.pause()
                app.query_one("#video-prompt").text = "a paper boat"
                app.query_one("#video-seed").value = "7"
                workspace = app.workspace("video")
                params = workspace.get_params()
                self.assertEqual(validate_params(params), [])
                self.assertTrue(params.output.endswith(".mp4"))
                cmd = build_command(params)
                self.assertIn("--frames", cmd)
                self.assertIn("--morph", cmd)

                video_path = Path(params.output)
                frames_dir = video_path.with_suffix("")
                frames_dir.mkdir(parents=True, exist_ok=True)
                for index in range(3):
                    Image.new("RGB", (32, 32), (20 * index, 40, 80)).save(
                        frames_dir / ("frame_%04d.png" % index)
                    )
                video_path.write_bytes(b"fake mp4")
                result = workspace.finalize_result(params)
                self.assertEqual(result, str(video_path))
                preview = app.query_one("#video-preview")
                self.assertEqual(len(preview.frame_paths), 3)
                first = workspace.current_image()
                preview.advance_frame()
                self.assertNotEqual(workspace.current_image(), first)
                workspace.stop_preview_timer()


if __name__ == "__main__":
    unittest.main()
