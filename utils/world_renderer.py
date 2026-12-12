"""
2.5D world and third-person submarine renderer for TITAN: Deep Dive.

Transforms the authoritative logical GameMap and entity positions into a
depth-sorted, perspective-projected underwater scene viewed from behind the
player's submarine, using pre-rendered textured rock monoliths, seabed flora,
rear-view TITAN submarine artwork, and animated predator sprites at 60 FPS.
"""

import math
import os
import pygame

import settings
from game.camera import ThirdPersonCamera
from game.map import (
    CELL_DATA,
    CELL_EXTRACTION,
    CELL_HAZARD,
    CELL_RESEARCHER,
    CELL_ROCK,
    GameMap,
)
from screens.integrations import GameplaySnapshot
from utils.environment_effects import UnderwaterEnvironment
from utils.helpers import get_project_root


def is_predator_visible(
    pred,
    game_map: GameMap | None,
    player_pos: tuple[int, int] | None,
) -> bool:
    """Return True when a predator is discovered by exploration, sonar, or proximity."""
    if game_map is None:
        return False
    px, py = pred.position
    if game_map.is_explored(px, py):
        return True
    if game_map.sonar_highlighted.get((px, py), 0.0) > 0.0:
        return True
    if player_pos is not None:
        dist = ((px - player_pos[0]) ** 2 + (py - player_pos[1]) ** 2) ** 0.5
        vis_range = getattr(pred, "lose_interest_range", pred.LOSE_INTEREST_RANGE)
        if dist <= vis_range:
            return True
    return False


