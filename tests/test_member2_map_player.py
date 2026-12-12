"""
Automated unit and integration tests for Team Member 2 modules in TITAN: Deep Dive.

Covers:
1. game/player.py (PlayerSubmarine)
2. algorithms/dfs.py (dfs + Architect Mode AlgorithmAdapter compatibility)
3. game/map.py (GameMap)
4. game/map_generator.py (generate_level_map)
"""

from collections import defaultdict
import os
import sys
import unittest
from unittest.mock import patch

import pygame

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from algorithms.bfs import bfs
from algorithms.dfs import dfs
from algorithms.dijkstra import dijkstra
from algorithms.astar import astar
from algorithms.flood_fill import flood_fill
import game.map_generator as map_generator
from game.map import (
    CELL_DATA,
    CELL_EXTRACTION,
    CELL_HAZARD,
    CELL_RESEARCHER,
    CELL_ROCK,
    CELL_START,
    CELL_WATER,
    VALID_CELL_TYPES,
    GameMap,
)
from game.map_generator import _LEVEL_01_LAYOUT, generate_level_map
from game.missions import MissionManager
from game.player import PlayerSubmarine
from game.predator import Predator
from game.resources import ResourceManager
from screens.integrations import AlgorithmAdapter, GameplayAdapter
from screens.level_select import LevelSelectionScreen
import settings


