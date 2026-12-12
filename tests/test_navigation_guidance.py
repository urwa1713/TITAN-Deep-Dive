"""Automated tests for route-aware objective guidance in GameplayAdapter."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.map import CELL_DATA, CELL_ROCK, CELL_WATER
from screens.integrations import GameplayAdapter


class TestNavigationGuidance(unittest.TestCase):
    """Tests navigable Dijkstra/BFS routing, target selection, and unreachable handling."""

    def test_guidance_considers_closer_discovered_researcher_over_distant_data(self) -> None:
        adapter = GameplayAdapter(1)
        # Level 1 start=(2,8), researcher (5,12) is closer than distant data (18,4)
        adapter.game_map.reveal_radius((5, 12), 1)
        adapter.game_map.reveal_radius((18, 4), 1)

        snap = adapter.get_snapshot()
        self.assertEqual(snap.next_objective_label, "STRANDED RESEARCHER")
        self.assertEqual(snap.next_objective_distance, 7)
        self.assertIn(snap.next_objective_direction, ("SOUTH", "EAST"))

    def test_guidance_follows_navigable_route_around_walls(self) -> None:
        adapter = GameplayAdapter(1)
        gm = adapter.game_map
        # Clear grid except a separating vertical barrier forcing detour around row 1
        for r in range(gm.rows):
            for c in range(gm.columns):
                gm.set_cell(c, r, CELL_WATER)
        for r in range(2, gm.rows):
            gm.set_cell(4, r, CELL_ROCK)

        adapter.player.reset((2, 6))
        gm.data_positions = [(6, 6)]
        gm.set_cell(6, 6, CELL_DATA)
        gm.reveal_radius((6, 6), 1)

        snap = adapter.get_snapshot()
        self.assertEqual(snap.next_objective_label, "RESEARCH DATA")
        # Must head NORTH around row-1 gap, NOT "EAST" into the rock wall!
        self.assertEqual(snap.next_objective_direction, "NORTH")
        self.assertEqual(snap.next_objective_distance, 14)

    def test_unreachable_objective_reports_no_route_without_crashing(self) -> None:
        adapter = GameplayAdapter(1)
        gm = adapter.game_map
        for r in range(gm.rows):
            gm.set_cell(4, r, CELL_ROCK)

        adapter.game_map.reveal_radius((7, 2), 2)
        snap = adapter.get_snapshot()
        self.assertEqual(snap.next_objective_label, "RESEARCH DATA")
        self.assertEqual(snap.next_objective_direction, "NO ROUTE")
        self.assertIsNone(snap.next_objective_distance)


if __name__ == "__main__":
    unittest.main()
