"""
Predator AI entity module for TITAN: Deep Dive.

Implements an autonomous underwater predator with PATROL, CHASE, and RETURN
states, using A* pathfinding from algorithms/astar.py to navigate around
trench obstacles and attack the submarine within fair contact range.
"""

from algorithms.astar import astar
from algorithms.bfs import bfs
from game.map import GameMap, GridCoord
from game.resources import ResourceManager


class Predator:
    """Autonomous trench predator patrolling and hunting via A* pathfinding."""

    DETECTION_RANGE = 5.0
    LOSE_INTEREST_RANGE = 7.5
    ATTACK_RANGE = 1.1
    PATROL_STEP_INTERVAL = 0.8
    CHASE_STEP_INTERVAL = 0.5
    ATTACK_COOLDOWN = 1.8
    SPAWN_GRACE_SECONDS = 3.0
    VISUAL_LERP_SPEED = 10.0

    def __init__(
        self,
        patrol_waypoints: list[GridCoord],
        *,
        detection_range: float | None = None,
        lose_interest_range: float | None = None,
        attack_range: float | None = None,
        patrol_step_interval: float | None = None,
        chase_step_interval: float | None = None,
        attack_cooldown: float | None = None,
        spawn_grace_seconds: float | None = None,
        attack_damage: float | None = None,
    ) -> None:
        """Initialize predator at the first patrol waypoint with optional difficulty tuning."""
        self.patrol_waypoints: list[GridCoord] = list(patrol_waypoints) or [(12, 5)]
        self._waypoint_index: int = 0

        self.detection_range: float = (
            self.DETECTION_RANGE if detection_range is None else float(detection_range)
        )
        self.lose_interest_range: float = (
            self.LOSE_INTEREST_RANGE
            if lose_interest_range is None
            else float(lose_interest_range)
        )
        self.attack_range: float = (
            self.ATTACK_RANGE if attack_range is None else float(attack_range)
        )
        self.patrol_step_interval: float = (
            self.PATROL_STEP_INTERVAL
            if patrol_step_interval is None
            else float(patrol_step_interval)
        )
        self.chase_step_interval: float = (
            self.CHASE_STEP_INTERVAL
            if chase_step_interval is None
            else float(chase_step_interval)
        )
        self.attack_cooldown: float = (
            self.ATTACK_COOLDOWN if attack_cooldown is None else float(attack_cooldown)
        )
        self.spawn_grace_seconds: float = (
            self.SPAWN_GRACE_SECONDS
            if spawn_grace_seconds is None
            else float(spawn_grace_seconds)
        )
        self.attack_damage: float = (
            float(ResourceManager.PREDATOR_DAMAGE)
            if attack_damage is None
            else float(attack_damage)
        )

        self.col: int = self.patrol_waypoints[0][0]
        self.row: int = self.patrol_waypoints[0][1]
        self.visual_col: float = float(self.col)
        self.visual_row: float = float(self.row)
        self.facing: GridCoord = (1, 0)

        self.state: str = "PATROL"  # PATROL, CHASE, or RETURN
        self._step_timer: float = 0.0
        self._attack_cooldown: float = 0.0
        self._spawn_grace_remaining: float = self.spawn_grace_seconds
        self.last_attack_hit: bool = False
        self._cached_goal: GridCoord | None = None
        self._cached_path: list[GridCoord] = []

    @property
    def position(self) -> GridCoord:
        """Return current integer grid coordinate (col, row)."""
        return (self.col, self.row)

    def reset(self) -> None:
        """Reset predator to its initial patrol state and start position."""
        self._waypoint_index = 0
        self.col, self.row = self.patrol_waypoints[0]
        self.visual_col = float(self.col)
        self.visual_row = float(self.row)
        self.facing = (1, 0)
        self.state = "PATROL"
        self._step_timer = 0.0
        self._attack_cooldown = 0.0
        self._spawn_grace_remaining = self.spawn_grace_seconds
        self.last_attack_hit = False
        self._cached_goal = None
        self._cached_path = []

    @staticmethod
    def _euclidean_distance(a: GridCoord, b: GridCoord) -> float:
        """Compute Euclidean grid distance between two cells."""
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5

    def _compute_next_step(
        self, game_map: GameMap, target: GridCoord
    ) -> GridCoord | None:
        """Compute next walkable cell toward target using cached A* (BFS fallback)."""
        if self.position == target:
            self._cached_goal = target
            self._cached_path = [self.position]
            return None

        if (
            self._cached_goal == target
            and len(self._cached_path) >= 2
            and self._cached_path[0] == self.position
        ):
            cached_next = self._cached_path[1]
            if game_map.is_walkable(cached_next[0], cached_next[1]):
                return cached_next

        result = astar(game_map.grid, self.position, target)
        path = result.get("path", [])
        if len(path) >= 2:
            self._cached_goal = target
            self._cached_path = list(path)
            return path[1]

        bfs_result = bfs(game_map.grid, self.position, target)
        bfs_path = bfs_result.get("path", [])
        if len(bfs_path) >= 2:
            self._cached_goal = target
            self._cached_path = list(bfs_path)
            return bfs_path[1]

        self._cached_goal = None
        self._cached_path = []
        return None

    def _step_toward(self, game_map: GameMap, target: GridCoord) -> bool:
        """Advance one walkable grid step toward target."""
        next_cell = self._compute_next_step(game_map, target)
        if next_cell is None or not game_map.is_walkable(next_cell[0], next_cell[1]):
            self._cached_goal = None
            self._cached_path = []
            return False

        dx = next_cell[0] - self.col
        dy = next_cell[1] - self.row
        if dx != 0 or dy != 0:
            self.facing = (dx, dy)
        self.col, self.row = next_cell
        if len(self._cached_path) >= 2 and self._cached_path[1] == next_cell:
            self._cached_path = self._cached_path[1:]
        else:
            self._cached_goal = None
            self._cached_path = []
        return True

    def update(
        self,
        delta_time: float,
        game_map: GameMap,
        player_pos: GridCoord,
        resources: ResourceManager,
    ) -> bool:
        """
        Update predator state transitions, pathfinding movement, and attacks.

        Returns True if the predator dealt hull damage during this update.
        """
        self.last_attack_hit = False
        if self._attack_cooldown > 0.0:
            self._attack_cooldown = max(0.0, self._attack_cooldown - delta_time)
        if self._spawn_grace_remaining > 0.0:
            self._spawn_grace_remaining = max(
                0.0, self._spawn_grace_remaining - delta_time
            )

        dist = self._euclidean_distance(self.position, player_pos)

        # State transitions
        if dist <= self.detection_range:
            self.state = "CHASE"
        elif self.state == "CHASE" and dist > self.lose_interest_range:
            self.state = "RETURN"

        # Fair close-range attack
        if (
            self._spawn_grace_remaining <= 0.0
            and dist <= self.attack_range
            and self._attack_cooldown <= 0.0
        ):
            resources.damage_hull(self.attack_damage, "PREDATOR")
            self._attack_cooldown = self.attack_cooldown
            self.last_attack_hit = True

        # Timed grid movement
        step_interval = (
            self.chase_step_interval
            if self.state == "CHASE"
            else self.patrol_step_interval
        )
        self._step_timer += delta_time
        if self._step_timer >= step_interval:
            self._step_timer -= step_interval

            if self.state == "CHASE":
                self._step_toward(game_map, player_pos)
            elif self.state == "RETURN":
                home_wp = self.patrol_waypoints[self._waypoint_index]
                if self.position == home_wp:
                    self.state = "PATROL"
                else:
                    self._step_toward(game_map, home_wp)
            else:
                target_wp = self.patrol_waypoints[self._waypoint_index]
                if self.position == target_wp:
                    self._waypoint_index = (self._waypoint_index + 1) % len(
                        self.patrol_waypoints
                    )
                    target_wp = self.patrol_waypoints[self._waypoint_index]
                self._step_toward(game_map, target_wp)

        # Smooth visual interpolation
        lerp_factor = min(1.0, self.VISUAL_LERP_SPEED * delta_time)
        self.visual_col += (self.col - self.visual_col) * lerp_factor
        self.visual_row += (self.row - self.visual_row) * lerp_factor
        return self.last_attack_hit

    def get_threat_status(self, player_pos: GridCoord) -> tuple[str, bool]:
        """Return (status_label, is_danger) for the Gameplay Threat Monitor HUD."""
        dist = self._euclidean_distance(self.position, player_pos)
        if self.last_attack_hit:
            return f"ALERT: PREDATOR ATTACKING ({dist:.1f}m)", True
        if self.state == "CHASE":
            return f"ALERT: PREDATOR CHASING ({dist:.1f}m)", True
        if dist <= self.lose_interest_range:
            return f"CAUTION: CONTACT DETECTED ({dist:.1f}m)", True
        if self.state == "RETURN":
            return "RETURNING TO PATROL", False
        return "PATROL SECTOR CLEAR", False