class TestPlayerSubmarine(unittest.TestCase):
    """Tests for four-directional movement, collision, hazards, and keys."""

    def setUp(self) -> None:
        self.game_map = GameMap(columns=6, rows=6)
        self.game_map.set_cell(0, 0, CELL_ROCK)
        self.game_map.set_cell(4, 2, CELL_ROCK)
        self.game_map.set_cell(2, 3, CELL_HAZARD)
        self.game_map.set_cell(3, 1, CELL_DATA)
        self.game_map.data_positions = [(3, 1)]
        self.resources = ResourceManager()
        self.missions = MissionManager(self.game_map)
        self.player = PlayerSubmarine((2, 2))

    def test_cardinal_movement_updates_position_facing_and_explored(self) -> None:
        steps = [
            ((1, 0), (3, 2)),
            ((-1, 0), (2, 2)),
            ((0, -1), (2, 1)),
            ((0, 1), (2, 2)),
        ]
        for (dx, dy), expected_pos in steps:
            moved = self.player.move(dx, dy, self.game_map, self.resources)
            self.assertTrue(moved)
            self.assertEqual(self.player.position, expected_pos)
            self.assertEqual(self.player.facing, (dx, dy))
            self.assertFalse(self.player.last_collision_blocked)
            self.assertTrue(self.game_map.is_explored(*expected_pos))

    def test_invalid_movement_inputs_are_rejected(self) -> None:
        initial_pos = self.player.position
        initial_facing = self.player.facing
        invalid_deltas = [
            (0, 0),
            (1, 1),
            (-1, 1),
            (1, -1),
            (-1, -1),
            (2, 0),
            (0, -2),
            (True, 0),
            (0, False),
            (True, False),
            (1.0, 0),
            (0, 1.0),
            (None, 1),
            ("1", 0),
        ]
        for dx, dy in invalid_deltas:
            with self.subTest(dx=dx, dy=dy):
                self.assertFalse(self.player.move(dx, dy, self.game_map, self.resources))
                self.assertEqual(self.player.position, initial_pos)
                self.assertEqual(self.player.facing, initial_facing)

    def test_rock_and_boundary_collisions_block_movement(self) -> None:
        self.player.reset((3, 2))
        self.assertFalse(self.player.move(1, 0, self.game_map, self.resources))
        self.assertEqual(self.player.position, (3, 2))
        self.assertEqual(self.player.facing, (1, 0))
        self.assertTrue(self.player.last_collision_blocked)

        self.player.reset((0, 1))
        self.assertFalse(self.player.move(-1, 0, self.game_map, self.resources))
        self.assertEqual(self.player.position, (0, 1))
        self.assertTrue(self.player.last_collision_blocked)

        self.player.reset((5, 5))
        self.assertFalse(self.player.move(1, 0, self.game_map, self.resources))
        self.assertFalse(self.player.move(0, 1, self.game_map, self.resources))
        self.assertEqual(self.player.position, (5, 5))
        self.assertTrue(self.player.last_collision_blocked)

    def test_hazard_damage_and_cooldown_behavior(self) -> None:
        initial_hull = self.resources.hull
        self.assertTrue(self.player.move(0, 1, self.game_map, self.resources))
        self.assertEqual(self.player.position, (2, 3))
        self.assertEqual(
            self.resources.hull, initial_hull - ResourceManager.HAZARD_DAMAGE
        )

        # Within 1.1s cooldown: standing on hazard must not deal extra damage
        self.player.update(0.5, self.game_map, self.resources)
        self.assertEqual(
            self.resources.hull, initial_hull - ResourceManager.HAZARD_DAMAGE
        )

        # Past remaining 0.6s cooldown: second tick applies
        self.player.update(0.65, self.game_map, self.resources)
        self.assertEqual(
            self.resources.hull, initial_hull - (2.0 * ResourceManager.HAZARD_DAMAGE)
        )

        self.player.reset((2, 2))
        self.assertEqual(self.player.position, (2, 2))
        self.assertEqual(self.player.facing, (1, 0))
        self.assertFalse(self.player.last_collision_blocked)

    def test_keydown_and_held_key_update_handling(self) -> None:
        self.player.reset((3, 2))
        self.assertEqual(
            self.player.handle_keydown(
                pygame.K_RIGHT, self.game_map, self.resources, self.missions
            ),
            "blocked",
        )
        self.assertEqual(self.player.position, (3, 2))

        self.assertEqual(
            self.player.handle_keydown(
                pygame.K_w, self.game_map, self.resources, self.missions
            ),
            "moved",
        )
        self.assertEqual(self.player.position, (3, 1))

        self.assertEqual(
            self.player.handle_keydown(
                pygame.K_e, self.game_map, self.resources, self.missions
            ),
            "interacted",
        )
        self.assertEqual(len(self.missions.collected_data), 1)
        self.assertIsNone(
            self.player.handle_keydown(
                pygame.K_q, self.game_map, self.resources, self.missions
            )
        )

        # Held-key update respects STEP_REPEAT_INTERVAL (0.15s) and lerps visual pos
        self.player.reset((2, 2))
        held = defaultdict(bool)
        held[pygame.K_a] = True
        self.player.update(0.05, self.game_map, self.resources, pressed_keys=held)
        self.assertEqual(self.player.position, (1, 2))
        self.assertLess(self.player.visual_col, 2.0)
        self.assertGreater(self.player.visual_col, 1.0)

        # Held within cooldown should not step again immediately
        self.player.update(0.05, self.game_map, self.resources, pressed_keys=held)
        self.assertEqual(self.player.position, (1, 2))

        # Held after cooldown expires steps once more
        self.player.update(0.11, self.game_map, self.resources, pressed_keys=held)
        self.assertEqual(self.player.position, (0, 2))


