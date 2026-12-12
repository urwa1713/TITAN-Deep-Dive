"""Automated unit and integration tests for Predator AI & threat aggregation."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.map import CELL_ROCK, GameMap
from game.map_generator import generate_level_map
from game.predator import Predator, aggregate_threat_status
from game.resources import ResourceManager
from screens.integrations import GameplayAdapter


class TestPredatorBehavior(unittest.TestCase):
    """Tests predator state transitions, A* pathing, grace/cooldowns, and aggregation."""

    def test_state_transitions_patrol_chase_return_patrol(self) -> None:
        gm = generate_level_map(1)
        pred = Predator([(12, 5), (15, 5), (14, 11), (12, 11)])
        resources = ResourceManager()

        self.assertEqual(pred.state, "PATROL")
        # Player within DETECTION_RANGE -> transitions to CHASE
        pred.update(0.1, gm, (10, 5), resources)
        self.assertEqual(pred.state, "CHASE")

        # Player far past LOSE_INTEREST_RANGE -> transitions to RETURN
        pred.update(0.1, gm, (2, 14), resources)
        self.assertEqual(pred.state, "RETURN")

        # Snap to target home waypoint and step once -> transitions back to PATROL
        home = pred.patrol_waypoints[pred._waypoint_index]
        pred.col, pred.row = home
        pred.update(pred.patrol_step_interval + 0.05, gm, (2, 14), resources)
        self.assertEqual(pred.state, "PATROL")

    def test_grace_period_and_discrete_attack_cooldown(self) -> None:
        gm = generate_level_map(1)
        pred = Predator([(12, 5), (15, 5)], attack_damage=16.0)
        resources = ResourceManager()

        # Inside attack range but within spawn grace period -> zero damage
        pred.update(2.0, gm, pred.position, resources)
        self.assertFalse(pred.last_attack_hit)
        self.assertEqual(resources.hull, 100.0)

        # Grace expires -> one discrete attack
        pred.update(1.2, gm, pred.position, resources)
        self.assertTrue(pred.last_attack_hit)
        self.assertEqual(resources.hull, 84.0)
        self.assertEqual(resources.last_damage_source, "PREDATOR")

        # Immediate subsequent update during cooldown -> blocked
        pred.update(0.8, gm, pred.position, resources)
        self.assertFalse(pred.last_attack_hit)
        self.assertEqual(resources.hull, 84.0)

        # After cooldown elapses -> second attack succeeds
        pred.update(1.1, gm, pred.position, resources)
        self.assertTrue(pred.last_attack_hit)
        self.assertEqual(resources.hull, 68.0)

    def test_astar_navigation_around_wall_and_path_cache_reuse(self) -> None:
        gm = GameMap(9, 7)
        for row in range(1, 6):
            gm.set_cell(4, row, CELL_ROCK)
        # Leave single north opening at (4, 0)
        pred = Predator([(2, 3), (6, 3)])
        resources = ResourceManager()

        # Force chase toward (6, 3) on opposite side of wall
        pred.update(0.05, gm, (6, 3), resources)
        self.assertEqual(pred.state, "CHASE")
        step1 = pred._compute_next_step(gm, (6, 3))
        self.assertIsNotNone(step1)
        self.assertTrue(gm.is_walkable(*step1))
        self.assertGreater(len(pred._cached_path), 2)

        # Advancing along cached route pops cached step cleanly
        old_len = len(pred._cached_path)
        self.assertTrue(pred._step_toward(gm, (6, 3)))
        self.assertEqual(len(pred._cached_path), old_len - 1)
        self.assertEqual(pred.position, pred._cached_path[0])

    def test_multi_predator_threat_aggregation_ranks_highest_severity(self) -> None:
        p_far = Predator([(20, 15)])
        p_detect = Predator([(8, 5)])
        p_chase = Predator([(4, 2)])
        p_chase.state = "CHASE"
        p_attack = Predator([(3, 2)])
        p_attack.state = "CHASE"
        p_attack.last_attack_hit = True

        # Only far + detected
        tier, _, _, danger, _ = aggregate_threat_status([p_far, p_detect], (2, 2))
        self.assertEqual(tier, "DETECTED")
        self.assertTrue(danger)

        # Far first, chasing second -> still CHASING
        tier, _, _, danger, _ = aggregate_threat_status([p_far, p_chase], (2, 2))
        self.assertEqual(tier, "CHASING")
        self.assertTrue(danger)

        # Attacking takes precedence over chasing
        tier, _, _, danger, _ = aggregate_threat_status(
            [p_far, p_chase, p_attack], (2, 2)
        )
        self.assertEqual(tier, "ATTACKING")
        self.assertTrue(danger)

        # Returning tier when all distant except returning predator
        p_ret = Predator([(20, 14)])
        p_ret.state = "RETURN"
        tier, _, _, danger, _ = aggregate_threat_status([p_far, p_ret], (2, 2))
        self.assertEqual(tier, "RETURNING")
        self.assertFalse(danger)

    def test_level_difficulty_scaling_across_levels(self) -> None:
        a1 = GameplayAdapter(1)
        a2 = GameplayAdapter(2)
        a3 = GameplayAdapter(3)
        self.assertLess(a1.predators[0].detection_range, a3.predators[0].detection_range)
        self.assertGreater(a1.predators[0].chase_step_interval, a3.predators[0].chase_step_interval)
        self.assertLess(a1.predators[0].attack_damage, a3.predators[0].attack_damage)
        self.assertEqual(a2.predators[0].attack_damage, ResourceManager.PREDATOR_DAMAGE)


if __name__ == "__main__":
    unittest.main()
