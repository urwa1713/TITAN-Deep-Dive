"""End-to-end automated playthrough and screen/algorithm verification tests."""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from algorithms.dijkstra import dijkstra
from screens.integrations import AlgorithmAdapter, GameplayAdapter
from screens.gameplay import GameplayScreen


class _MockManager:
    """Minimal ScreenManager double capturing screen transitions."""

    def __init__(self) -> None:
        self.transitions: list[tuple[str, dict]] = []

    def set_screen(self, name: str, **kwargs) -> None:
        self.transitions.append((name, kwargs))


class TestFullMissions(unittest.TestCase):
    """Simulate full mission runs across Levels 1, 2, 3 plus failures & reset."""

    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.font.init()

    def _simulate_full_mission(self, level_id: int) -> GameplayAdapter:
        adapter = GameplayAdapter(level_id, f"LEVEL {level_id}")
        # Simulate real turn-based exploration & collection via safe Dijkstra routing
        targets = list(adapter.game_map.data_positions) + list(
            adapter.game_map.researcher_positions
        )
        while targets:
            # Pick nearest remaining objective by hazard-aware Dijkstra cost
            routes = [
                (dijkstra(adapter.game_map.grid, adapter.player.position, t), t)
                for t in targets
            ]
            best_res, target = min(
                routes,
                key=lambda item: float(item[0]["cost"] if item[0]["cost"] is not None else 9999),
            )
            self.assertTrue(best_res["found"], f"Level {level_id} target {target} unreachable")
            for step in best_res["path"][1:]:
                dx = step[0] - adapter.player.position[0]
                dy = step[1] - adapter.player.position[1]
                moved = adapter.player.move(dx, dy, adapter.game_map, adapter.resources)
                self.assertTrue(moved)
                adapter.update(0.16)
                if adapter.missions.interact_near(adapter.player.position):
                    break
            targets.remove(target)

        self.assertTrue(adapter.missions.can_extract())

        # Route cleanly to extraction point
        ext_res = dijkstra(
            adapter.game_map.grid, adapter.player.position, adapter.game_map.extraction_pos
        )
        self.assertTrue(ext_res["found"])
        for step in ext_res["path"][1:]:
            dx = step[0] - adapter.player.position[0]
            dy = step[1] - adapter.player.position[1]
            adapter.player.move(dx, dy, adapter.game_map, adapter.resources)
            adapter.update(0.16)
            if adapter._outcome == "complete":
                break

        self.assertEqual(adapter._outcome, "complete")
        self.assertGreater(adapter.resources.oxygen, 0.0)
        self.assertGreater(adapter.resources.battery, 0.0)
        self.assertGreater(adapter.resources.hull, 0.0)
        return adapter

    def test_all_three_levels_are_completable_end_to_end(self) -> None:
        for level_id in (1, 2, 3):
            with self.subTest(level_id=level_id):
                self._simulate_full_mission(level_id)

    def test_failure_modes_and_result_transition_and_reset(self) -> None:
        for attr, expected_word in (("oxygen", "OXYGEN"), ("hull", "HULL")):
            with self.subTest(failure_resource=attr):
                mgr = _MockManager()
                screen = GameplayScreen(mgr)
                screen.on_enter(level_id=1, level_name="SHALLOW DESCENT")
                setattr(screen.adapter.resources, attr, 0.0)
                screen.update(0.05)

                self.assertEqual(len(mgr.transitions), 1)
                dest, payload = mgr.transitions[0]
                self.assertEqual(dest, "result")
                self.assertFalse(payload["success"])
                self.assertIn(expected_word, (payload["reason"] or "").upper())

        # Depleting battery disables sonar cleanly without crashing
        adapter_bat = GameplayAdapter(1)
        adapter_bat.resources.battery = 0.0
        adapter_bat.update(0.05)
        self.assertTrue(adapter_bat.resources.is_battery_depleted())
        self.assertFalse(
            adapter_bat.sonar.activate(
                adapter_bat.player.position,
                adapter_bat.game_map,
                adapter_bat.resources,
                adapter_bat.missions,
                [],
            )
        )

        # Verify reset clears progress cleanly
        adapter = self._simulate_full_mission(1)
        adapter.reset(2, "ABYSSAL TRENCH")
        self.assertIsNone(adapter._outcome)
        self.assertIsNone(adapter._failure_reason)
        self.assertEqual(adapter.resources.hull, 100.0)
        self.assertEqual(adapter.missions.collected_data, set())
        self.assertEqual(adapter.missions.rescued_researchers, set())

    def test_all_five_algorithms_run_cleanly_through_adapter(self) -> None:
        alg_adapter = AlgorithmAdapter()
        gm = GameplayAdapter(1).game_map
        for desc in alg_adapter.algorithms:
            with self.subTest(algo=desc.key):
                self.assertTrue(desc.available, f"{desc.key} reported unavailable: {desc.status_reason}")
                res = alg_adapter.run_algorithm(
                    desc, gm.grid, gm.start_pos, gm.extraction_pos
                )
                self.assertTrue(res.available)
                self.assertTrue(res.found)
                self.assertGreater(res.nodes_explored, 0)


if __name__ == "__main__":
    unittest.main()