class TestDFS(unittest.TestCase):
    """Tests for iterative DFS traversal, backtracking, edge cases, and Architect Mode."""

    def test_successful_pathfinding(self) -> None:
        grid = [
            [0, 1, 0, 0],
            [0, 1, 0, 1],
            [0, 0, 0, 0],
        ]
        result = dfs(grid, (0, 0), (3, 2))
        self.assertTrue(result["found"])
        path = result["path"]
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (3, 2))
        self.assertEqual(result["path_length"], len(path))
        self.assertEqual(result["cost"], float(len(path) - 1))
        for a, b in zip(path, path[1:]):
            self.assertEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 1)
        for col, row in path:
            self.assertEqual(grid[row][col], 0)

    def test_dead_end_chronological_backtracking_and_unique_visited(self) -> None:
        # Up from (0, 2) enters dead end (0,1)->(0,0)->(1,0), then backtracks to (0,2)
        grid = [
            [0, 0, 1],
            [0, 1, 0],
            [0, 0, 0],
        ]
        result = dfs(grid, (0, 2), (2, 1))
        self.assertTrue(result["found"])
        self.assertEqual(
            result["visited"],
            [(0, 2), (0, 1), (0, 0), (1, 0), (1, 2), (2, 2), (2, 1)],
        )
        self.assertEqual(
            result["steps"],
            [
                (0, 2),
                (0, 1),
                (0, 0),
                (1, 0),
                (0, 0),
                (0, 1),
                (0, 2),
                (1, 2),
                (2, 2),
                (2, 1),
            ],
        )
        self.assertEqual(result["nodes_explored"], len(result["visited"]))
        self.assertEqual(len(set(result["visited"])), result["nodes_explored"])
        self.assertGreater(len(result["steps"]), result["nodes_explored"])
        for a, b in zip(result["steps"], result["steps"][1:]):
            self.assertEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 1)
        self.assertEqual(result["path"], [(0, 2), (1, 2), (2, 2), (2, 1)])

    def test_unique_visited_and_no_parent_overwrite_on_cycles(self) -> None:
        grid = [
            [0, 0, 0],
            [0, 0, 0],
            [0, 0, 0],
        ]
        result = dfs(grid, (1, 1), (2, 1))
        self.assertTrue(result["found"])
        self.assertEqual(len(result["visited"]), len(set(result["visited"])))
        self.assertEqual(result["nodes_explored"], len(result["visited"]))
        # Up=(1,0) -> Right=(2,0) -> Down=(2,1) must be preserved, not overwritten
        self.assertEqual(result["path"], [(1, 1), (1, 0), (2, 0), (2, 1)])

    def test_unreachable_goal_and_invalid_endpoints(self) -> None:
        grid = [
            [0, 1, 0],
            [0, 1, 0],
            [0, 1, 0],
        ]
        result = dfs(grid, (0, 0), (2, 2))
        self.assertFalse(result["found"])
        self.assertEqual(result["path"], [])
        self.assertEqual(result["path_length"], 0)
        self.assertIsNone(result["cost"])
        self.assertEqual(result["visited"], [(0, 0), (0, 1), (0, 2)])
        self.assertEqual(result["nodes_explored"], 3)
        self.assertEqual(result["steps"], [(0, 0), (0, 1), (0, 2), (0, 1), (0, 0)])

        blocked_start = dfs(grid, (1, 0), (2, 2))
        self.assertFalse(blocked_start["found"])
        self.assertEqual(blocked_start["nodes_explored"], 0)
        self.assertEqual(blocked_start["steps"], [])

        oob_goal = dfs(grid, (0, 0), (5, 5))
        self.assertFalse(oob_goal["found"])
        self.assertEqual(oob_goal["nodes_explored"], 0)

    def test_start_equals_goal(self) -> None:
        grid = [[0, 0], [0, 0]]
        result = dfs(grid, (1, 1), (1, 1))
        self.assertTrue(result["found"])
        self.assertEqual(result["path"], [(1, 1)])
        self.assertEqual(result["visited"], [(1, 1)])
        self.assertEqual(result["steps"], [(1, 1)])
        self.assertEqual(result["nodes_explored"], 1)
        self.assertEqual(result["path_length"], 1)
        self.assertEqual(result["cost"], 0.0)

    def test_empty_and_ragged_grids(self) -> None:
        for empty_grid in ([], [[]]):
            res = dfs(empty_grid, (0, 0), (0, 0))
            self.assertFalse(res["found"])
            self.assertEqual(res["nodes_explored"], 0)
            self.assertEqual(res["steps"], [])

        self.assertFalse(dfs([[0], []], (0, 0), (0, 1))["found"])

        ragged = [
            [0, 0],
            [0],
            [0, 0, 0],
        ]
        res_ragged = dfs(ragged, (0, 0), (2, 2))
        self.assertTrue(res_ragged["found"])
        self.assertEqual(
            res_ragged["path"], [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]
        )
        self.assertFalse(dfs(ragged, (1, 1), (0, 0))["found"])

    def test_architect_mode_return_contract_and_adapter_compatibility(self) -> None:
        expected_keys = {
            "found",
            "path",
            "visited",
            "steps",
            "nodes_explored",
            "path_length",
            "cost",
            "execution_ms",
        }
        arch_grid = [[0 for _ in range(15)] for _ in range(11)]
        obstacles = {
            (4, 2), (4, 3), (4, 4), (4, 5), (4, 6), (4, 7),
            (7, 4), (7, 5), (7, 6), (7, 7), (7, 8), (7, 9),
            (10, 1), (10, 2), (10, 3), (10, 4), (10, 5), (10, 6),
        }
        hazards = {(6, 2), (6, 3), (8, 2), (9, 8)}
        for col, row in obstacles:
            arch_grid[row][col] = 1
        for col, row in hazards:
            arch_grid[row][col] = 2

        raw = dfs(arch_grid, (1, 5), (13, 5))
        self.assertEqual(set(raw.keys()), expected_keys)
        self.assertTrue(raw["found"])

        adapter = AlgorithmAdapter()
        dfs_desc = next(alg for alg in adapter.algorithms if alg.key == "dfs")
        self.assertTrue(dfs_desc.available)
        run_res = adapter.run_algorithm(dfs_desc, arch_grid, (1, 5), (13, 5))
        self.assertTrue(run_res.available)
        self.assertTrue(run_res.found)
        self.assertEqual(run_res.nodes_explored, 35)
        self.assertEqual(run_res.path_length, 35)
        self.assertEqual(run_res.path_cost, 34.0)
        self.assertEqual(len(run_res.visited), 35)
        self.assertEqual(len(run_res.steps), 35)


