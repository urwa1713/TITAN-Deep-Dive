"""Automated tests verifying full-window background coverage and proportional scaling."""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

import settings
from main import TitanGame


class TestScreenSizing(unittest.TestCase):
    """Ensure every screen fills the full display without black vertical side bars."""

    def test_all_screens_fill_full_window_and_map_mouse_accurately(self) -> None:
        game = TitanGame(start_maximized=False)
        try:
            for size in ((1200, 800), (1600, 900), (1920, 1080)):
                with self.subTest(window_size=size):
                    game.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
                    game.screen_manager.on_resize(*size)
                    w, h = size
                    for name, kwargs in (
                        ("menu", {}),
                        ("level_select", {}),
                        ("how_to_play", {}),
                        ("architect_mode", {}),
                        ("gameplay", {"level_id": 1, "level_name": "SHALLOW DESCENT"}),
                        (
                            "result",
                            {
                                "success": True,
                                "level_id": 1,
                                "level_name": "SHALLOW DESCENT",
                                "duration_seconds": 30.0,
                                "research_data": (3, 3),
                                "researchers_rescued": (2, 2),
                                "hull": 95.0,
                                "oxygen": 85.0,
                                "battery": 88.0,
                            },
                        ),
                    ):
                        game.screen_manager.set_screen(name, **kwargs)
                        game.screen_manager.update(0.016)
                        game.draw()

                        left_samples = {
                            game.screen.get_at((2, y))[:3] for y in range(20, h - 20, 60)
                        }
                        right_samples = {
                            game.screen.get_at((w - 3, y))[:3]
                            for y in range(20, h - 20, 60)
                        }
                        self.assertGreaterEqual(len(left_samples), 3)
                        self.assertGreaterEqual(len(right_samples), 3)

            # Verify mouse mapping at 1600x900 for left-aligned menu & centered screens
            game.screen = pygame.display.set_mode((1600, 900), pygame.RESIZABLE)
            game.screen_manager.set_screen("menu")
            menu = game.screen_manager.current_screen
            scale, ox, oy, _, _ = game.display_manager.get_virtual_transform(
                (1600, 900), horizontal_align=menu.ui_horizontal_align
            )
            self.assertEqual(ox, 0)
            bx, by = menu.buttons[0].rect.center
            ev_m = pygame.event.Event(
                pygame.MOUSEMOTION,
                pos=(int(ox + bx * scale), int(oy + by * scale)),
                rel=(0, 0),
                buttons=(0, 0, 0),
            )
            self.assertTrue(
                menu.buttons[0].rect.collidepoint(
                    game._translate_event_for_screen(ev_m).pos
                )
            )

            game.screen_manager.set_screen("level_select")
            ls = game.screen_manager.current_screen
            scale, ox, oy, _, _ = game.display_manager.get_virtual_transform(
                (1600, 900), horizontal_align=ls.ui_horizontal_align
            )
            self.assertGreater(ox, 0)
            cx, cy = ls.cards[1].rect.center
            ev_c = pygame.event.Event(
                pygame.MOUSEMOTION,
                pos=(int(ox + cx * scale), int(oy + cy * scale)),
                rel=(0, 0),
                buttons=(0, 0, 0),
            )
            self.assertTrue(
                ls.cards[1].rect.collidepoint(
                    game._translate_event_for_screen(ev_c).pos
                )
            )
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
