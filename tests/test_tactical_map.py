"""Automated tests for Tactical Map hazards, predator visibility, and legend layout."""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from screens.integrations import GameplayAdapter
from utils.world_renderer import WorldRenderer25D, is_predator_visible


class TestTacticalMap(unittest.TestCase):
    """Verify tactical map hazard rendering, strict predator visibility, and legend fit."""

    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.font.init()

    def _has_rgb_near(self, surf: pygame.Surface, target: tuple[int, int, int], tol: int = 18) -> bool:
        w, h = surf.get_size()
        tr, tg, tb = target
        for y in range(h):
            for x in range(w):
                r, g, b, a = surf.get_at((x, y))
                if a > 0 and abs(r - tr) <= tol and abs(g - tg) <= tol and abs(b - tb) <= tol:
                    return True
        return False

    def test_predator_visibility_matches_discovery_rules_and_tactical_map(self) -> None:
        adapter = GameplayAdapter(1)
        gm = adapter.game_map
        pred = adapter.predators[0]
        # Before revealing predator tile or moving within lose_interest_range
        adapter.player.reset((2, 14))
        self.assertFalse(is_predator_visible(pred, gm, adapter.player.position))

        surf = pygame.Surface((1200, 700), pygame.SRCALPHA)
        renderer = WorldRenderer25D(pygame.Rect(0, 0, 1200, 700))
        renderer._draw_tactical_map(surf, gm, adapter.get_snapshot(), expanded=True)
        # Predator coral-red marker should NOT appear before discovery
        self.assertIsNotNone(renderer._tactical_cache_surf)
        # Check grid area above legend doesn't contain predator marker pixel (255, 210, 200)
        grid_region = renderer._tactical_cache_surf.subsurface(
            pygame.Rect(0, 0, renderer._tactical_cache_surf.get_width(), renderer._tactical_cache_surf.get_height() - 36)
        )
        self.assertFalse(self._has_rgb_near(grid_region, (255, 210, 200), tol=8))

        # Reveal predator tile -> becomes visible in BOTH helper and tactical map!
        gm.reveal_radius(pred.position, 0)
        self.assertTrue(is_predator_visible(pred, gm, adapter.player.position))
        renderer._draw_tactical_map(surf, gm, adapter.get_snapshot(), expanded=True)
        grid_region = renderer._tactical_cache_surf.subsurface(
            pygame.Rect(0, 0, renderer._tactical_cache_surf.get_width(), renderer._tactical_cache_surf.get_height() - 36)
        )
        self.assertTrue(self._has_rgb_near(grid_region, (216, 108, 96), tol=12))

    def test_hazard_cells_render_distinctly_when_explored(self) -> None:
        adapter = GameplayAdapter(1)
        gm = adapter.game_map
        hazard = gm.hazard_positions[0]
        surf = pygame.Surface((1200, 700), pygame.SRCALPHA)
        renderer = WorldRenderer25D(pygame.Rect(0, 0, 1200, 700))

        # Hidden hazard must not leak
        renderer._draw_tactical_map(surf, gm, adapter.get_snapshot(), expanded=True)
        panel = renderer._tactical_cache_surf
        grid_h = panel.get_height() - 40
        self.assertFalse(
            self._has_rgb_near(panel.subsurface(pygame.Rect(0, 0, panel.get_width(), grid_h)), (255, 228, 175), tol=8)
        )

        # Revealed hazard shows distinct amber marker
        gm.reveal_radius(hazard, 0)
        renderer._draw_tactical_map(surf, gm, adapter.get_snapshot(), expanded=True)
        panel = renderer._tactical_cache_surf
        grid_h = panel.get_height() - 40
        self.assertTrue(
            self._has_rgb_near(panel.subsurface(pygame.Rect(0, 0, panel.get_width(), grid_h)), (228, 152, 68), tol=12)
        )

    def test_tactical_map_and_legend_fit_all_three_level_sizes(self) -> None:
        for level_id in (1, 2, 3):
            for expanded in (False, True):
                with self.subTest(level_id=level_id, expanded=expanded):
                    adapter = GameplayAdapter(level_id)
                    vp_w = 270 if not expanded else 1200
                    vp_h = 220 if not expanded else 680
                    surf = pygame.Surface((vp_w, vp_h), pygame.SRCALPHA)
                    renderer = WorldRenderer25D(pygame.Rect(0, 0, vp_w, vp_h))
                    renderer._draw_tactical_map(surf, adapter.game_map, adapter.get_snapshot(), expanded=expanded)
                    panel = renderer._tactical_cache_surf
                    self.assertIsNotNone(panel)
                    self.assertLessEqual(panel.get_width(), vp_w)
                    self.assertLessEqual(panel.get_height(), vp_h)


if __name__ == "__main__":
    unittest.main()
