"""
2.5D underwater environment and live artwork parallax layers for TITAN: Deep Dive.

Loads and caches layered underwater visual assets from assets/images/gameplay/,
scales them proportionally on resize, and renders animated parallax canyons,
submerged research beacon glow, coral reef edges, swaying light beams, seabed
depth shelves, and ambient rising ocean particles at 60 FPS.
"""

import math
import os
import random
import pygame

from game.camera import ThirdPersonCamera
from utils.helpers import get_project_root


class UnderwaterEnvironment:
    """Renders multi-layered live underwater depth, imported artwork, and particles."""

    FOG_COLOR = (12, 44, 60)

    def __init__(self, viewport_rect: pygame.Rect) -> None:
        """Load source gameplay artwork layers once and bake viewport-sized caches."""
        self.viewport_rect = viewport_rect
        self.horizon_offset = max(84, int(viewport_rect.height * 0.20))
        self._anim_time = 0.0

        self._raw_canyon: pygame.Surface | None = None
        self._raw_seabed: pygame.Surface | None = None
        self._raw_reef_left: pygame.Surface | None = None
        self._raw_reef_right: pygame.Surface | None = None
        self._raw_spire: pygame.Surface | None = None
        self._raw_biolum: pygame.Surface | None = None
        self._load_gameplay_artwork()

        self._sky_ocean_backdrop: pygame.Surface | None = None
        self._wide_backdrop: pygame.Surface | None = None
        self._scaled_canyon: pygame.Surface | None = None
        self._scaled_seabed: pygame.Surface | None = None
        self._horizon_fog_band: pygame.Surface | None = None
        self._scaled_reef_left: pygame.Surface | None = None
        self._scaled_reef_right: pygame.Surface | None = None
        self._scaled_spire: pygame.Surface | None = None
        self._scaled_biolum: pygame.Surface | None = None
        self._biolum_near: pygame.Surface | None = None
        self._biolum_far: pygame.Surface | None = None
        self._beacon_halo: pygame.Surface | None = None
        self._light_beam_surface: pygame.Surface | None = None
        self._caustic_surface: pygame.Surface | None = None

        self._particle_sprites: dict[tuple[int, int], pygame.Surface] = {}
        self._distant_fish: list[list[float]] = []
        self._particles: list[list[float]] = []
        self._init_ambient_life()

        self._world_dims: tuple[int, int] = (22, 17)
        self._seabed_bio: list[tuple[float, float]] = []
        self._biolum_anchors: list[tuple[float, float, bool]] = []
        self.sync_world_bounds(*self._world_dims)

        self.resize(viewport_rect)

    def sync_world_bounds(self, world_cols: int, world_rows: int) -> None:
        """Regenerate world-anchored seabed flora/bio scatter for any map dimensions."""
        cols = max(4, int(world_cols))
        rows = max(4, int(world_rows))
        if (cols, rows) == self._world_dims and self._seabed_bio:
            return
        self._world_dims = (cols, rows)
        self._seabed_bio = [
            (col + 0.35, row + 0.65)
            for col in range(2, cols - 1, 3)
            for row in range(2, rows - 1, 3)
            if (col + row) % 2 == 0
        ]
        self._biolum_anchors = [
            (col + 0.5, row + 0.5, (col + row) % 2 == 0)
            for col in range(5, cols - 3, 10)
            for row in range(5, rows - 3, 9)
        ]

    def _load_optional_layer(self, *parts: str) -> pygame.Surface | None:
        """Load a pre-prepared RGBA artwork layer from assets/images/gameplay/."""
        path = os.path.join(get_project_root(), "assets", "images", "gameplay", *parts)
        if not os.path.isfile(path):
            return None
        try:
            surf = pygame.image.load(path)
            if pygame.display.get_surface() is not None:
                surf = surf.convert_alpha()
            return surf
        except pygame.error:
            return None

    def _load_gameplay_artwork(self) -> None:
        """Load organized visual reference layers once into memory."""
        self._raw_canyon = self._load_optional_layer(
            "background", "trench_canyon_layer.png"
        )
        self._raw_seabed = self._load_optional_layer(
            "background", "seabed_terrain_layer.png"
        )
        self._raw_reef_left = self._load_optional_layer(
            "environment", "reef_wall_left.png"
        )
        self._raw_reef_right = self._load_optional_layer(
            "environment", "reef_wall_right.png"
        )
        self._raw_spire = self._load_optional_layer(
            "research", "submerged_spire_beacon.png"
        )
        self._raw_biolum = self._load_optional_layer(
            "environment", "seabed_biolum_cluster.png"
        )

    def _init_ambient_life(self) -> None:
        """Populate distant fish silhouettes and underwater drifting motes/bubbles."""
        rng = random.Random(77)
        w = max(800, self.viewport_rect.width)
        h = max(500, self.viewport_rect.height)
        self._distant_fish = [
            [
                rng.uniform(0.05, 0.95),
                rng.uniform(0.09, 0.28),
                rng.uniform(0.008, 0.016),
                float(rng.choice((-1, 1))),
                rng.uniform(0.0, math.tau),
            ]
            for _ in range(7)
        ]
        self._particles = [
            [
                rng.uniform(12.0, w - 12.0),
                rng.uniform(12.0, h - 12.0),
                rng.choice((1, 2, 2, 3)),
                rng.uniform(14.0, 32.0),
                rng.choice((32, 46, 62, 78)),
                rng.uniform(0.0, math.tau),
            ]
            for _ in range(38)
        ]

    @staticmethod
    def _lerp_rgb(
        c1: tuple[int, int, int], c2: tuple[int, int, int], t: float
    ) -> tuple[int, int, int]:
        """Linearly interpolate between two RGB colours."""
        clamped = max(0.0, min(1.0, t))
        return (
            int(c1[0] + (c2[0] - c1[0]) * clamped),
            int(c1[1] + (c2[1] - c1[1]) * clamped),
            int(c1[2] + (c2[2] - c1[2]) * clamped),
        )

    @classmethod
    def apply_distance_fog(
        cls, color: tuple[int, int, int], depth: float, far_plane: float = 18.5
    ) -> tuple[int, int, int]:
        """Fade an RGB colour smoothly into underwater distance fog."""
        fog_factor = max(0.0, min(0.84, (depth - 3.2) / max(1.0, far_plane - 3.2)))
        return cls._lerp_rgb(color, cls.FOG_COLOR, fog_factor)

    @staticmethod
    def _scale_aspect_by_height(
        src: pygame.Surface | None, target_h: int, alpha_scale: float = 1.0
    ) -> pygame.Surface | None:
        """Proportionally scale surface to target_h without stretching."""
        if src is None or target_h <= 0:
            return None
        sw, sh = src.get_size()
        scale = target_h / max(1, sh)
        tw = max(1, int(round(sw * scale)))
        scaled = pygame.transform.smoothscale(src, (tw, target_h))
        if alpha_scale < 0.99:
            scaled.set_alpha(int(255 * alpha_scale))
        return scaled

    def resize(self, viewport_rect: pygame.Rect) -> None:
        """Re-bake cached backdrop and artwork parallax surfaces for new viewport."""
        self.viewport_rect = viewport_rect
        self.horizon_offset = max(84, int(viewport_rect.height * 0.20))

        self._sky_ocean_backdrop = self._build_ocean_backdrop()

        w, h = viewport_rect.width, viewport_rect.height

        # Far canyon horizon layer spans full width + horizontal parallax headroom
        if self._raw_canyon is not None:
            cw, ch = self._raw_canyon.get_size()
            need_w = max(w + 300, int(h * 0.56 * (cw / max(1, ch))))
            need_h = max(210, int(need_w * (ch / max(1, cw))))
            self._scaled_canyon = pygame.transform.smoothscale(
                self._raw_canyon, (need_w, need_h)
            )

        # Textured seabed terrain covering lower 72% of ocean scene cleanly
        if self._raw_seabed is not None:
            sb_w = max(w + 340, int(w * 1.25))
            sb_h = max(260, int(h * 0.72))
            self._scaled_seabed = pygame.transform.smoothscale(
                self._raw_seabed, (sb_w, sb_h)
            )

        # Soft misty horizon veil dissolving canyon cliffs seamlessly into seabed
        fog_h = max(90, int(h * 0.22))
        fog_band = pygame.Surface((w, fog_h), pygame.SRCALPHA)
        for fy in range(fog_h):
            t = 1.0 - abs((fy / max(1, fog_h - 1)) * 2.0 - 1.0)
            alpha = int(115 * (t ** 1.3))
            pygame.draw.line(fog_band, (*self.FOG_COLOR, alpha), (0, fy), (w, fy))
        self._horizon_fog_band = fog_band

        reef_h = max(360, int(h * 0.94))
        self._scaled_reef_left = self._scale_aspect_by_height(self._raw_reef_left, reef_h)
        self._scaled_reef_right = self._scale_aspect_by_height(self._raw_reef_right, reef_h)

        spire_h = max(170, int(h * 0.45))
        self._scaled_spire = self._scale_aspect_by_height(self._raw_spire, spire_h)

        bio_h = max(60, int(h * 0.14))
        self._scaled_biolum = self._scale_aspect_by_height(self._raw_biolum, bio_h)
        if self._scaled_biolum is not None:
            bw, bh = self._scaled_biolum.get_size()
            self._biolum_near = pygame.transform.smoothscale(
                self._scaled_biolum, (max(48, int(bw * 0.78)), max(24, int(bh * 0.78)))
            )
            self._biolum_far = pygame.transform.smoothscale(
                self._scaled_biolum, (max(36, int(bw * 0.52)), max(18, int(bh * 0.52)))
            )

        halo = pygame.Surface((48, 48), pygame.SRCALPHA)
        pygame.draw.circle(halo, (104, 183, 167, 46), (24, 24), 22)
        pygame.draw.circle(halo, (183, 210, 203, 95), (24, 24), 8)
        self._beacon_halo = halo.convert_alpha() if pygame.display.get_surface() else halo

        # Cached translucent light beam surface moved smoothly with time
        beam_w = max(300, int(w * 0.56))
        beam_h = max(220, int(h * 0.55))
        beams = pygame.Surface((beam_w, beam_h), pygame.SRCALPHA)
        cx = beam_w // 2
        pygame.draw.polygon(
            beams,
            (116, 212, 224, 18),
            [(cx - 65, 0), (cx + 65, 0), (cx + beam_w // 3, beam_h), (cx - beam_w // 3, beam_h)],
        )
        pygame.draw.polygon(
            beams,
            (92, 192, 212, 12),
            [(cx - 175, 0), (cx - 45, 0), (cx + 35, beam_h), (cx - beam_w // 2, beam_h)],
        )
        self._light_beam_surface = (
            beams.convert_alpha() if pygame.display.get_surface() is not None else beams
        )
        caustics = pygame.Surface((w, h), pygame.SRCALPHA)
        caustic_alpha = 22 if self._world_dims == (22, 17) else 30
        for i in range(11):
            cx = int((i + 0.5) * w / 11)
            pygame.draw.arc(
                caustics,
                (116, 212, 224, caustic_alpha),
                pygame.Rect(cx - 90, int(h * 0.05), 180, int(h * 0.42)),
                math.radians(18),
                math.radians(162),
                2,
            )
        self._caustic_surface = (
            caustics.convert_alpha()
            if pygame.display.get_surface() is not None
            else caustics
        )
        if pygame.display.get_surface() is not None:
            for attr in (
                "_sky_ocean_backdrop",
                "_scaled_canyon",
                "_scaled_seabed",
                "_horizon_fog_band",
                "_scaled_reef_left",
                "_scaled_reef_right",
                "_scaled_spire",
                "_biolum_near",
                "_biolum_far",
            ):
                s = getattr(self, attr)
                if s is not None:
                    setattr(
                        self,
                        attr,
                        s.convert() if attr == "_sky_ocean_backdrop" else s.convert_alpha(),
                    )

        # Pre-composite opaque wide parallax canvas (gradient + canyon + seabed + horizon mist)
        # so per-frame draw needs ONE fast native-RGB subsurface blit instead of 4 full-screen alpha blends.
        pan_pad = 280
        wide_w = w + pan_pad * 2
        wide = pygame.Surface((wide_w, h))
        if self._sky_ocean_backdrop is not None:
            for tile_x in range(0, wide_w, w):
                wide.blit(self._sky_ocean_backdrop, (tile_x, 0))
        if self._scaled_canyon is not None:
            wide.blit(self._scaled_canyon, ((wide_w - self._scaled_canyon.get_width()) // 2, 0))
        if self._scaled_seabed is not None:
            sbh = self._scaled_seabed.get_height()
            sb_y = max(self.horizon_offset - 56, h - sbh + 18)
            wide.blit(self._scaled_seabed, ((wide_w - self._scaled_seabed.get_width()) // 2, sb_y))
        if self._horizon_fog_band is not None:
            fog_y = max(0, self.horizon_offset - self._horizon_fog_band.get_height() // 2)
            for tile_x in range(0, wide_w, w):
                wide.blit(self._horizon_fog_band, (tile_x, fog_y))
        self._wide_backdrop = wide.convert() if pygame.display.get_surface() is not None else wide

    def _build_ocean_backdrop(self) -> pygame.Surface:
        """Build vertical deep ocean gradient from sunlit upper water to abyssal seabed."""
        w, h = self.viewport_rect.width, self.viewport_rect.height
        surf = pygame.Surface((w, h))

        if self._world_dims == (40, 28):
            top_col = (13, 52, 74)
            horizon_col = (20, 66, 78)
            mid_floor_col = (28, 42, 48)
            near_floor_col = (10, 16, 20)
        elif self._world_dims == (30, 22):
            top_col = (8, 48, 82)
            horizon_col = (12, 62, 94)
            mid_floor_col = (7, 27, 45)
            near_floor_col = (3, 11, 22)
        else:
            top_col = (16, 68, 94)
            horizon_col = (24, 88, 114)
            mid_floor_col = (10, 34, 48)
            near_floor_col = (5, 16, 24)

        hy = self.horizon_offset
        for y in range(h):
            if y <= hy:
                t = y / max(1, hy)
                col = self._lerp_rgb(top_col, horizon_col, t)
            else:
                t = (y - hy) / max(1, h - hy - 1)
                if t < 0.36:
                    col = self._lerp_rgb(horizon_col, mid_floor_col, t / 0.36)
                else:
                    col = self._lerp_rgb(mid_floor_col, near_floor_col, (t - 0.36) / 0.64)
            pygame.draw.line(surf, col, (0, y), (w, y))

        return surf

    def _get_particle_sprite(self, radius: int, alpha: int) -> pygame.Surface:
        """Return a cached translucent bubble/particle surface."""
        key = (radius, alpha)
        if key not in self._particle_sprites:
            d = radius * 2 + 2
            sprite = pygame.Surface((d, d), pygame.SRCALPHA)
            pygame.draw.circle(
                sprite, (183, 210, 203, alpha), (radius + 1, radius + 1), radius
            )
            self._particle_sprites[key] = sprite
        return self._particle_sprites[key]

    def update(self, delta_time: float) -> None:
        """Advance ambient distant fish, swaying rays, and rising particles."""
        self._anim_time += delta_time
        w = max(1, self.viewport_rect.width)
        h = max(1, self.viewport_rect.height)

        for fish in self._distant_fish:
            fish[0] += fish[2] * fish[3] * delta_time
            fish[4] += delta_time * 1.5
            if fish[3] > 0 and fish[0] > 1.06:
                fish[0] = -0.06
            elif fish[3] < 0 and fish[0] < -0.06:
                fish[0] = 1.06

        for p in self._particles:
            p[1] -= p[3] * delta_time
            p[5] += delta_time * 1.3
            if p[1] < -8:
                p[1] = h + 6.0
                p[0] = (p[0] + 53.0) % w

    def draw_background_and_seabed(
        self, surface: pygame.Surface, camera: ThirdPersonCamera
    ) -> None:
        """Render parallax artwork canyon, submerged research tower, beams, and seabed."""
        vx, vy = self.viewport_rect.x, self.viewport_rect.y
        vw, vh = self.viewport_rect.width, self.viewport_rect.height

        if (camera.world_cols, camera.world_rows) != self._world_dims:
            self.sync_world_bounds(camera.world_cols, camera.world_rows)

        # Horizontal & depth-driven parallax offsets tied to camera, safely clamped for any map size
        norm_cam_x = camera.x - camera.world_cols * 0.5
        norm_cam_z = camera.z - camera.world_rows * 0.5
        raw_far_x = int(-norm_cam_x * 11.0 - camera.yaw * 90.0)
        raw_mid_x = int(-norm_cam_x * 22.0 - camera.yaw * 135.0)
        depth_shift_y = max(-24, min(24, int(-norm_cam_z * 2.4)))

        # 1. Single fast opaque wide ocean+canyon+seabed blit scrolled cleanly with camera X
        far_shift_x = max(-260, min(260, raw_far_x))
        if self._wide_backdrop is not None:
            src_x = 280 - far_shift_x
            surface.blit(self._wide_backdrop, (vx, vy), area=pygame.Rect(src_x, 0, vw, vh))
        elif self._sky_ocean_backdrop is not None:
            surface.blit(self._sky_ocean_backdrop, (vx, vy))

        mid_shift_x = max(-110, min(110, raw_mid_x))

        if self._caustic_surface is not None:
            caustic_sway = int(math.sin(self._anim_time * 0.32) * 14)
            surface.blit(
                self._caustic_surface,
                (vx + caustic_sway, vy),
                special_flags=pygame.BLEND_RGBA_ADD,
            )

        # 2. Submerged Research Beacon Tower Silhouette (independent parallax depth)
        if self._scaled_spire is not None:
            sw, sh = self._scaled_spire.get_size()
            sx = vx + vw // 2 - sw // 2 + int(far_shift_x * 1.15) + int(vw * 0.03)
            sy = vy + max(4, self.horizon_offset - int(sh * 0.68) + depth_shift_y // 2)
            surface.blit(self._scaled_spire, (sx, sy))
            if self._beacon_halo is not None:
                pulse = 0.5 + 0.5 * math.sin(self._anim_time * 2.3)
                self._beacon_halo.set_alpha(int(95 + pulse * 135))
                surface.blit(
                    self._beacon_halo,
                    (sx + sw // 2 - 24, sy + int(sh * 0.56) - 24),
                )

        # 3. Animated Upper Sunbeams gently swaying across water column
        if self._light_beam_surface is not None:
            sway_x = int(math.sin(self._anim_time * 0.45) * 26.0)
            bx = vx + vw // 2 - self._light_beam_surface.get_width() // 2 + sway_x + far_shift_x // 2
            surface.blit(self._light_beam_surface, (bx, vy))

        # 4. Outer Coral Reef Flank Cliffs (imported from abyssal_reef_ref.jpg)
        reef_y = vy + max(0, int(vh * 0.04))
        if self._scaled_reef_left is not None:
            lx = vx + max(-110, min(0, -36 + mid_shift_x))
            surface.blit(self._scaled_reef_left, (lx, reef_y))
        if self._scaled_reef_right is not None:
            rw = self._scaled_reef_right.get_width()
            rx = vx + vw - rw + min(110, max(0, 36 + mid_shift_x))
            surface.blit(self._scaled_reef_right, (rx, reef_y))

        # 5. Distant Fish Silhouettes drifting through canyon channel
        for fx_norm, fy_norm, _, fdir, phase in self._distant_fish:
            fx = int(vx + fx_norm * vw + far_shift_x * 0.35)
            fy = int(vy + fy_norm * vh + math.sin(phase) * 4.0)
            pts = [
                (fx + int(fdir * 9), fy),
                (fx, fy - 3),
                (fx - int(fdir * 9), fy),
                (fx, fy + 3),
            ]
            pygame.draw.polygon(surface, (14, 48, 66), pts)

        # 6. Pre-cached Bioluminescent Flora Clusters + subtle glowing floor specks (frustum culled)
        min_z = camera.z - camera.FAR_PLANE - 1.5
        max_z = camera.z
        min_x = camera.x - 24.0
        max_x = camera.x + 24.0

        if self._biolum_near is not None and self._biolum_far is not None:
            for anchor_col, anchor_row, use_near in self._biolum_anchors:
                if not (min_x <= anchor_col <= max_x and min_z <= anchor_row <= max_z):
                    continue
                sprite = self._biolum_near if use_near else self._biolum_far
                proj = camera.world_to_screen(anchor_col, 0.0, anchor_row)
                if proj is None:
                    continue
                px, py, _, _ = proj
                if self.viewport_rect.inflate(180, 120).collidepoint(px, py):
                    sw, sh = sprite.get_size()
                    surface.blit(sprite, (px - sw // 2, py - sh + 10))

        for bx, bz in self._seabed_bio:
            if not (min_x <= bx <= max_x and min_z <= bz <= max_z):
                continue
            proj = camera.world_to_screen(bx, 0.02, bz)
            if proj is None:
                continue
            sx, sy, scale, depth = proj
            if not self.viewport_rect.collidepoint(sx, sy):
                continue
            pulse = 0.5 + 0.5 * math.sin(self._anim_time * 2.2 + bx + bz)
            r = max(2, int(4.5 * scale))
            col = self.apply_distance_fog(
                (int(64 + 40 * pulse), int(146 + 38 * pulse), int(140 + 28 * pulse)),
                depth,
                camera.FAR_PLANE,
            )
            pygame.draw.circle(surface, col, (sx, sy), r)

    def draw_foreground_particles(
        self, surface: pygame.Surface, camera: ThirdPersonCamera
    ) -> None:
        """Render subtle drifting underwater bubbles and foreground motes."""
        vx, vy = self.viewport_rect.x, self.viewport_rect.y
        vw, vh = max(1, self.viewport_rect.width), max(1, self.viewport_rect.height)
        parallax_x = -(camera.x - camera.world_cols * 0.5) * 24.0
        for p in self._particles:
            sx = int((p[0] + math.sin(p[5]) * 6.0 + parallax_x) % vw)
            sy = int(p[1] % vh)
            sprite = self._get_particle_sprite(int(p[2]), int(p[4]))
            surface.blit(sprite, (vx + sx, vy + sy))