class TestIndependentAlgorithmCorrectness(unittest.TestCase):
    """Independent expected-result checks for all search modules."""

    def test_bfs_finds_shortest_unweighted_path_and_rejects_unreachable_goal(self) -> None:
        grid = [
            [0, 0, 0],
            [0, 0, 0],
            [0, 0, 0],
        ]
        result = bfs(grid, (0, 0), (2, 2))
        self.assertTrue(result["found"])
        self.assertEqual(result["path_length"], 5)
        self.assertEqual(result["cost"], 4.0)
        self.assertEqual(result["path"][0], (0, 0))
        self.assertEqual(result["path"][-1], (2, 2))

        blocked_goal = bfs([[0, 1]], (0, 0), (1, 0))
        self.assertFalse(blocked_goal["found"])

    def test_dijkstra_and_astar_use_hazard_weight_and_find_four_step_route(self) -> None:
        grid = [
            [0, 2, 0],
            [0, 0, 0],
        ]
        dijkstra_result = dijkstra(grid, (0, 0), (2, 0))
        astar_result = astar(grid, (0, 0), (2, 0))

        self.assertTrue(dijkstra_result["found"])
        self.assertEqual(dijkstra_result["cost"], 4.0)
        self.assertEqual(dijkstra_result["path_length"], 5)
        self.assertTrue(astar_result["found"])
        self.assertEqual(astar_result["cost"], 4.0)
        self.assertEqual(astar_result["path_length"], 5)

    def test_flood_fill_reports_connected_region_not_a_shortest_path(self) -> None:
        grid = [
            [0, 0, 1],
            [1, 0, 1],
            [0, 0, 0],
        ]
        result = flood_fill(grid, (0, 0))
        self.assertTrue(result["found"])
        self.assertGreaterEqual(result["nodes_explored"], 6)
        self.assertEqual(result["path"], [])
        self.assertEqual(result["path_length"], 0)


