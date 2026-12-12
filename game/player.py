"""
Player submarine module for TITAN: Deep Dive.

Manages submarine grid position, directional facing, smooth visual
interpolation, wall collision, hazard damage cooldowns, and interactions.
"""

import pygame

from game.map import GameMap, GridCoord
from game.missions import MissionManager
from game.resources import ResourceManager


class PlayerSubmarine:
    """Player-controlled experimental submarine navigating the underwater grid."""

    STEP_REPEAT_INTERVAL = 0.15
    VISUAL_LERP_SPEED = 16.0
    HAZARD_DAMAGE_COOLDOWN = 1.1

    _KEY_DIRECTIONS: dict[int, GridCoord] = {
        pygame.K_w: (0, -1),
        pygame.K_UP: (0, -1),
        pygame.K_s: (0, 1),
        pygame.K_DOWN: (0, 1),
        pygame.K_a: (-1, 0),
        pygame.K_LEFT: (-1, 0),
        pygame.K_d: (1, 0),
        pygame.K_RIGHT: (1, 0),
    }

    def __init__(self, start_pos: GridCoord) -> None:
        """Place the submarine at start_pos facing right."""
        self.col: int = start_pos[0]
        self.row: int = start_pos[1]
        self.visual_col: float = float(self.col)
        self.visual_row: float = float(self.row)
        self.facing: GridCoord = (1, 0)

        self._move_cooldown: float = 0.0
        self._hazard_cooldown: float = 0.0
        self.last_collision_blocked: bool = False

    @property
    def position(self) -> GridCoord:
        """Return current integer grid coordinate (col, row)."""
        return (self.col, self.row)

    def reset(self, start_pos: GridCoord) -> None:
        """Reset submarine position, orientation, and cooldowns."""
        self.col, self.row = start_pos
        self.visual_col = float(self.col)
        self.visual_row = float(self.row)
        self.facing = (1, 0)
        self._move_cooldown = 0.0
        self._hazard_cooldown = 0.0
        self.last_collision_blocked = False

    def move(
        self,
        dx: int,
        dy: int,
        game_map: GameMap,
        resources: ResourceManager,
    ) -> bool:
        """
        Attempt a single-cell four-directional movement by (dx, dy).

        Updates submarine facing, blocks movement into rock/out-of-bounds
        cells, reveals surrounding cells, and applies hazard damage if entered.
        """
        if (
            isinstance(dx, bool)
            or isinstance(dy, bool)
            or not isinstance(dx, int)
            or not isinstance(dy, int)
            or abs(dx) + abs(dy) != 1
        ):
            return False

        self.facing = (dx, dy)
        target_col = self.col + dx
        target_row = self.row + dy

        if not game_map.is_walkable(target_col, target_row):
            self.last_collision_blocked = True
            return False

        self.last_collision_blocked = False
        self.col = target_col
        self.row = target_row
        game_map.reveal_radius((self.col, self.row), radius=2)

        if game_map.is_hazard(self.col, self.row) and self._hazard_cooldown <= 0.0:
            resources.damage_hull(ResourceManager.HAZARD_DAMAGE, "HAZARD")
            self._hazard_cooldown = self.HAZARD_DAMAGE_COOLDOWN

        return True

    def handle_keydown(
        self,
        key: int,
        game_map: GameMap,
        resources: ResourceManager,
        missions: MissionManager,
    ) -> str | None:
        """
        Handle single-press movement or interaction keys.

        Returns an event tag ('moved', 'blocked', 'interacted') when handled.
        """
        if key in self._KEY_DIRECTIONS:
            dx, dy = self._KEY_DIRECTIONS[key]
            moved = self.move(dx, dy, game_map, resources)
            self._move_cooldown = self.STEP_REPEAT_INTERVAL
            return "moved" if moved else "blocked"

        if key == pygame.K_e:
            if missions.interact_near(self.position):
                return "interacted"

        return None

    def update(
        self,
        delta_time: float,
        game_map: GameMap,
        resources: ResourceManager,
        pressed_keys=None,
    ) -> None:
        """Handle held-key step pacing, hazard tick cooldown, and visual lerp."""
        if self._move_cooldown > 0.0:
            self._move_cooldown = max(0.0, self._move_cooldown - delta_time)
        if self._hazard_cooldown > 0.0:
            self._hazard_cooldown = max(0.0, self._hazard_cooldown - delta_time)

        # Controlled held-key movement without frame-rate spam
        if pressed_keys is not None and self._move_cooldown <= 0.0:
            for key, (dx, dy) in self._KEY_DIRECTIONS.items():
                if pressed_keys[key]:
                    self.move(dx, dy, game_map, resources)
                    self._move_cooldown = self.STEP_REPEAT_INTERVAL
                    break

        # Standing inside an active thermal hazard periodically damages hull
        if game_map.is_hazard(self.col, self.row) and self._hazard_cooldown <= 0.0:
            resources.damage_hull(ResourceManager.HAZARD_DAMAGE, "HAZARD")
            self._hazard_cooldown = self.HAZARD_DAMAGE_COOLDOWN

        # Smooth visual interpolation between grid cells
        lerp_factor = min(1.0, self.VISUAL_LERP_SPEED * delta_time)
        self.visual_col += (self.col - self.visual_col) * lerp_factor
        self.visual_row += (self.row - self.visual_row) * lerp_factor
