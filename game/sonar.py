"""
Sonar system module for TITAN: Deep Dive.

Handles active sonar pulse emissions centered on the submarine, battery cost,
cooldown management, expanding ring visualization state, and detection of
nearby research data, stranded researchers, hazards, and predators.
"""

import settings
from game.map import GameMap, GridCoord
from game.missions import MissionManager
from game.resources import ResourceManager


class SonarSystem:
    """Controls active sonar scans, cooldowns, and expanding pulse animation."""

    COOLDOWN_SECONDS = 3.5
    PULSE_DURATION = 0.85
    HIGHLIGHT_DURATION = 4.0

    def __init__(self) -> None:
        """Initialize sonar range, timers, and scan telemetry."""
        self.scan_range: int = settings.DEFAULT_SONAR_RANGE
        self.battery_cost: float = ResourceManager.SONAR_BATTERY_COST
        self.cooldown_remaining: float = 0.0
        self.pulse_active: bool = False
        self.pulse_elapsed: float = 0.0
        self.pulse_origin: GridCoord | None = None
        self.last_scan_counts: dict[str, int] = {
            "data": 0,
            "researchers": 0,
            "predators": 0,
            "hazards": 0,
        }
        self.status_message: str = "READY (PRESS SPACE)"

    def reset(self) -> None:
        """Reset sonar state for a fresh mission."""
        self.cooldown_remaining = 0.0
        self.pulse_active = False
        self.pulse_elapsed = 0.0
        self.pulse_origin = None
        self.last_scan_counts = {
            "data": 0,
            "researchers": 0,
            "predators": 0,
            "hazards": 0,
        }
        self.status_message = "READY (PRESS SPACE)"

    def can_activate(self, resources: ResourceManager) -> tuple[bool, str]:
        """Return (True, '') if sonar can fire, or (False, reason)."""
        if self.cooldown_remaining > 0.0:
            return False, f"RECHARGING ({self.cooldown_remaining:.1f}s)"
        if not resources.has_battery_for(self.battery_cost):
            return False, "OFFLINE (LOW BATTERY)"
        return True, "READY (PRESS SPACE)"

    def activate(
        self,
        origin: GridCoord,
        game_map: GameMap,
        resources: ResourceManager,
        missions: MissionManager,
        predator_positions: list[GridCoord] | None = None,
    ) -> bool:
        """Emit a sonar pulse if off cooldown and battery is sufficient."""
        ready, reason = self.can_activate(resources)
        if not ready:
            self.status_message = reason
            return False

        if not resources.consume_battery(self.battery_cost):
            self.status_message = "OFFLINE (LOW BATTERY)"
            return False

        game_map.reveal_radius(
            origin,
            self.scan_range,
            highlight_duration=self.HIGHLIGHT_DURATION,
        )

        ox, oy = origin
        r_sq = self.scan_range * self.scan_range

        data_hits = sum(
            1
            for coord in game_map.data_positions
            if coord not in missions.collected_data
            and (coord[0] - ox) ** 2 + (coord[1] - oy) ** 2 <= r_sq
        )
        researcher_hits = sum(
            1
            for coord in game_map.researcher_positions
            if coord not in missions.rescued_researchers
            and (coord[0] - ox) ** 2 + (coord[1] - oy) ** 2 <= r_sq
        )
        hazard_hits = sum(
            1
            for coord in game_map.hazard_positions
            if (coord[0] - ox) ** 2 + (coord[1] - oy) ** 2 <= r_sq
        )
        predator_hits = sum(
            1
            for coord in (predator_positions or [])
            if (coord[0] - ox) ** 2 + (coord[1] - oy) ** 2 <= r_sq
        )

        self.last_scan_counts = {
            "data": data_hits,
            "researchers": researcher_hits,
            "predators": predator_hits,
            "hazards": hazard_hits,
        }

        self.cooldown_remaining = self.COOLDOWN_SECONDS
        self.pulse_active = True
        self.pulse_elapsed = 0.0
        self.pulse_origin = origin

        findings: list[str] = []
        if data_hits:
            findings.append(f"{data_hits} data")
        if researcher_hits:
            findings.append(f"{researcher_hits} crew")
        if predator_hits:
            findings.append(f"{predator_hits} threat")
        if hazard_hits:
            findings.append(f"{hazard_hits} hazard")
        self.status_message = (
            f"SCAN: {', '.join(findings)}" if findings else "SCAN: CLEAR"
        )
        return True

    def update(self, delta_time: float, resources: ResourceManager) -> None:
        """Update sonar cooldown timer and expanding ring progress."""
        if self.cooldown_remaining > 0.0:
            self.cooldown_remaining = max(0.0, self.cooldown_remaining - delta_time)

        if self.pulse_active:
            self.pulse_elapsed += delta_time
            if self.pulse_elapsed >= self.PULSE_DURATION:
                self.pulse_active = False
                self.pulse_elapsed = 0.0

        if not self.pulse_active:
            if not resources.has_battery_for(self.battery_cost):
                self.status_message = "OFFLINE (LOW BATTERY)"
            elif self.cooldown_remaining > 0.0:
                self.status_message = f"RECHARGING ({self.cooldown_remaining:.1f}s)"
            else:
                self.status_message = "READY (PRESS SPACE)"

    def get_pulse_progress(self) -> float:
        """Return normalized pulse expansion progress in [0.0, 1.0]."""
        if not self.pulse_active:
            return 0.0
        return min(1.0, self.pulse_elapsed / self.PULSE_DURATION)

    def get_pulse_radius_pixels(self, cell_size: int) -> float:
        """Return current visual sonar ring radius in pixels."""
        return self.get_pulse_progress() * (self.scan_range * cell_size)