class WorldRenderer25D:
    """Renders the 2.5D perspective underwater trench, textured props, and submarine."""

    def __init__(self, viewport_rect: pygame.Rect) -> None:
        """Load and pre-bake sprite LODs, beam layers, and reusable overlays."""
        self.viewport_rect = viewport_rect
        self._anim_time = 0.0

        self._sub_rear_sprite = self._load_gameplay_sprite(
            "submarine", "titan_sub_rear.png", fallback_size=(260, 190)
        )
        self._headlight_surface = self._build_headlight_surface()

        # Pre-baked rock sprites: [variant][fog_band][flipped_x]
        self._rock_lods: list[list[tuple[pygame.Surface, pygame.Surface]]] = []
        self._load_rock_lods()

        # Pre-baked seabed walkable flora / pebble scatter sprites
        self._floor_props: list[pygame.Surface] = [
            self._load_gameplay_sprite("environment", "seabed_kelp_0.png", fallback_size=(110, 82)),
            self._load_gameplay_sprite("environment", "seabed_kelp_1.png", fallback_size=(110, 82)),
            self._load_gameplay_sprite("environment", "seabed_stones.png", fallback_size=(110, 64)),
        ]
        self._cached_floor_anchors: list[tuple[int, int, int, float]] = []
        self._floor_map_sig: tuple[int, int] = (0, 0)

        # Illustrated predator sprites (patrol & chase) pre-cached left & right
        patrol_r = self._load_gameplay_sprite("environment", "predator_patrol.png", fallback_size=(190, 116))
        chase_r = self._load_gameplay_sprite("environment", "predator_chase.png", fallback_size=(190, 116))
        self._predator_sprites = {
            (False, 1): patrol_r,
            (False, -1): pygame.transform.flip(patrol_r, True, False),
            (True, 1): chase_r,
            (True, -1): pygame.transform.flip(chase_r, True, False),
        }

        self._sonar_layer = pygame.Surface(
            (max(1, viewport_rect.width), max(1, viewport_rect.height)), pygame.SRCALPHA
        )
        self._engine_bubbles: list[list[float]] = []
        self._bubble_spawn_acc = 0.0
        base_bubble = self._build_wake_bubble_sprite()
        self._wake_bubble_sizes: dict[int, pygame.Surface] = {
            sz: pygame.transform.smoothscale(base_bubble, (sz, sz))
            for sz in range(4, 17, 2)
        }

        # Size-quantized sprite caches to eliminate redundant per-frame smoothscale calls
        self._rock_scale_cache: dict[tuple[int, int, int, int], pygame.Surface] = {}
        self._prop_scale_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._beam_scale_cache: dict[int, pygame.Surface] = {}
        self._sub_scale_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._pred_scale_cache: dict[tuple[bool, int, int, int], pygame.Surface] = {}
        self._tactical_cache_key: tuple | None = None
        self._tactical_cache_surf: pygame.Surface | None = None

    def _load_gameplay_sprite(
        self, *parts: str, fallback_size: tuple[int, int]
    ) -> pygame.Surface:
        """Load an RGBA sprite asset cleanly with convert_alpha when display exists."""
        path = os.path.join(get_project_root(), "assets", "images", "gameplay", *parts)
        if os.path.isfile(path):
            try:
                surf = pygame.image.load(path)
                if pygame.display.get_surface() is not None:
                    surf = surf.convert_alpha()
                return surf
            except pygame.error:
                pass
        return pygame.Surface(fallback_size, pygame.SRCALPHA)

    @staticmethod
    def _apply_fog_tint(src: pygame.Surface, fog_strength: float) -> pygame.Surface:
        """Create a pre-fogged copy blending RGB cleanly toward underwater fog teal."""
        copy = src.copy()
        if fog_strength <= 0.01:
            return copy
        fog = UnderwaterEnvironment.FOG_COLOR
        keep = 1.0 - fog_strength
        mult_r = max(1, min(255, int(255 * keep)))
        mult_surf = pygame.Surface(copy.get_size(), pygame.SRCALPHA)
        mult_surf.fill((mult_r, mult_r, mult_r, 255))
        copy.blit(mult_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

        # Add proportional ocean fog colour using source alpha mask
        add_surf = src.copy()
        add_rgb = pygame.Surface(copy.get_size(), pygame.SRCALPHA)
        add_rgb.fill(
            (
                int(fog[0] * fog_strength),
                int(fog[1] * fog_strength),
                int(fog[2] * fog_strength),
                255,
            )
        )
        # Preserve original alpha silhouette cleanly
        fog_overlay = src.copy()
        fog_overlay.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
        add_rgb.blit(fog_overlay, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        copy.blit(add_rgb, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        return copy

    def _load_rock_lods(self) -> None:
        """Pre-bake 4 textured rock variants across 3 depth fog bands (near/mid/far)."""
        self._rock_lods.clear()
        fog_levels = (0.0, 0.34, 0.66)
        for idx in range(4):
            base = self._load_gameplay_sprite(
                "environment", f"rock_formation_{idx}.png", fallback_size=(210, 180)
            )
            bands: list[tuple[pygame.Surface, pygame.Surface]] = []
            for fog_amt in fog_levels:
                tinted = self._apply_fog_tint(base, fog_amt)
                bands.append((tinted, pygame.transform.flip(tinted, True, False)))
            self._rock_lods.append(bands)

    @staticmethod
    def _build_headlight_surface() -> pygame.Surface:
        """Pre-render layered twin forward-projecting volumetric submarine searchlights."""
        w, h = 380, 300
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        cx = w // 2
        # Wide soft outer light cones
        left_outer = [(cx - 32, h - 12), (cx - 175, 18), (cx - 10, 8), (cx - 10, h - 12)]
        right_outer = [(cx + 10, h - 12), (cx + 10, 8), (cx + 175, 18), (cx + 32, h - 12)]
        pygame.draw.polygon(surf, (104, 198, 186, 22), left_outer)
        pygame.draw.polygon(surf, (104, 198, 186, 22), right_outer)
        # Brighter focused inner beam cores
        left_inner = [(cx - 26, h - 12), (cx - 122, 42), (cx - 24, 34), (cx - 14, h - 12)]
        right_inner = [(cx + 14, h - 12), (cx + 24, 34), (cx + 122, 42), (cx + 26, h - 12)]
        pygame.draw.polygon(surf, (192, 232, 224, 24), left_inner)
        pygame.draw.polygon(surf, (192, 232, 224, 24), right_inner)
        return surf

    @staticmethod
    def _build_wake_bubble_sprite() -> pygame.Surface:
        """Pre-render a soft anti-aliased engine wake bubble sprite."""
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        pygame.draw.circle(s, (183, 210, 203, 95), (8, 8), 7)
        pygame.draw.circle(s, (220, 240, 236, 165), (6, 6), 3)
        return s

    def resize(self, viewport_rect: pygame.Rect) -> None:
        """Adapt viewport bounds and re-allocate cached sonar overlay if needed."""
        if self.viewport_rect.size != viewport_rect.size:
            self._sonar_layer = pygame.Surface(
                (max(1, viewport_rect.width), max(1, viewport_rect.height)),
                pygame.SRCALPHA,
            )
        self.viewport_rect = viewport_rect

    def update(self, delta_time: float) -> None:
        """Advance subtle rendering animations and stern engine bubble wake."""
        self._anim_time += delta_time
        self._bubble_spawn_acc += delta_time
        if self._bubble_spawn_acc >= 0.085:
            self._bubble_spawn_acc = 0.0
            for side in (-1.0, 1.0):
                self._engine_bubbles.append([side, 0.0, 0.0])
        updated: list[list[float]] = []
        for b in self._engine_bubbles:
            b[1] += delta_time
            b[2] += math.sin(self._anim_time * 5.2 + b[0]) * 9.0 * delta_time
            if b[1] < 0.80:
                updated.append(b)
        self._engine_bubbles = updated

    def _ensure_floor_anchors(self, game_map: GameMap) -> None:
        """Generate deterministic seabed flora & pebble anchors on open water tiles."""
        sig = (game_map.columns, game_map.rows)
        if self._floor_map_sig == sig and self._cached_floor_anchors:
            return
        self._floor_map_sig = sig
        anchors: list[tuple[int, int, int, float]] = []
        for r in range(1, game_map.rows - 1):
            for c in range(1, game_map.columns - 1):
                if game_map.get_cell(c, r) != 0:
                    continue
                if (c * 13 + r * 29) % 7 != 0:
                    continue
                prop_idx = (c * 5 + r * 3) % len(self._floor_props)
                scale_mod = 0.72 + ((c + r) % 3) * 0.16
                anchors.append((c, r, prop_idx, scale_mod))
        self._cached_floor_anchors = anchors

    def render(
        self,
        surface: pygame.Surface,
        camera: ThirdPersonCamera,
        environment: UnderwaterEnvironment,
        snap: GameplaySnapshot,
        show_tactical_map: bool = False,
    ) -> None:
        """Render the complete 2.5D scene clipped inside viewport_rect."""
        prev_clip = surface.get_clip()
        surface.set_clip(self.viewport_rect)

        # 1. Background ocean depth, parallax canyon cliffs, and textured seabed
        environment.draw_background_and_seabed(surface, camera)

        # 2. Perspective-projected Sonar Wave on seabed plane
        if snap.sonar_pulse_active and snap.sonar_pulse_origin is not None:
            self._draw_sonar_wave_25d(surface, camera, snap)

        # 3. Collect and depth-sort seabed flora, rocks, objectives, predators, submarine
        draw_queue: list[tuple[float, callable]] = []
        game_map = snap.game_map
        if game_map is not None:
            self._enqueue_floor_props(draw_queue, camera, game_map)
            self._enqueue_map_objects(draw_queue, camera, game_map, snap)

        for pred in snap.predators:
            self._enqueue_predator(draw_queue, camera, game_map, pred, snap)

        if snap.player_visual_pos is not None:
            self._enqueue_submarine(draw_queue, camera, snap)

        draw_queue.sort(key=lambda item: item[0], reverse=True)
        for _, draw_fn in draw_queue:
            draw_fn(surface)

        # 4. Foreground rising bubbles & drifting underwater particles
        environment.draw_foreground_particles(surface, camera)

        if show_tactical_map and game_map is not None:
            self._draw_tactical_map(surface, game_map, snap, expanded=True)

        surface.set_clip(prev_clip)

    def _enqueue_floor_props(
        self,
        draw_queue: list[tuple[float, callable]],
        camera: ThirdPersonCamera,
        game_map: GameMap,
    ) -> None:
        """Project textured seabed corals, sea plants, and stones within camera frustum."""
        self._ensure_floor_anchors(game_map)
        half_col = max(24.0, camera.FAR_PLANE * (self.viewport_rect.width / max(1.0, camera.fov_x)) + 4.0)
        col_lo = camera.x - half_col
        col_hi = camera.x + half_col
        row_lo = camera.z - camera.FAR_PLANE - 1.5
        row_hi = camera.z

        for col, row, prop_idx, scale_mod in self._cached_floor_anchors:
            if not (col_lo <= col <= col_hi and row_lo <= row <= row_hi):
                continue
            wx, _, wz = camera.grid_to_world(col, row, 0.0)
            proj = camera.world_to_screen(wx, 0.0, wz)
            if proj is None:
                continue
            sx, sy, scale, depth = proj
            if not self.viewport_rect.inflate(160, 120).collidepoint(sx, sy):
                continue
            if scale < 0.20:
                continue
            sprite = self._floor_props[prop_idx]
            draw_queue.append(
                (
                    depth + 0.05,
                    lambda s, spr=sprite, x=sx, y=sy, sc=scale * scale_mod: self._draw_floor_prop(
                        s, spr, x, y, sc
                    ),
                )
            )

    def _enqueue_map_objects(
        self,
        draw_queue: list[tuple[float, callable]],
        camera: ThirdPersonCamera,
        game_map: GameMap,
        snap: GameplaySnapshot,
    ) -> None:
        """Project static map obstacles, hazards, data, researchers, and extraction."""
        coral_lookup = {(c, r): v for c, r, v in game_map.coral_decor}
        half_col = max(24, int(camera.FAR_PLANE * (self.viewport_rect.width / max(1.0, camera.fov_x)) + 4))
        col_start = max(0, int(camera.x) - half_col)
        col_end = min(game_map.columns, int(camera.x) + half_col + 1)
        row_start = max(0, int(camera.z - camera.FAR_PLANE - 2))
        row_end = min(game_map.rows, int(camera.z) + 2)

        for row in range(row_start, row_end):
            for col in range(col_start, col_end):
                cell = game_map.get_cell(col, row)
                if cell == 0 or cell == 3:
                    continue

                coord = (col, row)
                explored = game_map.is_explored(col, row)
                sonar_ttl = game_map.sonar_highlighted.get(coord, 0.0)
                wx, _, wz = camera.grid_to_world(col, row, 0.0)

                if cell in (CELL_DATA, CELL_RESEARCHER) and not (explored or sonar_ttl > 0.0):
                    continue

                proj = camera.world_to_screen(wx, 0.0, wz)
                if proj is None:
                    continue
                sx, sy, scale, depth = proj
                if not self.viewport_rect.inflate(240, 240).collidepoint(sx, sy):
                    continue

                if cell == CELL_ROCK:
                    coral_var = coral_lookup.get(coord)
                    draw_queue.append(
                        (
                            depth,
                            lambda s, x=sx, y=sy, sc=scale, d=depth, exp=explored, cv=coral_var, rc=col, rr=row: self._draw_rock(
                                s, x, y, sc, d, exp, cv, rc, rr
                            ),
                        )
                    )
                elif cell == CELL_HAZARD and explored:
                    draw_queue.append(
                        (
                            depth,
                            lambda s, x=sx, y=sy, sc=scale, d=depth: self._draw_hazard(
                                s, x, y, sc, d
                            ),
                        )
                    )
                elif cell == CELL_DATA:
                    draw_queue.append(
                        (
                            depth,
                            lambda s, x=sx, y=sy, sc=scale, d=depth, st=sonar_ttl: self._draw_data_pickup(
                                s, x, y, sc, d, st
                            ),
                        )
                    )
                elif cell == CELL_RESEARCHER:
                    draw_queue.append(
                        (
                            depth,
                            lambda s, x=sx, y=sy, sc=scale, d=depth, st=sonar_ttl: self._draw_researcher(
                                s, x, y, sc, d, st
                            ),
                        )
                    )
                elif cell == CELL_EXTRACTION:
                    draw_queue.append(
                        (
                            depth,
                            lambda s, x=sx, y=sy, sc=scale, d=depth, unlocked=snap.can_extract: self._draw_extraction(
                                s, x, y, sc, d, unlocked
                            ),
                        )
                    )

    def _enqueue_predator(
        self,
        draw_queue: list[tuple[float, callable]],
        camera: ThirdPersonCamera,
        game_map: GameMap | None,
        pred,
        snap: GameplaySnapshot,
    ) -> None:
        """Project predator creature onto the 2.5D scene when within sight or sonar."""
        if not is_predator_visible(pred, game_map, snap.player_pos):
            return

        wx, _, wz = camera.grid_to_world(pred.visual_col, pred.visual_row, 0.0)
        proj = camera.world_to_screen(wx, 0.48, wz)
        if proj is None:
            return
        sx, sy, scale, depth = proj
        if not self.viewport_rect.inflate(180, 180).collidepoint(sx, sy):
            return

        draw_queue.append(
            (
                depth,
                lambda s, x=sx, y=sy, sc=scale, d=depth, ch=(pred.state == "CHASE"), fac=pred.facing: self._draw_predator_25d(
                    s, x, y, sc, d, ch, fac
                ),
            )
        )

    def _enqueue_submarine(
        self,
        draw_queue: list[tuple[float, callable]],
        camera: ThirdPersonCamera,
        snap: GameplaySnapshot,
    ) -> None:
        """Project the detailed third-person rear-view submarine, shadow, beams, and wake."""
        vcol, vrow = snap.player_visual_pos
        wx, _, wz = camera.grid_to_world(vcol, vrow, 0.0)
        sub_proj = camera.world_to_screen(wx, camera.SUB_HEIGHT, wz)
        floor_proj = camera.world_to_screen(wx, 0.0, wz)
        if sub_proj is None:
            return

        sx, sy, scale, depth = sub_proj
        fx, _ = snap.player_facing

        def _draw(s: pygame.Surface) -> None:
            # Grounding seabed shadow under submarine
            if floor_proj is not None:
                fx_s, fy_s, f_scale, _ = floor_proj
                sh_w = max(54, int(136 * f_scale))
                sh_h = max(14, int(30 * f_scale))
                shadow_surf = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
                pygame.draw.ellipse(shadow_surf, (3, 10, 16, 130), (0, 0, sh_w, sh_h))
                s.blit(shadow_surf, (fx_s - sh_w // 2, fy_s - sh_h // 2))

            bob_y = int(math.sin(self._anim_time * 2.2) * 4.0)
            hero_scale = scale * 0.96  # Built at 260x190 natively -> crisp ~230px hero size

            # Forward-projecting volumetric headlight cones ahead of bow (cached)
            beam_w = max(120, ((int(self._headlight_surface.get_width() * hero_scale * 1.18) + 3) // 4) * 4)
            if beam_w not in self._beam_scale_cache:
                beam_h = max(90, int(self._headlight_surface.get_height() * (beam_w / max(1, self._headlight_surface.get_width()))))
                if len(self._beam_scale_cache) > 24:
                    self._beam_scale_cache.clear()
                self._beam_scale_cache[beam_w] = pygame.transform.smoothscale(
                    self._headlight_surface, (beam_w, beam_h)
                )
            beam_scaled = self._beam_scale_cache[beam_w]
            s.blit(
                beam_scaled,
                (sx - beam_scaled.get_width() // 2, sy + bob_y - beam_scaled.get_height() + int(22 * hero_scale)),
            )

            # Soft hull-status halo: calm teal while healthy, amber/red under damage.
            hull_ratio = max(0.0, min(1.0, snap.hull / 100.0))
            halo_col = (
                int(104 + (216 - 104) * (1.0 - hull_ratio)),
                int(183 - (183 - 108) * (1.0 - hull_ratio)),
                int(167 - (167 - 96) * (1.0 - hull_ratio)),
                int(36 + 48 * (1.0 - hull_ratio)),
            )
            halo_r = max(58, int(92 * hero_scale))
            pygame.draw.circle(
                s,
                halo_col,
                (sx, sy + bob_y),
                halo_r,
                max(2, int(5 * hero_scale)),
            )

            # Detailed textured rear-view submarine sprite with gentle bank tilt (cached)
            spr_w = max(90, ((int(self._sub_rear_sprite.get_width() * hero_scale) + 3) // 4) * 4)
            sub_key = (spr_w, fx)
            if sub_key not in self._sub_scale_cache:
                spr_h = max(66, int(self._sub_rear_sprite.get_height() * (spr_w / max(1, self._sub_rear_sprite.get_width()))))
                base_s = pygame.transform.smoothscale(self._sub_rear_sprite, (spr_w, spr_h))
                if fx != 0:
                    base_s = pygame.transform.rotozoom(base_s, -fx * 6.5, 1.0)
                if len(self._sub_scale_cache) > 48:
                    self._sub_scale_cache.clear()
                self._sub_scale_cache[sub_key] = base_s
            sprite = self._sub_scale_cache[sub_key]
            s.blit(sprite, sprite.get_rect(center=(sx, sy + bob_y)))

            # Soft rising propulsion wake bubbles behind twin outboard turbines (cached sizes)
            for side_sign, age, drift_x in self._engine_bubbles:
                t = age / 0.80
                bx = int(sx + side_sign * 49 * hero_scale + drift_x * hero_scale)
                by = int(sy + bob_y + (26 + age * 52) * hero_scale)
                raw_bs = int((13 - 6 * t) * hero_scale)
                qbs = max(4, min(16, ((raw_bs + 1) // 2) * 2))
                b_spr = self._wake_bubble_sizes[qbs]
                s.blit(b_spr, (bx - qbs // 2, by - qbs // 2))

        draw_queue.append((depth, _draw))

    # ------------------------------------------------------------------
    # Individual Perspective Object Painters
    # ------------------------------------------------------------------

    def _draw_floor_prop(
        self,
        surface: pygame.Surface,
        sprite: pygame.Surface,
        sx: int,
        sy: int,
        scale: float,
    ) -> None:
        """Render a seabed coral tuft or stone scatter anchored on the ocean floor."""
        sw = max(16, ((int(sprite.get_width() * scale * 0.90) + 3) // 4) * 4)
        key = (id(sprite), sw)
        if key not in self._prop_scale_cache:
            sh = max(10, int(sprite.get_height() * (sw / max(1, sprite.get_width()))))
            if len(self._prop_scale_cache) > 160:
                self._prop_scale_cache.clear()
            self._prop_scale_cache[key] = pygame.transform.smoothscale(sprite, (sw, sh))
        scaled = self._prop_scale_cache[key]
        surface.blit(scaled, (sx - scaled.get_width() // 2, sy - scaled.get_height() + 6))

    def _draw_rock(
        self,
        surface: pygame.Surface,
        sx: int,
        sy: int,
        scale: float,
        depth: float,
        explored: bool,
        coral_variant: int | None,
        grid_col: int = 0,
        grid_row: int = 0,
    ) -> None:
        """Render a textured underwater rock formation using quantized LOD cache."""
        variant = (grid_col * 7 + grid_row * 13) % len(self._rock_lods)
        flip_idx = (grid_col + grid_row) % 2
        if depth < 6.2:
            fog_idx = 0
        elif depth < 11.2:
            fog_idx = 1
        else:
            fog_idx = 2
        if not explored and fog_idx < 2:
            fog_idx = 1

        sprite = self._rock_lods[variant][fog_idx][flip_idx]
        size_mod = 0.96 + ((grid_col + grid_row) % 3) * 0.14
        raw_w = max(24, int(sprite.get_width() * scale * size_mod * 0.92))
        qw = ((raw_w + 5) // 6) * 6
        key = (variant, fog_idx, flip_idx, qw)
        if key not in self._rock_scale_cache:
            qh = max(20, int(sprite.get_height() * (qw / max(1, sprite.get_width()))))
            if len(self._rock_scale_cache) > 320:
                self._rock_scale_cache.clear()
            self._rock_scale_cache[key] = pygame.transform.smoothscale(sprite, (qw, qh))

        scaled = self._rock_scale_cache[key]
        surface.blit(scaled, (sx - scaled.get_width() // 2, sy - scaled.get_height() + 8))

    def _draw_hazard(
        self, surface: pygame.Surface, sx: int, sy: int, scale: float, depth: float
    ) -> None:
        """Render a seabed thermal vent hazard."""
        rx = max(10, int(48 * scale))
        ry = max(5, int(17 * scale))
        pulse = 0.5 + 0.5 * math.sin(self._anim_time * 3.5)
        vent_col = UnderwaterEnvironment.apply_distance_fog((128, 76, 58), depth)
        core_col = UnderwaterEnvironment.apply_distance_fog(
            (int(186 + 38 * pulse), 116, 78), depth
        )
        pygame.draw.ellipse(surface, vent_col, (sx - rx, sy - ry, rx * 2, ry * 2))
        pygame.draw.ellipse(
            surface, core_col, (sx - rx // 2, sy - ry // 2, max(4, rx), max(3, ry))
        )

    def _draw_data_pickup(
        self,
        surface: pygame.Surface,
        sx: int,
        sy: int,
        scale: float,
        depth: float,
        sonar_ttl: float,
    ) -> None:
        """Render a floating research data beacon capsule."""
        bob = int(math.sin(self._anim_time * 2.6 + sx * 0.05) * 6 * scale)
        cy = sy - max(12, int(38 * scale)) + bob
        r = max(6, int(24 * scale))

        glow_col = UnderwaterEnvironment.apply_distance_fog(settings.UI_HOVER_ACCENT, depth)
        core_col = UnderwaterEnvironment.apply_distance_fog(settings.UI_PRIMARY_TEXT, depth)

        pygame.draw.ellipse(
            surface,
            glow_col,
            (sx - r, sy - max(3, r // 3), r * 2, max(6, int(r * 0.65))),
            1,
        )
        if sonar_ttl > 0.0:
            pygame.draw.circle(surface, glow_col, (sx, cy), r + max(4, int(9 * scale)), 1)

        pts = [(sx, cy - r), (sx + int(r * 0.75), cy), (sx, cy + r), (sx - int(r * 0.75), cy)]
        pygame.draw.polygon(surface, glow_col, pts)
        pygame.draw.polygon(surface, core_col, pts, max(1, int(2 * scale)))
        pygame.draw.circle(surface, core_col, (sx, cy), max(2, int(r * 0.3)))

    def _draw_researcher(
        self,
        surface: pygame.Surface,
        sx: int,
        sy: int,
        scale: float,
        depth: float,
        sonar_ttl: float,
    ) -> None:
        """Render a stranded researcher inside an underwater rescue capsule."""
        bob = int(math.sin(self._anim_time * 2.0 + sy * 0.03) * 4 * scale)
        cy = sy - max(14, int(46 * scale)) + bob
        w = max(10, int(30 * scale))
        h = max(16, int(52 * scale))

        shell_col = UnderwaterEnvironment.apply_distance_fog(settings.UI_PANEL, depth)
        rim_col = UnderwaterEnvironment.apply_distance_fog(settings.UI_PRIMARY_TEXT, depth)
        beacon_col = UnderwaterEnvironment.apply_distance_fog(settings.UI_HOVER_ACCENT, depth)

        pulse_r = max(6, int((26 + 8 * math.sin(self._anim_time * 3.0)) * scale))
        pygame.draw.circle(surface, beacon_col, (sx, cy - h // 4), pulse_r, 1)
        if sonar_ttl > 0.0:
            pygame.draw.circle(surface, rim_col, (sx, cy), pulse_r + 4, 1)

        pod_rect = pygame.Rect(sx - w // 2, cy - h // 2, w, h)
        pygame.draw.rect(surface, shell_col, pod_rect, border_radius=max(4, w // 2))
        pygame.draw.rect(surface, rim_col, pod_rect, width=max(1, int(2 * scale)), border_radius=max(4, w // 2))
        pygame.draw.circle(surface, rim_col, (sx, cy - h // 5), max(2, int(6 * scale)))
        pygame.draw.circle(surface, beacon_col, (sx, cy - h // 5), max(1, int(3 * scale)))

    def _draw_extraction(
        self,
        surface: pygame.Surface,
        sx: int,
        sy: int,
        scale: float,
        depth: float,
        unlocked: bool,
    ) -> None:
        """Render the illuminated extraction docking spire and landing pad."""
        base_r = max(14, int(66 * scale))
        pad_h = max(6, int(22 * scale))
        tower_h = max(28, int(146 * scale))
        tower_w = max(8, int(24 * scale))

        raw_col = settings.UI_HOVER_ACCENT if unlocked else settings.UI_MUTED_BORDER
        accent_col = UnderwaterEnvironment.apply_distance_fog(raw_col, depth)
        tower_col = UnderwaterEnvironment.apply_distance_fog((26, 56, 70), depth)

        pygame.draw.ellipse(
            surface, accent_col, (sx - base_r, sy - pad_h, base_r * 2, pad_h * 2), 2
        )
        pygame.draw.ellipse(
            surface,
            accent_col,
            (sx - base_r // 2, sy - pad_h // 2, base_r, pad_h),
            1,
        )
        pygame.draw.rect(
            surface,
            tower_col,
            (sx - tower_w // 2, sy - tower_h, tower_w, tower_h),
            border_radius=max(3, tower_w // 3),
        )
        pygame.draw.rect(
            surface,
            accent_col,
            (sx - tower_w // 2, sy - tower_h, tower_w, tower_h),
            width=1,
            border_radius=max(3, tower_w // 3),
        )
        beacon_r = max(3, int(10 * scale))
        pygame.draw.circle(surface, accent_col, (sx, sy - tower_h), beacon_r)
        if unlocked:
            pygame.draw.circle(
                surface, settings.UI_PRIMARY_TEXT, (sx, sy - tower_h), max(2, beacon_r // 2)
            )

    def _draw_predator_25d(
        self,
        surface: pygame.Surface,
        sx: int,
        sy: int,
        scale: float,
        depth: float,
        chasing: bool,
        facing: tuple[int, int],
    ) -> None:
        """Render the directional animated deep-sea predator creature sprite."""
        fx, fy = facing
        dir_sign = -1 if fx < 0 else 1
        base_sprite = self._predator_sprites[(chasing, dir_sign)]

        # Subtle swimming undulation and tilt matching actual heading (quantized cache)
        swim_bob = int(math.sin(self._anim_time * (8.5 if chasing else 4.2)) * 5 * scale)
        swim_stretch = 1.0 + math.sin(self._anim_time * (9.0 if chasing else 4.5)) * 0.04
        raw_w = max(36, int(base_sprite.get_width() * scale * 0.92 * swim_stretch))
        qw = ((raw_w + 5) // 6) * 6
        tilt_deg = 0
        if fx == 0 and fy != 0:
            tilt_deg = 16 if fy < 0 else -16

        pkey = (chasing, dir_sign, tilt_deg, qw)
        if pkey not in self._pred_scale_cache:
            qh = max(22, int(base_sprite.get_height() * (qw / max(1, base_sprite.get_width()))))
            spr = pygame.transform.smoothscale(base_sprite, (qw, qh))
            if tilt_deg != 0:
                spr = pygame.transform.rotozoom(spr, float(tilt_deg), 1.0)
            if len(self._pred_scale_cache) > 96:
                self._pred_scale_cache.clear()
            self._pred_scale_cache[pkey] = spr

        scaled = self._pred_scale_cache[pkey]
        if chasing:
            glow_r = max(18, int(scaled.get_width() * 0.58))
            pygame.draw.circle(
                surface,
                (216, 108, 96),
                (sx, sy + swim_bob),
                glow_r,
                max(2, int(4 * scale)),
            )
        surface.blit(scaled, scaled.get_rect(center=(sx, sy + swim_bob)))

    def _draw_sonar_wave_25d(
        self,
        surface: pygame.Surface,
        camera: ThirdPersonCamera,
        snap: GameplaySnapshot,
    ) -> None:
        """Render the expanding Sonar pulse as a projected 2.5D ellipse on the seabed."""
        ox, oz = camera.grid_to_world(*snap.sonar_pulse_origin)[:3:2]
        radius_world = max(0.25, snap.sonar_pulse_progress * snap.sonar_range)
        segments = 28
        points: list[tuple[int, int]] = []
        for i in range(segments):
            theta = (i / segments) * math.tau
            px = ox + math.cos(theta) * radius_world
            pz = oz + math.sin(theta) * radius_world
            proj = camera.world_to_screen(px, 0.06, pz)
            if proj is not None:
                points.append((proj[0], proj[1]))

        if len(points) >= 4:
            alpha = int(205 * (1.0 - snap.sonar_pulse_progress))
            self._sonar_layer.fill((0, 0, 0, 0))
            shifted = [
                (x - self.viewport_rect.x, y - self.viewport_rect.y) for x, y in points
            ]
            pygame.draw.polygon(
                self._sonar_layer, (*settings.UI_HOVER_ACCENT, alpha), shifted, 3
            )
            surface.blit(self._sonar_layer, self.viewport_rect.topleft)

    def _draw_tactical_map(
        self,
        surface: pygame.Surface,
        game_map: GameMap,
        snap: GameplaySnapshot,
        expanded: bool = False,
    ) -> None:
        """Draw tactical grid map and complete legend adapting cleanly to any map size."""
        pad = 12 if expanded else 10
        legend_font = pygame.font.Font(None, 16 if expanded else 14)

        if expanded:
            legend_items = (
                ("PLAYER", settings.UI_PRIMARY_TEXT, "circle"),
                ("ROCK/WALL", (56, 76, 88), "square"),
                ("DATA", settings.UI_HOVER_ACCENT, "square"),
                ("RESEARCHER", (138, 214, 236), "square"),
                ("HAZARD", (228, 152, 68), "hazard"),
                ("EXTRACTION", (130, 210, 195), "ring"),
                ("PREDATOR", (216, 108, 96), "circle"),
                ("UNEXPLORED", (12, 26, 36), "square"),
            )
            max_w = min(540, max(240, self.viewport_rect.width - 40))
            max_h = min(400, max(180, self.viewport_rect.height - 60))
            max_cell = 11
            min_panel_w = 340
        else:
            legend_items = (
                ("PLY", settings.UI_PRIMARY_TEXT, "circle"),
                ("ROCK", (56, 76, 88), "square"),
                ("DATA", settings.UI_HOVER_ACCENT, "square"),
                ("CREW", (138, 214, 236), "square"),
                ("HAZ", (228, 152, 68), "hazard"),
                ("EXT", (130, 210, 195), "ring"),
                ("PRED", (216, 108, 96), "circle"),
                ("FOG", (12, 26, 36), "square"),
            )
            max_w = min(260, max(160, self.viewport_rect.width - 28))
            max_h = min(210, max(130, self.viewport_rect.height - 44))
            max_cell = 9
            min_panel_w = 228

        grid_budget_h = max(60, max_h - 40)
        cell = min(
            max_cell,
            (max_w - pad * 2) // max(1, game_map.columns),
            grid_budget_h // max(1, game_map.rows),
        )
        if cell >= 4:
            c0, c1 = 0, game_map.columns
            r0, r1 = 0, game_map.rows
        else:
            cell = 7 if expanded else 6
            view_cols = max(12, (max_w - pad * 2) // cell)
            view_rows = max(10, grid_budget_h // cell)
            px, py = snap.player_pos or (game_map.columns // 2, game_map.rows // 2)
            c0 = max(0, min(max(0, game_map.columns - view_cols), px - view_cols // 2))
            c1 = min(game_map.columns, c0 + view_cols)
            r0 = max(0, min(max(0, game_map.rows - view_rows), py - view_rows // 2))
            r1 = min(game_map.rows, r0 + view_rows)

        vis_cols = max(1, c1 - c0)
        vis_rows = max(1, r1 - r0)
        grid_w = vis_cols * cell
        grid_h = vis_rows * cell
        mw = max(min_panel_w, grid_w + pad * 2)
        grid_x0 = (mw - grid_w) // 2

        # Wrap legend items cleanly into rows that fit inside mw - pad * 2
        rendered_legend = [
            (label, color, shape, legend_font.render(label, True, settings.UI_BODY_TEXT))
            for label, color, shape in legend_items
        ]
        legend_rows: list[list[tuple[str, tuple[int, int, int], str, pygame.Surface]]] = [[]]
        row_x = pad
        item_gap = 10 if expanded else 8
        for entry in rendered_legend:
            item_w = 11 + entry[3].get_width() + item_gap
            if legend_rows[-1] and row_x + item_w - item_gap > mw - pad:
                legend_rows.append([])
                row_x = pad
            legend_rows[-1].append(entry)
            row_x += item_w

        row_h = 16 if expanded else 14
        legend_h = len(legend_rows) * row_h + 10
        mh = pad + grid_h + 8 + legend_h
        mx = self.viewport_rect.x + 14
        my = self.viewport_rect.y + 14

        visible_pred_coords = tuple(
            p.position
            for p in snap.predators
            if is_predator_visible(p, game_map, snap.player_pos)
        )
        sonar_keys = tuple(sorted(game_map.sonar_highlighted.keys()))
        cache_key = (
            expanded,
            c0,
            c1,
            r0,
            r1,
            cell,
            mw,
            len(game_map.explored),
            sonar_keys,
            snap.player_pos,
            snap.player_facing,
            visible_pred_coords,
            snap.can_extract,
            snap.research_data_collected,
            snap.researchers_rescued,
        )
        if cache_key == self._tactical_cache_key and self._tactical_cache_surf is not None:
            surface.blit(self._tactical_cache_surf, (mx, my))
            return

        panel = pygame.Surface((mw, mh), pygame.SRCALPHA)
        pygame.draw.rect(panel, (*settings.UI_PANEL, 212), (0, 0, mw, mh), border_radius=12)
        pygame.draw.rect(
            panel, (*settings.UI_HOVER_ACCENT, 200), (0, 0, mw, mh), width=1, border_radius=12
        )

        for r in range(r0, r1):
            for c in range(c0, c1):
                rect = pygame.Rect(
                    grid_x0 + (c - c0) * cell,
                    pad + (r - r0) * cell,
                    max(1, cell - 1),
                    max(1, cell - 1),
                )
                explored = game_map.is_explored(c, r)
                sonar_lit = game_map.sonar_highlighted.get((c, r), 0.0) > 0.0
                val = game_map.get_cell(c, r)
                if not (explored or sonar_lit) and val != CELL_EXTRACTION:
                    pygame.draw.rect(panel, (12, 26, 36, 220), rect)
                elif val == CELL_ROCK:
                    pygame.draw.rect(panel, (56, 76, 88, 240), rect)
                elif val == CELL_HAZARD:
                    pygame.draw.rect(panel, (228, 152, 68, 240), rect)
                    if rect.width >= 4:
                        pygame.draw.circle(panel, (255, 228, 175), rect.center, max(1, rect.width // 4))
                elif val == CELL_DATA:
                    pygame.draw.rect(panel, settings.UI_HOVER_ACCENT, rect)
                elif val == CELL_RESEARCHER:
                    pygame.draw.rect(panel, (138, 214, 236), rect)
                elif val == CELL_EXTRACTION:
                    pygame.draw.rect(panel, (130, 210, 195), rect)
                    if snap.can_extract and rect.width >= 4:
                        pygame.draw.rect(panel, settings.UI_PRIMARY_TEXT, rect, width=1)
                else:
                    pygame.draw.rect(panel, (20, 48, 62, 180), rect)

        for pc, pr in visible_pred_coords:
            if c0 <= pc < c1 and r0 <= pr < r1:
                px_c = grid_x0 + (pc - c0) * cell + cell // 2
                py_c = pad + (pr - r0) * cell + cell // 2
                rad = max(2, cell // 2)
                pygame.draw.circle(panel, (216, 108, 96), (px_c, py_c), rad)
                pygame.draw.circle(panel, (255, 210, 200), (px_c, py_c), rad, 1)

        if snap.player_pos is not None:
            pc, pr = snap.player_pos
            if c0 <= pc < c1 and r0 <= pr < r1:
                px = grid_x0 + (pc - c0) * cell + cell // 2
                py = pad + (pr - r0) * cell + cell // 2
                pygame.draw.circle(
                    panel,
                    settings.UI_PRIMARY_TEXT,
                    (px, py),
                    max(3, cell // 2),
                )
                fx, fy = snap.player_facing
                pygame.draw.line(
                    panel,
                    settings.UI_HOVER_ACCENT,
                    (px, py),
                    (px + fx * max(5, cell // 2), py + fy * max(5, cell // 2)),
                    max(1, cell // 5),
                )

        legend_start_y = pad + grid_h + 7
        for r_idx, l_row in enumerate(legend_rows):
            ly = legend_start_y + r_idx * row_h
            lx = pad
            for _, color, shape, text_surf in l_row:
                cy = ly + text_surf.get_height() // 2
                if shape == "circle":
                    pygame.draw.circle(panel, color, (lx + 4, cy), 3)
                elif shape == "hazard":
                    pygame.draw.polygon(
                        panel,
                        color,
                        [(lx + 4, cy - 4), (lx + 8, cy + 3), (lx, cy + 3)],
                    )
                elif shape == "ring":
                    pygame.draw.circle(panel, color, (lx + 4, cy), 4, 1)
                else:
                    pygame.draw.rect(panel, color, pygame.Rect(lx + 1, cy - 3, 6, 6))
                panel.blit(text_surf, (lx + 11, ly))
                lx += 11 + text_surf.get_width() + item_gap

        self._tactical_cache_key = cache_key
        self._tactical_cache_surf = panel.convert_alpha() if pygame.display.get_surface() else panel
        surface.blit(self._tactical_cache_surf, (mx, my))
