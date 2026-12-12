"""Automated unit tests for ResourceManager drain, damage, clamping, and failures."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.resources import ResourceManager


class TestResources(unittest.TestCase):
    """Verify survival resource drain rates, damage tracking, clamping, and reset."""

    def test_oxygen_and_battery_passive_drain_rates(self) -> None:
        rm = ResourceManager()
        rm.update(10.0)
        self.assertAlmostEqual(rm.oxygen, 100.0 - 10.0 * ResourceManager.OXYGEN_DRAIN_PER_SEC)
        self.assertAlmostEqual(rm.battery, 100.0 - 10.0 * ResourceManager.BATTERY_DRAIN_PER_SEC)
        self.assertEqual(rm.hull, 100.0)

    def test_clamping_and_battery_consumption(self) -> None:
        rm = ResourceManager()
        self.assertTrue(rm.consume_battery(ResourceManager.SONAR_BATTERY_COST))
        self.assertAlmostEqual(rm.battery, 92.0)

        # Reject spending more than available battery
        self.assertFalse(rm.consume_battery(95.0))
        self.assertAlmostEqual(rm.battery, 92.0)

        rm.update(500.0)
        self.assertEqual(rm.oxygen, 0.0)
        self.assertEqual(rm.battery, 0.0)

    def test_distinct_damage_sources_and_clamping(self) -> None:
        rm = ResourceManager()
        rm.damage_hull(ResourceManager.HAZARD_DAMAGE, "HAZARD")
        self.assertEqual(rm.last_damage_source, "HAZARD")
        self.assertEqual(rm.hull, 88.0)

        rm.damage_hull(ResourceManager.PREDATOR_DAMAGE, "PREDATOR")
        self.assertEqual(rm.last_damage_source, "PREDATOR")
        self.assertEqual(rm.hull, 72.0)

        rm.damage_hull(500.0, "PREDATOR")
        self.assertEqual(rm.hull, 0.0)

    def test_individual_failure_reasons_and_reset(self) -> None:
        rm_oxy = ResourceManager()
        rm_oxy.oxygen = 0.0
        self.assertIn("OXYGEN", (rm_oxy.get_failure_reason() or "").upper())

        rm_bat = ResourceManager()
        rm_bat.battery = 0.0
        self.assertTrue(rm_bat.is_battery_depleted())
        self.assertIsNone(rm_bat.get_failure_reason())

        rm_hull = ResourceManager()
        rm_hull.hull = 0.0
        self.assertIn("HULL", (rm_hull.get_failure_reason() or "").upper())

        rm_hull.reset()
        self.assertEqual((rm_hull.oxygen, rm_hull.battery, rm_hull.hull), (100.0, 100.0, 100.0))
        self.assertIsNone(rm_hull.get_failure_reason())
        self.assertIsNone(rm_hull.last_damage_source)


if __name__ == "__main__":
    unittest.main()
