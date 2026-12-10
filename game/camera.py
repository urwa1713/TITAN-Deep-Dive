"""
Third-person 2.5D camera and perspective projection for TITAN: Deep Dive.

Positions the camera behind the submarine looking forward into the underwater
trench, smoothly interpolating position and bank angle while converting
logical (col, row) world coordinates into perspective screen coordinates.
"""

import math
import pygame


class ThirdPersonCamera:
    """Smooth third-person camera with world-to-screen perspective projection."""

    FOLLOW_DISTANCE = 2.45
    CAMERA_HEIGHT = 1.62
    SUB_HEIGHT = 0.56
    BASE_FOV_X = 560.0
    BASE_FOV_Y = 640.0
    NEAR_PLANE = 0.72
    FAR_PLANE = 18.5
    POSITION_LERP_SPEED = 6.5
    YAW_LERP_SPEED = 5.0
    MAX_BANK_YAW = 0.14  # Gentle comfortable horizontal bank angle (~8 deg)

    def __init__(
        self,
        viewport_rect: pygame.Rect,
        world_cols: int,
        world_rows: int,
    ) -> None:
        """Initialize camera bounds, focal parameters, and starting pose."""
        self.world_cols = world_cols
        self.world_rows = world_rows
        self.viewport_rect = viewport_rect
        self.horizon_y = 0
        self.fov_x = self.BASE_FOV_X
        self.fov_y = self.BASE_FOV_Y
        self.resize(viewport_rect)

        self.x: float = world_cols * 0.5
        self.y: float = self.CAMERA_HEIGHT
        self.z: float = world_rows * 0.5 + self.FOLLOW_DISTANCE
        self.yaw: float = 0.0

    def resize(self, viewport_rect: pygame.Rect) -> None:
        """Adapt horizon and square-aspect focal lengths to current viewport size."""
        self.viewport_rect = viewport_rect
        self.horizon_y = self.viewport_rect.y + max(
            84, int(self.viewport_rect.height * 0.20)
        )
        # Keep perspective proportions locked to viewport height so wider displays
        # reveal more ocean terrain horizontally instead of stretching geometry.
        height_scale = max(0.65, self.viewport_rect.height / 680.0)
        self.fov_x = self.BASE_FOV_X * height_scale
        self.fov_y = self.BASE_FOV_Y * height_scale

    def set_world_bounds(self, world_cols: int, world_rows: int) -> None:
        """Update logical grid dimensions dynamically when a map is loaded or resized."""
        self.world_cols = max(2, int(world_cols))
        self.world_rows = max(2, int(world_rows))
        self.x, self.z = self._clamp_target(self.x, self.z)

    def reset(self, player_col: float, player_row: float) -> None:
        """Snap the camera cleanly behind the starting submarine position."""
        wx, _, wz = self.grid_to_world(player_col, player_row)
        self.x, self.z = self._clamp_target(wx, wz + self.FOLLOW_DISTANCE)
        self.y = self.CAMERA_HEIGHT
        self.yaw = 0.0

    def _clamp_target(self, target_x: float, target_z: float) -> tuple[float, float]:
        """Keep camera coordinates within safe world bounds."""
        min_x = 1.0
        max_x = max(min_x, float(self.world_cols) - 1.0)
        min_z = 2.2
        max_z = float(self.world_rows) + self.FOLLOW_DISTANCE
        return (
            max(min_x, min(max_x, target_x)),
            max(min_z, min(max_z, target_z)),
        )

    def update(
        self,
        delta_time: float,
        player_visual_col: float,
        player_visual_row: float,
        player_facing: tuple[int, int],
    ) -> None:
        """Smoothly follow the submarine's logical visual position and heading."""
        wx, _, wz = self.grid_to_world(player_visual_col, player_visual_row)
        fx, fy = player_facing

        # Slight forward look-ahead and gentle horizontal bank when steering left/right
        lead_x = fx * 0.35
        lead_z = fy * 0.20
        target_x, target_z = self._clamp_target(
            wx + lead_x, wz + self.FOLLOW_DISTANCE + lead_z
        )
        target_yaw = fx * self.MAX_BANK_YAW

        pos_t = min(1.0, self.POSITION_LERP_SPEED * delta_time)
        yaw_t = min(1.0, self.YAW_LERP_SPEED * delta_time)

        self.x += (target_x - self.x) * pos_t
        self.z += (target_z - self.z) * pos_t
        self.yaw += (target_yaw - self.yaw) * yaw_t

    @staticmethod
    def grid_to_world(
        col: float, row: float, height: float = 0.0
    ) -> tuple[float, float, float]:
        """Convert logical grid (col, row) into continuous 2.5D world (x, y, z)."""
        return (float(col) + 0.5, float(height), float(row) + 0.5)

    def get_depth_scale(self, depth: float) -> float:
        """Return perspective scale factor for a positive forward depth."""
        return self.FOLLOW_DISTANCE / max(self.NEAR_PLANE, depth)

    def world_to_screen(
        self, wx: float, wy: float, wz: float
    ) -> tuple[int, int, float, float] | None:
        """
        Project world point (wx, wy, wz) to (screen_x, screen_y, scale, depth).

        Returns None when behind the near plane or beyond the far clip plane.
        """
        rel_x = wx - self.x
        rel_z = self.z - wz  # Positive when ahead of camera (smaller world row)

        cos_y = math.cos(self.yaw)
        sin_y = math.sin(self.yaw)
        cam_space_x = rel_x * cos_y - rel_z * sin_y
        depth = rel_x * sin_y + rel_z * cos_y

        if depth <= self.NEAR_PLANE or depth > self.FAR_PLANE:
            return None

        scale = self.get_depth_scale(depth)
        vp_cx = self.viewport_rect.x + self.viewport_rect.width * 0.5
        sx = vp_cx + (cam_space_x / depth) * self.fov_x
        sy = self.horizon_y + ((self.y - wy) / depth) * self.fov_y
        return (int(round(sx)), int(round(sy)), scale, depth)

    def is_visible(
        self, wx: float, wy: float, wz: float, margin: float = 160.0
    ) -> bool:
        """Return True if projected world coordinate falls near/inside viewport."""
        projected = self.world_to_screen(wx, wy, wz)
        if projected is None:
            return False
        sx, sy, _, _ = projected
        return self.viewport_rect.inflate(int(margin * 2), int(margin * 2)).collidepoint(
            sx, sy
        )
