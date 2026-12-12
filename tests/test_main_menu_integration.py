import os
import sys
import unittest

import pygame
from PIL import Image

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from screens.menu import MainMenuScreen


class TestMainMenuIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        pygame.init()
        pygame.display.set_mode((1200, 800))

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_exact_animated_gif_asset_loads_all_frames(self) -> None:
        gif_path = os.path.join(
            PROJECT_ROOT, "assets", "images", "main_menu_background.gif"
        )
        with Image.open(gif_path) as gif:
            self.assertEqual(gif.format, "GIF")
            self.assertEqual(gif.size, (1376, 768))
            self.assertEqual(gif.n_frames, 9)
            self.assertEqual(gif.info.get("loop"), 0)

        class FakeManager:
            def set_screen(self, *args, **kwargs):
                return None

            def request_quit(self):
                return None

        menu = MainMenuScreen(FakeManager())
        self.assertEqual(len(menu._bg_frames), 9)
        self.assertTrue(all(frame.get_size() == (1200, 800) for frame in menu._bg_frames))

    def test_gif_animation_advances_and_loops(self) -> None:
        class FakeManager:
            def set_screen(self, *args, **kwargs):
                return None

            def request_quit(self):
                return None

        menu = MainMenuScreen(FakeManager())
        start = menu._bg_frame_index
        menu.update(menu._bg_frame_durations[start] + 0.001)
        self.assertNotEqual(menu._bg_frame_index, start)

        loop_duration = sum(menu._bg_frame_durations)
        menu.update(loop_duration)
        self.assertGreaterEqual(menu._bg_frame_index, 0)
        self.assertLess(menu._bg_frame_index, len(menu._bg_frames))

    def test_all_four_menu_buttons_keep_their_callbacks(self) -> None:
        class FakeManager:
            def __init__(self):
                self.transition = None
                self.quit_requested = False

            def set_screen(self, name, **kwargs):
                self.transition = (name, kwargs)

            def request_quit(self):
                self.quit_requested = True

        manager = FakeManager()
        menu = MainMenuScreen(manager)
        labels = [button.label for button in menu.buttons]
        self.assertEqual(
            labels,
            ["NEW GAME", "ARCHITECT MODE", "HOW TO PLAY", "EXIT GAME"],
        )

        menu.buttons[0].trigger()
        self.assertEqual(manager.transition, ("level_select", {}))

        menu.buttons[1].trigger()
        self.assertEqual(manager.transition, ("architect_mode", {}))

        menu.buttons[2].trigger()
        self.assertEqual(manager.transition, ("how_to_play", {}))

        menu.buttons[3].trigger()
        self.assertTrue(manager.quit_requested)


if __name__ == "__main__":
    unittest.main()