class TestGameMap(unittest.TestCase):
    """Tests for GameMap bounds, cell validation, hazard metadata, and reveal radius."""

    def test_grid_bounds_cell_access_and_coordinate_conversions(self) -> None:
        gm = GameMap(columns=8, rows=6, cell_size=40, origin_x=20, origin_y=104)
        self.assertTrue(gm.in_bounds(0, 0))
        self.assertTrue(gm.in_bounds(7, 5))
        self.assertFalse(gm.in_bounds(-1, 0))
        self.assertFalse(gm.in_bounds(8, 5))
        self.assertFalse(gm.in_bounds(0, 6))

        self.assertEqual(gm.get_cell(-1, 0), CELL_ROCK)
        self.assertEqual(gm.get_cell(8, 0), CELL_ROCK)
        self.assertEqual(gm.get_cell(2, 2), CELL_WATER)

        gm.set_cell(1, 0, CELL_ROCK)
        self.assertFalse(gm.is_walkable(1, 0))
        self.assertNotIn((1, 0), gm.get_neighbors(0, 0))
        self.assertIn((0, 1), gm.get_neighbors(0, 0))

        self.assertEqual(gm.grid_to_screen(2, 3), (100, 224))
        self.assertEqual(gm.grid_to_screen_center(2, 3), (120, 244))
        self.assertEqual(gm.screen_to_grid(120, 244), (2, 3))
        self.assertIsNone(gm.screen_to_grid(19, 104))
        self.assertIsNone(gm.screen_to_grid(1000, 1000))

    def test_valid_and_invalid_cell_types(self) -> None:
        gm = GameMap(columns=5, rows=5)
        for idx, cell_type in enumerate(sorted(VALID_CELL_TYPES)):
            gm.set_cell(idx % 5, idx // 5, cell_type)
            self.assertEqual(gm.get_cell(idx % 5, idx // 5), cell_type)

        # Out-of-bounds write with valid type does not raise or mutate metadata
        gm.set_cell(-1, 0, CELL_HAZARD)
        self.assertNotIn((-1, 0), gm.hazard_positions)

        for bad_type in (-1, 7, 99, True, False, "rock", None, 2.5):
            with self.subTest(bad_type=bad_type):
                with self.assertRaises(ValueError):
                    gm.set_cell(2, 2, bad_type)

    def test_hazard_metadata_synchronization(self) -> None:
        gm = GameMap(columns=6, rows=6)
        gm.set_cell(3, 3, CELL_HAZARD)
        gm.set_cell(3, 3, CELL_HAZARD)
        self.assertTrue(gm.is_hazard(3, 3))
        self.assertEqual(gm.hazard_positions, [(3, 3)])

        gm.set_cell(3, 3, CELL_WATER)
        self.assertFalse(gm.is_hazard(3, 3))
        self.assertEqual(gm.hazard_positions, [])

        gm.set_cell(4, 4, CELL_HAZARD)
        self.assertEqual(gm.hazard_positions, [(4, 4)])
        gm.set_cell(4, 4, CELL_ROCK)
        self.assertFalse(gm.is_hazard(4, 4))
        self.assertEqual(gm.hazard_positions, [])

    def test_euclidean_reveal_radius_and_negative_radius(self) -> None:
        gm = GameMap(columns=11, rows=11)
        self.assertEqual(gm.reveal_radius((5, 5), -1), [])
        self.assertEqual(gm.explored, set())

        revealed = set(gm.reveal_radius((5, 5), 2))
        self.assertIn((5, 5), revealed)
        self.assertIn((6, 6), revealed)  # 1^2 + 1^2 = 2 <= 4
        self.assertIn((7, 5), revealed)  # 2^2 + 0^2 = 4 <= 4
        self.assertNotIn((7, 6), revealed)  # 2^2 + 1^2 = 5 > 4
        self.assertNotIn((7, 7), revealed)  # 2^2 + 2^2 = 8 > 4

        # Second reveal at same center returns no new cells
        self.assertEqual(gm.reveal_radius((5, 5), 2), [])

    def test_sonar_highlight_expiration(self) -> None:
        gm = GameMap(columns=7, rows=7)
        gm.reveal_radius((3, 3), 1, highlight_duration=2.0)
        self.assertEqual(gm.sonar_highlighted[(3, 3)], 2.0)
        self.assertEqual(gm.sonar_highlighted[(3, 2)], 2.0)

        gm.update_highlights(1.25)
        self.assertAlmostEqual(gm.sonar_highlighted[(3, 3)], 0.75)

        gm.update_highlights(0.75)
        self.assertEqual(gm.sonar_highlighted, {})


class TestMapGenerator(unittest.TestCase):
    """Tests for level layouts, patrols, coral, validation, and reachability."""

    def test_level_1_dimensions_objectives_and_mission_metadata_preservation(self) -> None:
        gm = generate_level_map(1)
        self.assertEqual((gm.columns, gm.rows), (22, 17))
        self.assertEqual(len(_LEVEL_01_LAYOUT), 17)
        self.assertTrue(all(len(row) == 22 for row in _LEVEL_01_LAYOUT))
        self.assertEqual(gm.start_pos, (2, 8))
        self.assertEqual(gm.extraction_pos, (20, 8))
        self.assertEqual(gm.data_positions, [(7, 2), (18, 4), (11, 13)])
        self.assertEqual(gm.researcher_positions, [(5, 12), (18, 12)])
        self.assertEqual(gm.hazard_positions, [(9, 6), (16, 7), (13, 10)])
        self.assertTrue(gm.is_explored(*gm.start_pos))

        # Verify MissionManager collection/rescue keeps objective metadata lists intact
        missions = MissionManager(gm)
        self.assertTrue(missions.try_collect_data((7, 2)))
        self.assertEqual(gm.get_cell(7, 2), CELL_WATER)
        self.assertEqual(gm.data_positions, [(7, 2), (18, 4), (11, 13)])

        self.assertTrue(missions.try_rescue_researcher((5, 12)))
        self.assertEqual(gm.get_cell(5, 12), CELL_WATER)
        self.assertEqual(gm.researcher_positions, [(5, 12), (18, 12)])

    def test_patrol_validity_and_reachability(self) -> None:
        gm = generate_level_map(1)
        expected_patrol = [(12, 5), (15, 5), (14, 11), (12, 11)]
        self.assertEqual(gm.predator_patrols, [expected_patrol])
        for wp in expected_patrol:
            self.assertTrue(gm.is_walkable(*wp))
            self.assertEqual(gm.get_cell(*wp), CELL_WATER)

        for a, b in zip(expected_patrol, expected_patrol[1:] + [expected_patrol[0]]):
            leg = bfs(gm.grid, a, b)
            self.assertTrue(leg["found"], f"Patrol leg {a} -> {b} blocked")

    def test_coral_placement(self) -> None:
        gm = generate_level_map(1)
        expected_coral = [
            (3, 2, 0),
            (11, 2, 1),
            (17, 6, 2),
            (4, 10, 1),
            (14, 13, 0),
            (18, 14, 2),
        ]
        self.assertEqual(gm.coral_decor, expected_coral)
        for col, row, _ in gm.coral_decor:
            self.assertTrue(gm.in_bounds(col, row))
            self.assertEqual(gm.get_cell(col, row), CELL_ROCK)

    def test_invalid_level_ids_raise_value_error(self) -> None:
        for bad_level_id in (0, -1, 4, True, False, 1.0, "1", None):
            with self.subTest(level_id=bad_level_id):
                with self.assertRaises(ValueError):
                    generate_level_map(bad_level_id)  # type: ignore[arg-type]

    def test_level_2_and_3_dimensions_objectives_and_metadata(self) -> None:
        expected = {
            2: {
                "dimensions": (30, 22),
                "start": (2, 2),
                "extraction": (27, 19),
                "data": [(26, 2), (3, 11), (25, 11), (4, 19)],
                "researchers": [(20, 6), (14, 11), (25, 19)],
                "hazards": [(12, 2), (3, 6), (23, 11), (15, 16), (4, 18)],
                "patrols": [[(14, 2), (22, 6), (14, 7), (8, 2)]],
                "coral": [
                    (3, 4, 0),
                    (12, 4, 1),
                    (27, 8, 2),
                    (3, 13, 0),
                    (16, 17, 1),
                    (27, 17, 2),
                ],
            },
            3: {
                "dimensions": (40, 28),
                "start": (2, 2),
                "extraction": (37, 26),
                "data": [(34, 2), (4, 8), (28, 12), (5, 18), (36, 22)],
                "researchers": [(34, 8), (13, 12), (29, 18), (6, 22)],
                "hazards": [(16, 3), (4, 12), (37, 14), (19, 18), (6, 25), (33, 25)],
                "patrols": [[(20, 2), (34, 7), (26, 8), (14, 8)]],
                "coral": [
                    (3, 5, 0),
                    (16, 5, 1),
                    (37, 10, 2),
                    (10, 15, 0),
                    (28, 20, 1),
                    (37, 24, 2),
                ],
            },
        }

        for level_id, spec in expected.items():
            with self.subTest(level_id=level_id):
                gm = generate_level_map(level_id)
                self.assertEqual((gm.columns, gm.rows), spec["dimensions"])
                self.assertEqual(gm.start_pos, spec["start"])
                self.assertEqual(gm.extraction_pos, spec["extraction"])
                self.assertEqual(gm.data_positions, spec["data"])
                self.assertEqual(gm.researcher_positions, spec["researchers"])
                self.assertEqual(gm.hazard_positions, spec["hazards"])
                self.assertEqual(gm.predator_patrols, spec["patrols"])
                self.assertEqual(gm.coral_decor, spec["coral"])

                reachable = set(flood_fill(gm.grid, gm.start_pos)["visited"])
                required = (
                    gm.data_positions
                    + gm.researcher_positions
                    + [gm.extraction_pos]
                    + [point for route in gm.predator_patrols for point in route]
                )
                self.assertTrue(all(point in reachable for point in required))

                for researcher in gm.researcher_positions:
                    self.assertTrue(
                        any(
                            neighbor in reachable
                            for neighbor in gm.get_neighbors(*researcher)
                        ),
                        f"Researcher at {researcher} has no reachable interaction cell",
                    )

                for route in gm.predator_patrols:
                    self.assertTrue(route)
                    for waypoint in route:
                        self.assertTrue(gm.is_walkable(*waypoint))
                    for start, goal in zip(route, route[1:] + route[:1]):
                        self.assertTrue(bfs(gm.grid, start, goal)["found"])

                for col, row, _ in gm.coral_decor:
                    self.assertTrue(gm.in_bounds(col, row))
                    self.assertEqual(gm.get_cell(col, row), CELL_ROCK)

    def test_invalid_layout_character_raises_value_error_with_coordinate(self) -> None:
        bad_layout = list(_LEVEL_01_LAYOUT)
        row8 = list(bad_layout[8])
        row8[10] = "X"
        bad_layout[8] = "".join(row8)

        with patch.dict(map_generator._LEVEL_LAYOUTS, {99: tuple(bad_layout)}):
            with self.assertRaises(ValueError) as ctx:
                generate_level_map(99)
        self.assertIn("X", str(ctx.exception))
        self.assertIn("(10, 8)", str(ctx.exception))

    def test_objective_and_patrol_reachability(self) -> None:
        gm = generate_level_map(1)
        reachable = set(flood_fill(gm.grid, gm.start_pos)["visited"])
        for target in (
            gm.data_positions
            + gm.researcher_positions
            + [gm.extraction_pos]
            + gm.predator_patrols[0]
        ):
            self.assertIn(target, reachable)

        # Sealing off the extraction point must trigger ValueError
        blocked_layout = list(_LEVEL_01_LAYOUT)
        row7 = list(blocked_layout[7])
        row8 = list(blocked_layout[8])
        row9 = list(blocked_layout[9])
        row7[20] = "#"
        row8[19] = "#"
        row9[20] = "#"
        blocked_layout[7] = "".join(row7)
        blocked_layout[8] = "".join(row8)
        blocked_layout[9] = "".join(row9)

        with patch.dict(map_generator._LEVEL_LAYOUTS, {98: tuple(blocked_layout)}):
            with patch.dict(
                map_generator._LEVEL_PREDATOR_PATROLS,
                {98: map_generator._LEVEL_PREDATOR_PATROLS[1]},
            ), patch.dict(
                map_generator._LEVEL_CORAL_DECOR,
                {98: map_generator._LEVEL_CORAL_DECOR[1]},
            ):
                with self.assertRaises(ValueError):
                    generate_level_map(98)


class TestObjectiveGuidance(unittest.TestCase):
    """Tests that objective guidance only uses discovered logical positions."""

    def test_guidance_stays_hidden_until_discovery_and_uses_real_coordinates(self) -> None:
        adapter = GameplayAdapter(1)
        snap = adapter.get_snapshot()
        self.assertIsNone(snap.next_objective_label)
        self.assertIsNone(snap.next_objective_direction)

        adapter.game_map.reveal_radius((7, 2), 4)
        snap = adapter.get_snapshot()
        self.assertEqual(snap.next_objective_label, "RESEARCH DATA")
        # Route from (2,8) goes north around the trench barrier before heading east.
        self.assertEqual(snap.next_objective_direction, "NORTH")
        self.assertEqual(snap.next_objective_distance, 15)

    def test_guidance_switches_to_extraction_only_after_unlock_and_discovery(self) -> None:
        adapter = GameplayAdapter(1)
        for coord in adapter.game_map.data_positions:
            self.assertTrue(adapter.missions.try_collect_data(coord))
        for coord in adapter.game_map.researcher_positions:
            self.assertTrue(adapter.missions.try_rescue_researcher(coord))

        snap = adapter.get_snapshot()
        self.assertTrue(snap.can_extract)
        self.assertIsNone(snap.next_objective_label)

        adapter.game_map.reveal_radius(adapter.game_map.extraction_pos, 1)
        snap = adapter.get_snapshot()
        self.assertEqual(snap.next_objective_label, "EXTRACTION POINT")
        self.assertEqual(snap.next_objective_direction, "NORTH")
        self.assertEqual(snap.next_objective_distance, 24)


class TestLevelSelection(unittest.TestCase):
    """Tests that all three mission cards launch their selected level."""

    def test_all_level_cards_are_available_and_launch_the_matching_level(self) -> None:
        class FakeScreenManager:
            def __init__(self) -> None:
                self.transition = None

            def set_screen(self, name: str, **kwargs) -> None:
                self.transition = (name, kwargs)

        pygame.init()
        try:
            screen_manager = FakeScreenManager()
            screen = LevelSelectionScreen(screen_manager)
            expected = [
                (1, "SHALLOW DESCENT"),
                (2, "ABYSSAL TRENCH"),
                (3, "COLLAPSED RESEARCH ZONE"),
            ]

            self.assertEqual(len(screen.cards), len(expected))
            for card, (level_id, level_name) in zip(screen.cards, expected):
                with self.subTest(level_id=level_id):
                    self.assertTrue(card.unlocked)
                    card.trigger()
                    self.assertEqual(
                        screen_manager.transition,
                        (
                            "gameplay",
                            {
                                "level_id": level_id,
                                "level_name": level_name,
                                "reset": True,
                            },
                        ),
                    )
            self.assertEqual(screen._notification_lines, [])
        finally:
            pygame.quit()


class TestPredatorMovementTiming(unittest.TestCase):
    """Ensure predator travel is slower without changing attack settings."""

    def test_patrol_and_chase_step_intervals_are_approximately_30_percent_longer(self) -> None:
        self.assertAlmostEqual(Predator.PATROL_STEP_INTERVAL, 0.8)
        self.assertAlmostEqual(Predator.CHASE_STEP_INTERVAL, 0.5)
        self.assertGreater(Predator.PATROL_STEP_INTERVAL, 0.55)
        self.assertGreater(Predator.CHASE_STEP_INTERVAL, 0.34)
        self.assertEqual(Predator.DETECTION_RANGE, 5.0)
        self.assertEqual(Predator.ATTACK_RANGE, 1.1)
        self.assertEqual(Predator.ATTACK_COOLDOWN, 1.8)
        self.assertEqual(Predator.SPAWN_GRACE_SECONDS, 3.0)

    def test_predator_grace_and_attack_cooldown_control_damage_events(self) -> None:
        gm = generate_level_map(1)
        predator = Predator(gm.predator_patrols[0])
        resources = ResourceManager()

        predator.update(2.0, gm, predator.position, resources)
        self.assertFalse(predator.last_attack_hit)
        self.assertEqual(resources.hull, 100.0)

        predator.update(1.5, gm, predator.position, resources)
        self.assertTrue(predator.last_attack_hit)
        self.assertEqual(resources.hull, 100.0 - ResourceManager.PREDATOR_DAMAGE)
        self.assertEqual(resources.last_damage_source, "PREDATOR")

        predator.update(1.0, gm, predator.position, resources)
        self.assertFalse(predator.last_attack_hit)
        self.assertEqual(resources.hull, 100.0 - ResourceManager.PREDATOR_DAMAGE)

    def test_hazard_damage_records_source(self) -> None:
        gm = GameMap(columns=6, rows=6)
        gm.set_cell(2, 3, CELL_HAZARD)
        resources = ResourceManager()
        player = PlayerSubmarine((2, 2))
        missions = MissionManager(gm)

        self.assertTrue(player.move(0, 1, gm, resources))
        self.assertEqual(resources.last_damage_source, "HAZARD")
        self.assertEqual(resources.hull, 100.0 - ResourceManager.HAZARD_DAMAGE)


if __name__ == "__main__":
    unittest.main()