def aggregate_threat_status(
    predators: list[Predator],
    player_pos: GridCoord,
    *,
    attack_flash: bool = False,
) -> tuple[str, str, str, bool, float | None]:
    """
    Aggregate threat severity across all active predators.

    Returns (tier, detail_label, hud_status_text, is_danger, closest_distance)
    with tiers ordered: ATTACKING > CHASING > DETECTED > RETURNING > CLEAR.
    """
    if not predators:
        return ("CLEAR", "NO HOSTILES", "PATROL SECTOR CLEAR", False, None)

    def _priority(pred: Predator) -> tuple[int, float]:
        dist = pred._euclidean_distance(pred.position, player_pos)
        lose_range = getattr(pred, "lose_interest_range", pred.LOSE_INTEREST_RANGE)
        if pred.last_attack_hit:
            rank = 4
        elif pred.state == "CHASE":
            rank = 3
        elif dist <= lose_range:
            rank = 2
        elif pred.state == "RETURN":
            rank = 1
        else:
            rank = 0
        return (rank, -dist)

    best = max(predators, key=_priority)
    dist = best._euclidean_distance(best.position, player_pos)
    lose_range = getattr(best, "lose_interest_range", best.LOSE_INTEREST_RANGE)
    hud_text, hud_danger = best.get_threat_status(player_pos)

    if best.last_attack_hit or attack_flash:
        return ("ATTACKING", f"HULL IMPACT ({dist:.1f}m)", hud_text, True, dist)
    if best.state == "CHASE":
        return ("CHASING", f"HOSTILE PURSUIT ({dist:.1f}m)", hud_text, True, dist)
    if dist <= lose_range:
        return ("DETECTED", f"CONTACT ({dist:.1f}m)", hud_text, True, dist)
    if best.state == "RETURN":
        return ("RETURNING", "RETURNING TO PATROL", hud_text, hud_danger, dist)
    return ("CLEAR", "PATROL CLEAR", hud_text, hud_danger, dist)
