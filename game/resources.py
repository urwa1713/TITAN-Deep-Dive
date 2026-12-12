"""
Resources management module for TITAN: Deep Dive.

Tracks and updates submarine Oxygen, Battery, and Hull Integrity,
handles sonar energy consumption and hazard/predator damage, and reports
low-resource warnings and depletion failure conditions.
"""

import settings


class ResourceManager:
    """Manages submarine Oxygen, Battery, and Hull Integrity percentages."""

    OXYGEN_DRAIN_PER_SEC = 0.65
    BATTERY_DRAIN_PER_SEC = 0.32
    SONAR_BATTERY_COST = 8.0
    HAZARD_DAMAGE = 12.0
    PREDATOR_DAMAGE = 16.0
    LOW_THRESHOLD = 25.0

    def __init__(self) -> None:
        """Initialize resources to their default starting levels."""
        self.oxygen: float = float(settings.DEFAULT_OXYGEN)
        self.battery: float = float(settings.DEFAULT_BATTERY)
        self.hull: float = float(settings.DEFAULT_HEALTH)
        self.last_damage_source: str | None = None

    def reset(self) -> None:
        """Restore Oxygen, Battery, and Hull Integrity to 100%."""
        self.oxygen = float(settings.DEFAULT_OXYGEN)
        self.battery = float(settings.DEFAULT_BATTERY)
        self.hull = float(settings.DEFAULT_HEALTH)
        self.last_damage_source = None

    def update(self, delta_time: float) -> None:
        """Apply continuous time-based Oxygen and Battery consumption."""
        self.oxygen = max(0.0, self.oxygen - self.OXYGEN_DRAIN_PER_SEC * delta_time)
        self.battery = max(0.0, self.battery - self.BATTERY_DRAIN_PER_SEC * delta_time)

    def has_battery_for(self, cost: float) -> bool:
        """Return True if remaining battery covers cost."""
        return self.battery >= cost

    def consume_battery(self, cost: float) -> bool:
        """Consume battery if sufficient charge exists; return True on success."""
        if not self.has_battery_for(cost):
            return False
        self.battery = max(0.0, self.battery - cost)
        return True

    def damage_hull(self, amount: float, source: str | None = None) -> float:
        """Reduce hull integrity by amount and return updated hull percentage."""
        self.hull = max(0.0, self.hull - max(0.0, amount))
        if amount > 0.0:
            self.last_damage_source = source
        return self.hull

    def is_oxygen_depleted(self) -> bool:
        """Return True when Oxygen reaches zero."""
        return self.oxygen <= 0.0

    def is_hull_destroyed(self) -> bool:
        """Return True when Hull Integrity reaches zero."""
        return self.hull <= 0.0

    def is_battery_depleted(self) -> bool:
        """Return True when Battery reaches zero."""
        return self.battery <= 0.0

    def is_low(self, resource_name: str) -> bool:
        """Return True if the named resource is at or below LOW_THRESHOLD."""
        value = getattr(self, resource_name, 100.0)
        return value <= self.LOW_THRESHOLD

    def get_failure_reason(self) -> str | None:
        """Return the active survival failure reason, or None if still alive."""
        if self.is_oxygen_depleted():
            return "Oxygen reserves depleted before reaching extraction."
        if self.is_hull_destroyed():
            return "Submarine hull integrity collapsed under deep-trench damage."
        return None
