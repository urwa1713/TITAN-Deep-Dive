"""Automated unit tests for SonarSystem activation, cooldown, reveal, and fade."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.map_generator import generate_level_map
from game.missions import MissionManager
from game.resources import ResourceManager
from game.sonar import SonarSystem


class TestSonar(unittest.TestCase):
    """Verify battery consumption, cooldown gating, tile reveals, and fade timers."""

    def test_sonar_activation_consumes_battery_and_enforces_cooldown(self) -> None:
        gm = generate_level_map(1)
        rm = ResourceManager()
        mm = MissionManager(gm)
        sonar = SonarSystem()

        origin = gm.data_positions[0]
        fired = sonar.activate(origin, gm, rm, mm, [route[0] for route in gm.predator_patrols])
        self.assertTrue(fired)
        self.assertAlmostEqual(rm.battery, 100.0 - ResourceManager.SONAR_BATTERY_COST)
        self.assertTrue(sonar.pulse_active)
        self.assertGreater(sonar.cooldown_remaining, 0.0)
        self.assertTrue(gm.is_explored(*origin))

        # Second fire immediately rejected due to cooldown
        self.assertFalse(sonar.activate(origin, gm, rm, mm, []))
        self.assertAlmostEqual(rm.battery, 100.0 - ResourceManager.SONAR_BATTERY_COST)

        # Advance past cooldown and confirm recovery
        sonar.update(SonarSystem.COOLDOWN_SECONDS + 0.1, rm)
        self.assertEqual(sonar.cooldown_remaining, 0.0)
        self.assertFalse(sonar.pulse_active)
        self.assertTrue(sonar.activate(origin, gm, rm, mm, []))

    def test_sonar_rejects_low_battery(self) -> None:
        gm = generate_level_map(1)
        rm = ResourceManager()
        rm.battery = ResourceManager.SONAR_BATTERY_COST - 1.0
        mm = MissionManager(gm)
        sonar = SonarSystem()

        self.assertFalse(sonar.activate(gm.start_pos, gm, rm, mm, []))
        self.assertIn("LOW BATTERY", sonar.status_message)

    def test_sonar_highlights_objectives_hazards_predators_and_fades(self) -> None:
        gm = generate_level_map(1)
        rm = ResourceManager()
        mm = MissionManager(gm)
        sonar = SonarSystem()

        pred_pos = gm.predator_patrols[0][0]
        target_data = gm.data_positions[0]
        origin = target_data
        self.assertTrue(sonar.activate(origin, gm, rm, mm, [pred_pos]))
        self.assertGreater(gm.sonar_highlighted.get(target_data, 0.0), 0.0)

        # Scan near predator so predator tile becomes sonar highlighted
        sonar.cooldown_remaining = 0.0
        self.assertTrue(sonar.activate(pred_pos, gm, rm, mm, [pred_pos]))
        self.assertGreater(gm.sonar_highlighted.get(pred_pos, 0.0), 0.0)

        # Highlight timers expire cleanly
        gm.update_highlights(SonarSystem.HIGHLIGHT_DURATION + 0.5)
        self.assertEqual(gm.sonar_highlighted, {})


if __name__ == "__main__":
    unittest.main()
