"""Automated unit tests for MissionManager objective collection, rescue, and extraction."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.map import CELL_WATER
from game.map_generator import generate_level_map
from game.missions import MissionManager


class TestMissions(unittest.TestCase):
    """Verify objective requirements across levels and extraction unlock logic."""

    def test_expected_objective_counts_per_level(self) -> None:
        expected = {1: (3, 2), 2: (4, 3), 3: (5, 4)}
        for level_id, (req_data, req_res) in expected.items():
            with self.subTest(level_id=level_id):
                gm = generate_level_map(level_id)
                mm = MissionManager(gm)
                self.assertEqual(mm.required_data, req_data)
                self.assertEqual(mm.required_researchers, req_res)
                self.assertFalse(mm.can_extract())

    def test_data_collection_and_researcher_rescue_unlock_extraction(self) -> None:
        gm = generate_level_map(1)
        mm = MissionManager(gm)

        # Extraction must fail before objectives are complete
        self.assertFalse(mm.check_extraction(gm.extraction_pos))

        for coord in gm.data_positions:
            self.assertTrue(mm.interact_near(coord))
            self.assertEqual(gm.get_cell(*coord), CELL_WATER)
        self.assertFalse(mm.can_extract())

        for r_coord in gm.researcher_positions:
            # Adjacent neighbor interaction works
            adj = gm.get_neighbors(*r_coord)[0]
            self.assertTrue(mm.interact_near(adj))
            self.assertEqual(gm.get_cell(*r_coord), CELL_WATER)

        self.assertTrue(mm.can_extract())
        self.assertFalse(mm.check_extraction(gm.start_pos))
        self.assertTrue(mm.check_extraction(gm.extraction_pos))
        self.assertTrue(mm.extraction_reached)


if __name__ == "__main__":
    unittest.main()
