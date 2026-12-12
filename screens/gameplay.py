"""
Gameplay screen module for TITAN: Deep Dive.

Renders the full-screen 2.5D third-person underwater scene, compact two-row
PUBG-style top HUD, Pause Overlay, contextual prompts, and Result Screen
transitions while adapting dynamically to windowed, maximized, and F11
fullscreen resolutions.
"""

import pygame

import settings
from game.camera import ThirdPersonCamera
from screens.base_screen import BaseScreen
from screens.integrations import GameplayAdapter, GameplaySnapshot
from utils.button import Button
from utils.environment_effects import UnderwaterEnvironment
from utils.ui_theme import build_glass_panel, load_ui_font
from utils.world_renderer import WorldRenderer25D


class GameplayScreen(BaseScreen):
    """Full-viewport playable 2.5D underwater rescue and survival screen."""

    supports_native_resize: bool = True

    def __init__(self, screen_manager) -> None:
        """Initialize top HUD caches, 2.5D camera/renderer, pause overlay, and adapter."""
        super().__init__(screen_manager)

        self.fonts = {
            "hud_title": load_ui_font(("georgia", "segoe ui"), 15, bold=True),
            "hud_sub": load_ui_font(("segoe ui semibold", "segoe ui"), 12, bold=False),
            "timer": load_ui_font(("georgia", "segoe ui"), 16, bold=True),
            "card_head": load_ui_font(("segoe ui semibold", "segoe ui"), 11, bold=False),
            "card_val": load_ui_font(("segoe ui semibold", "segoe ui"), 13, bold=False),
            "small": load_ui_font(("segoe ui",), 11, bold=False),
            "pause_title": load_ui_font(("georgia", "segoe ui"), 28, bold=True),
            "button": load_ui_font(("segoe ui semibold", "segoe ui"), 15, bold=False),
        }

        self.level_id = 1
        self.level_name = "SHALLOW DESCENT"
        self.mission_timer = 0.0
        self.paused = False
        self._anim_time = 0.0
        self.show_tactical_map = False
        self._attack_flash_timer = 0.0
        self.adapter = GameplayAdapter(self.level_id, self.level_name)

        self._win_size: tuple[int, int] = (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
        self._viewport_rect = pygame.Rect(0, 0, settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)

        # 2.5D third-person underwater camera, layered environment, and depth renderer
        gmap = self.adapter.game_map
        map_cols = gmap.columns if gmap is not None else settings.GRID_COLUMNS
        map_rows = gmap.rows if gmap is not None else settings.GRID_ROWS
        self.camera = ThirdPersonCamera(
            self._viewport_rect, map_cols, map_rows
        )
        start_col, start_row = self.adapter.player.position
        self.camera.reset(float(start_col), float(start_row))
        self.environment = UnderwaterEnvironment(self._viewport_rect)
        self.environment.sync_world_bounds(map_cols, map_rows)
        self.world_renderer = WorldRenderer25D(self._viewport_rect)

        # Top HUD geometry & cached glass surfaces (built cleanly inside _rebuild_layout)
        self._row1_rect = pygame.Rect(0, 0, 100, 38)
        self._row1_panel = pygame.Surface((1, 1), pygame.SRCALPHA)
        self._hud_cards: dict[str, tuple[pygame.Rect, pygame.Surface]] = {}
        self._hud_panels_backdrop = pygame.Surface((1, 1), pygame.SRCALPHA)
        self._hud_bottom = 104
        self._text_cache: dict[tuple, pygame.Surface] = {}

        self.hud_pause_button = Button(
            rect=pygame.Rect(0, 0, 88, 26),
            label="PAUSE",
            font=self.fonts["small"],
            callback=self._open_pause,
            **self._mini_button_kwargs(),
        )

        # Pause overlay & buttons (centered dynamically in _rebuild_layout)
        self._pause_card_rect = pygame.Rect(0, 0, 420, 356)
        self._pause_card_panel = build_glass_panel(
            420,
            356,
            fill_alpha=215,
            border_color=settings.UI_HOVER_ACCENT,
            glow=True,
        )
        self._pause_veil = pygame.Surface(self._win_size, pygame.SRCALPHA)
        self._pause_veil.fill((4, 10, 16, 165))

        btn_kwargs = self._button_kwargs()
        self._pause_buttons = [
            Button(
                rect=pygame.Rect(0, 0, 316, 48),
                label="RESUME",
                font=self.fonts["button"],
                callback=self._close_pause,
                **btn_kwargs,
            ),
            Button(
                rect=pygame.Rect(0, 0, 316, 48),
                label="RESTART MISSION",
                font=self.fonts["button"],
                callback=self._restart_mission,
                **btn_kwargs,
            ),
            Button(
                rect=pygame.Rect(0, 0, 316, 48),
                label="RETURN TO MAIN MENU",
                font=self.fonts["button"],
                callback=lambda: self.screen_manager.set_screen("menu"),
                **btn_kwargs,
            ),
        ]
        self._pause_selected_index = 0
        self._sync_pause_focus()

        self._rebuild_layout(*self._win_size)

    @staticmethod
    def _button_kwargs() -> dict:
        """Return shared Deep Teal / Sea-Glass Teal button styling."""
        panel_rgb = settings.UI_PANEL
        hover_rgb = (
            min(255, panel_rgb[0] + 12),
            min(255, panel_rgb[1] + 22),
            min(255, panel_rgb[2] + 24),
        )
        press_rgb = (
            max(0, panel_rgb[0] - 8),
            max(0, panel_rgb[1] - 14),
            max(0, panel_rgb[2] - 18),
        )
        return {
            "normal_color": (*panel_rgb, 140),
            "hover_color": (*hover_rgb, 175),
            "text_color": settings.UI_PRIMARY_TEXT,
            "border_color": (*settings.UI_MUTED_BORDER, 185),
            "hover_border_color": (*settings.UI_HOVER_ACCENT, 235),
            "click_color": (*press_rgb, 190),
            "accent_color": settings.UI_HOVER_ACCENT,
            "border_radius": 14,
        }

    @staticmethod
    def _mini_button_kwargs() -> dict:
        """Return compact styling for inline top-HUD Pause button."""
        panel_rgb = settings.UI_PANEL
        return {
            "normal_color": (*panel_rgb, 130),
            "hover_color": (min(255, panel_rgb[0] + 16), min(255, panel_rgb[1] + 26), min(255, panel_rgb[2] + 26), 175),
            "text_color": settings.UI_PRIMARY_TEXT,
            "border_color": (*settings.UI_MUTED_BORDER, 180),
            "hover_border_color": (*settings.UI_HOVER_ACCENT, 235),
            "click_color": (*panel_rgb, 200),
            "accent_color": settings.UI_HOVER_ACCENT,
            "border_radius": 8,
        }

    # ------------------------------------------------------------------
    # Responsive Layout & Resize Handling
    # ------------------------------------------------------------------

    def on_resize(self, width: int, height: int) -> None:
        """Dynamically recompute full-screen viewport, top HUD, camera, and pause modal."""
        self._rebuild_layout(max(640, width), max(480, height))

    def _rebuild_layout(self, width: int, height: int) -> None:
        """Rebuild cached layout geometry and panels whenever window size changes."""
        self._win_size = (width, height)
        self._viewport_rect = pygame.Rect(0, 0, width, height)

        mx = 14
        my = 10
        hud_w = max(480, width - mx * 2)

        # Row 1: Compact Mission Bar
        row1_h = 36
        self._row1_rect = pygame.Rect(mx, my, hud_w, row1_h)
        self._row1_panel = build_glass_panel(
            hud_w, row1_h, radius=10, fill_alpha=128, shadow_pad=6
        )
        self.hud_pause_button.rect = pygame.Rect(
            self._row1_rect.right - 92, self._row1_rect.y + 5, 82, 26
        )

        # Row 2: 6 PUBG-style horizontal survival/mission cards
        row2_y = my + row1_h + 6
        gap = 8
        keys_and_weights = (
            ("oxygen", 14),
            ("battery", 14),
            ("hull", 14),
            ("sonar", 16),
            ("objectives", 24),
            ("threat", 18),
        )
        self._hud_cards.clear()

        if width >= 1080:
            card_h = 46
            usable_w = hud_w - gap * (len(keys_and_weights) - 1)
            total_weight = sum(w for _, w in keys_and_weights)
            cur_x = mx
            for idx, (key, weight) in enumerate(keys_and_weights):
                cw = (
                    hud_w - (cur_x - mx)
                    if idx == len(keys_and_weights) - 1
                    else int(usable_w * (weight / total_weight))
                )
                rect = pygame.Rect(cur_x, row2_y, cw, card_h)
                panel = build_glass_panel(
                    cw, card_h, radius=10, fill_alpha=122, shadow_pad=6
                )
                self._hud_cards[key] = (rect, panel)
                cur_x += cw + gap
            self._hud_bottom = row2_y + card_h + 6
        else:
            # Compact 3x2 wrap when display becomes narrow
            card_h = 42
            for row_idx in range(2):
                slice_items = keys_and_weights[row_idx * 3 : (row_idx + 1) * 3]
                usable_w = hud_w - gap * 2
                total_w = sum(w for _, w in slice_items)
                cur_x = mx
                cy = row2_y + row_idx * (card_h + 6)
                for idx, (key, weight) in enumerate(slice_items):
                    cw = (
                        hud_w - (cur_x - mx)
                        if idx == len(slice_items) - 1
                        else int(usable_w * (weight / total_w))
                    )
                    rect = pygame.Rect(cur_x, cy, cw, card_h)
                    panel = build_glass_panel(
                        cw, card_h, radius=10, fill_alpha=122, shadow_pad=6
                    )
                    self._hud_cards[key] = (rect, panel)
                    cur_x += cw + gap
            self._hud_bottom = row2_y + card_h * 2 + 12

        # Keep 2.5D camera & layered environment cleanly matched to full screen,
        # positioning horizon comfortably below the translucent top HUD.
        self.camera.resize(self._viewport_rect)
        self.camera.horizon_y = max(self._hud_bottom + 42, int(height * 0.23))
        self.environment.resize(self._viewport_rect)
        self.environment.horizon_offset = self.camera.horizon_y
        self.world_renderer.resize(self._viewport_rect)

        # Keep tactical M-map safely below top HUD when toggled
        self._pause_veil = pygame.Surface((width, height), pygame.SRCALPHA)
        self._pause_veil.fill((4, 10, 16, 165))
        # Pre-composite all 7 top HUD glass panels onto ONE cached alpha surface per resize
        hud_canvas = pygame.Surface((width, self._hud_bottom + 8), pygame.SRCALPHA)
        hud_canvas.blit(self._row1_panel, (self._row1_rect.x - 6, self._row1_rect.y - 6))
        for rect, panel in self._hud_cards.values():
            hud_canvas.blit(panel, (rect.x - 6, rect.y - 6))
        self._hud_panels_backdrop = (
            hud_canvas.convert_alpha() if pygame.display.get_surface() else hud_canvas
        )
        self._pause_card_rect = pygame.Rect(
            (width - 420) // 2, max(self._hud_bottom + 12, (height - 356) // 2), 420, 356
        )
        pbtn_x = self._pause_card_rect.x + 52
        for idx, btn in enumerate(self._pause_buttons):
            btn.rect = pygame.Rect(
                pbtn_x, self._pause_card_rect.y + 126 + idx * 64, 316, 48
            )

    def _sync_pause_focus(self) -> None:
        """Keep keyboard focus synced across pause overlay buttons."""
        for idx, btn in enumerate(self._pause_buttons):
            btn.is_focused = idx == self._pause_selected_index

    def _open_pause(self) -> None:
        """Pause gameplay simulation and display the centered pause overlay."""
        self.paused = True
        self._pause_selected_index = 0
        self._sync_pause_focus()

    def _close_pause(self) -> None:
        """Resume gameplay simulation."""
        self.paused = False

    def _restart_mission(self) -> None:
        """Reset all gameplay entities, map, resources, objectives, and timer."""
        self.on_enter(level_id=self.level_id, level_name=self.level_name, reset=True)

    def on_enter(self, **kwargs) -> None:
        """Initialize or reset gameplay session for the selected level."""
        self.level_id = int(kwargs.get("level_id", 1))
        self.level_name = str(kwargs.get("level_name", "SHALLOW DESCENT"))
        self.mission_timer = 0.0
        self._anim_time = 0.0
        self._attack_flash_timer = 0.0
        self.paused = False
        self._pause_selected_index = 0
        self._sync_pause_focus()
        self.adapter = GameplayAdapter(self.level_id, self.level_name)
        self.adapter.reset(self.level_id, self.level_name)
        gmap = self.adapter.game_map
        if gmap is not None:
            self.camera.set_world_bounds(gmap.columns, gmap.rows)
            self.environment.sync_world_bounds(gmap.columns, gmap.rows)
        start_col, start_row = self.adapter.player.position
        self.camera.reset(float(start_col), float(start_row))

    def finish_mission(self, success: bool, reason: str | None = None) -> None:
        """Transition to ResultScreen carrying actual session telemetry."""
        snap = self.adapter.get_snapshot()
        self.screen_manager.set_screen(
            "result",
            success=success,
            level_id=self.level_id,
            level_name=self.level_name,
            duration_seconds=self.mission_timer,
            research_data=(snap.research_data_collected, snap.research_data_total),
            researchers_rescued=(snap.researchers_rescued, snap.researchers_total),
            hull=snap.hull,
            oxygen=snap.oxygen,
            battery=snap.battery,
            score=snap.score,
            reason=reason or snap.failure_reason,
        )

    # ------------------------------------------------------------------
    # Event Handling & Update Loop
    # ------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        """Route input to Pause Overlay or active submarine controls."""
        if self.paused:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self._close_pause()
                    return
                if event.key == pygame.K_UP:
                    self._pause_selected_index = (
                        self._pause_selected_index - 1
                    ) % len(self._pause_buttons)
                    self._sync_pause_focus()
                    return
                if event.key == pygame.K_DOWN:
                    self._pause_selected_index = (
                        self._pause_selected_index + 1
                    ) % len(self._pause_buttons)
                    self._sync_pause_focus()
                    return
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self._pause_buttons[self._pause_selected_index].trigger()
                    return

            if event.type == pygame.MOUSEMOTION:
                for idx, btn in enumerate(self._pause_buttons):
                    if btn.is_hovered(event.pos):
                        if self._pause_selected_index != idx:
                            self._pause_selected_index = idx
                            self._sync_pause_focus()
                        break

            for btn in self._pause_buttons:
                if btn.handle_event(event):
                    break
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._open_pause()
                return
            if event.key == pygame.K_m:
                self.show_tactical_map = not self.show_tactical_map
                return

        if self.hud_pause_button.handle_event(event):
            return

        self.adapter.handle_event(event)

    def update(self, delta_time: float) -> None:
        """Update live gameplay systems unless paused; handle win/loss transitions."""
        if self.paused:
            for btn in self._pause_buttons:
                btn.update(delta_time)
            return

        self._anim_time += delta_time
        self.hud_pause_button.update(delta_time)
        self.mission_timer += delta_time
        self.environment.update(delta_time)
        self.world_renderer.update(delta_time)

        if self._attack_flash_timer > 0.0:
            self._attack_flash_timer = max(0.0, self._attack_flash_timer - delta_time)

        pressed = pygame.key.get_pressed() if pygame.key.get_focused() else None
        self.adapter.update(delta_time, pressed_keys=pressed)

        for pred in self.adapter.predators:
            if pred.last_attack_hit:
                self._attack_flash_timer = 0.65

        snap = self.adapter.get_snapshot()
        if snap.game_map is not None:
            if (snap.game_map.columns, snap.game_map.rows) != (
                self.camera.world_cols,
                self.camera.world_rows,
            ):
                self.camera.set_world_bounds(snap.game_map.columns, snap.game_map.rows)
                self.environment.sync_world_bounds(
                    snap.game_map.columns, snap.game_map.rows
                )
        if snap.player_visual_pos is not None:
            self.camera.update(
                delta_time,
                snap.player_visual_pos[0],
                snap.player_visual_pos[1],
                snap.player_facing,
            )

        if snap.outcome == "complete":
            self.finish_mission(success=True)
        elif snap.outcome == "failed":
            self.finish_mission(success=False, reason=snap.failure_reason)

    # ------------------------------------------------------------------
    # PUBG-Style Top HUD & Fullscreen Rendering
    # ------------------------------------------------------------------

    @staticmethod
    def _format_timer(seconds: float) -> str:
        """Format elapsed mission seconds as MM:SS."""
        total = max(0, int(seconds))
        return f"{total // 60:02d}:{total % 60:02d}"

    @staticmethod
    def _heading_label(facing: tuple[int, int]) -> str:
        """Return cardinal compass label matching player grid facing."""
        return {
            (0, -1): "HDG N",
            (1, 0): "HDG E",
            (0, 1): "HDG S",
            (-1, 0): "HDG W",
        }.get(facing, "HDG N")

    def _derive_threat_badge(self, snap: GameplaySnapshot) -> tuple[str, str, tuple[int, int, int], bool]:
        """Map actual Predator state across all predators to truthful PUBG-style threat readout."""
        if not snap.predators:
            return "CLEAR", "NO HOSTILES", settings.UI_HOVER_ACCENT, False

        ppos = snap.player_pos or snap.predators[0].position
        best = max(
            snap.predators,
            key=lambda pr: (
                bool(pr.last_attack_hit),
                pr.state == "CHASE",
                -pr._euclidean_distance(pr.position, ppos),
            ),
        )
        dist = best._euclidean_distance(best.position, ppos)
        if self._attack_flash_timer > 0.0 or best.last_attack_hit:
            return "ATTACKING", f"HULL IMPACT ({dist:.1f}m)", (216, 108, 96), True
        if best.state == "CHASE":
            return "CHASING", f"HOSTILE PURSUIT ({dist:.1f}m)", (216, 114, 102), True
        if dist <= best.LOSE_INTEREST_RANGE:
            return "DETECTED", f"CONTACT ({dist:.1f}m)", settings.UI_SECONDARY_TEXT, True
        if best.state == "RETURN":
            return "PATROL", "RETURNING SECTOR", settings.UI_HOVER_ACCENT, False
        return "CLEAR", "PATROL CLEAR", settings.UI_HOVER_ACCENT, False

    def _render_cached(
        self, font_key: str, text: str, color: tuple[int, int, int]
    ) -> pygame.Surface:
        """Render HUD text via bounded cache to avoid redundant glyph rasterization."""
        key = (font_key, text, color)
        if key not in self._text_cache:
            if len(self._text_cache) > 256:
                self._text_cache.clear()
            self._text_cache[key] = self.fonts[font_key].render(text, True, color)
        return self._text_cache[key]

    def _draw_top_hud_row1(
        self, surface: pygame.Surface, snap: GameplaySnapshot
    ) -> None:
        """Render Row 1: Branding/Level (L), Timer/Status (C), Heading/Pause (R)."""
        surface.blit(self._hud_panels_backdrop, (0, 0))
        rect = self._row1_rect

        # Left: TITAN: DEEP DIVE + Level name
        brand = self._render_cached("hud_title", "TITAN: DEEP DIVE", settings.UI_TITLE_TEXT)
        surface.blit(brand, (rect.x + 14, rect.centery - brand.get_height() // 2))
        lvl = self._render_cached(
            "hud_sub",
            f"LVL {snap.level_id:02d}  ·  {snap.level_name}",
            settings.UI_HOVER_ACCENT,
        )
        lvl_x = rect.x + 24 + brand.get_width()
        if lvl_x + lvl.get_width() < rect.centerx - 120:
            surface.blit(lvl, (lvl_x, rect.centery - lvl.get_height() // 2))

        # Center: Mission Timer + Live Status Pill
        _, _, _, threat_danger = self._derive_threat_badge(snap)
        if self.paused:
            status_text, status_col = "PAUSED", settings.UI_BODY_TEXT
        elif snap.can_extract:
            status_text, status_col = "EXTRACT READY", settings.UI_HOVER_ACCENT
        elif threat_danger or snap.predator_danger:
            status_text, status_col = "THREAT ALERT", (216, 114, 102)
        else:
            status_text, status_col = "ACTIVE DIVE", settings.UI_HOVER_ACCENT

        timer_s = self._render_cached(
            "timer", self._format_timer(self.mission_timer), settings.UI_TITLE_TEXT
        )
        stat_s = self._render_cached("hud_sub", f"·  {status_text}", status_col)
        total_cw = timer_s.get_width() + 10 + stat_s.get_width()
        cx = rect.centerx - total_cw // 2
        surface.blit(timer_s, (cx, rect.centery - timer_s.get_height() // 2))
        surface.blit(
            stat_s, (cx + timer_s.get_width() + 10, rect.centery - stat_s.get_height() // 2)
        )

        # Right: Compass Heading + Pause button
        hdg_text = self._heading_label(snap.player_facing)
        hdg_s = self._render_cached("hud_sub", hdg_text, settings.UI_BODY_TEXT)
        hdg_x = self.hud_pause_button.rect.x - 14 - hdg_s.get_width()
        surface.blit(hdg_s, (hdg_x, rect.centery - hdg_s.get_height() // 2))
        self.hud_pause_button.draw(surface)

    def _draw_bar_card(
        self,
        surface: pygame.Surface,
        key: str,
        label: str,
        value: float,
        icon_tag: str,
    ) -> None:
        """Render a compact horizontal Oxygen, Battery, or Hull progress card."""
        rect, _ = self._hud_cards[key]

        pct = max(0.0, min(100.0, float(value)))
        is_low = pct <= 25.0
        bar_col = (198, 108, 94) if is_low else settings.UI_HOVER_ACCENT
        val_col = (224, 138, 122) if is_low else settings.UI_PRIMARY_TEXT

        # Tiny icon badge + label + numeric %
        pygame.draw.circle(surface, bar_col, (rect.x + 14, rect.y + 14), 4)
        lbl_s = self._render_cached("card_head", label, settings.UI_BODY_TEXT)
        surface.blit(lbl_s, (rect.x + 24, rect.y + 6))

        val_s = self._render_cached("card_val", f"{int(round(pct))}%", val_col)
        surface.blit(val_s, (rect.right - 12 - val_s.get_width(), rect.y + 5))

        # Horizontal bar
        bar_rect = pygame.Rect(rect.x + 12, rect.y + 27, rect.width - 24, 8)
        pygame.draw.rect(surface, (*settings.UI_PANEL, 210), bar_rect, border_radius=4)
        fill_w = int((bar_rect.width - 2) * (pct / 100.0))
        if fill_w > 0:
            pygame.draw.rect(
                surface,
                bar_col,
                (bar_rect.x + 1, bar_rect.y + 1, fill_w, bar_rect.height - 2),
                border_radius=3,
            )
        pygame.draw.rect(surface, settings.UI_MUTED_BORDER, bar_rect, width=1, border_radius=4)

    def _draw_top_hud_row2(
        self, surface: pygame.Surface, snap: GameplaySnapshot
    ) -> None:
        """Render Row 2: 6 compact horizontal HUD modules across top edge."""
        self._draw_bar_card(surface, "oxygen", "OXYGEN", snap.oxygen, "O2")
        self._draw_bar_card(surface, "battery", "BATTERY", snap.battery, "BT")
        self._draw_bar_card(surface, "hull", "HULL", snap.hull, "HP")

        # 4. Sonar compact card
        s_rect, _ = self._hud_cards["sonar"]
        sonar_ready = "READY" in snap.sonar_status or "SCAN:" in snap.sonar_status
        s_dot = settings.UI_HOVER_ACCENT if sonar_ready else settings.UI_SECONDARY_TEXT
        pygame.draw.circle(surface, s_dot, (s_rect.x + 14, s_rect.y + 14), 4)
        surface.blit(
            self._render_cached("card_head", "SONAR (-8%)", settings.UI_BODY_TEXT),
            (s_rect.x + 24, s_rect.y + 6),
        )
        short_sonar = snap.sonar_status.replace(" (PRESS SPACE)", "")
        if len(short_sonar) > 22:
            short_sonar = short_sonar[:20] + ".."
        surface.blit(
            self._render_cached("card_val", short_sonar, settings.UI_PRIMARY_TEXT),
            (s_rect.x + 12, s_rect.y + 23),
        )

        # 5. Objectives compact card
        o_rect, _ = self._hud_cards["objectives"]
        data_ok = snap.research_data_collected >= snap.research_data_total
        res_ok = snap.researchers_rescued >= snap.researchers_total
        ext_col = settings.UI_HOVER_ACCENT if snap.can_extract else settings.UI_BODY_TEXT

        line1 = (
            f"DATA {snap.research_data_collected}/{snap.research_data_total}   ·   "
            f"CREW {snap.researchers_rescued}/{snap.researchers_total}"
        )
        line2 = (
            "EXTRACTION: OPEN" if snap.can_extract else "EXTRACTION: LOCKED"
        )
        c1 = settings.UI_HOVER_ACCENT if (data_ok and res_ok) else settings.UI_PRIMARY_TEXT
        surface.blit(
            self._render_cached("card_val", line1, c1),
            (o_rect.x + 12, o_rect.y + 5),
        )
        surface.blit(
            self._render_cached("card_head", line2, ext_col),
            (o_rect.x + 12, o_rect.y + 24),
        )

        # 6. Threat Monitor compact card
        t_rect, _ = self._hud_cards["threat"]
        badge, detail, dot_col, danger = self._derive_threat_badge(snap)
        pygame.draw.circle(surface, dot_col, (t_rect.x + 14, t_rect.y + 14), 4)
        surface.blit(
            self._render_cached("card_head", f"THREAT · {badge}", settings.UI_BODY_TEXT),
            (t_rect.x + 24, t_rect.y + 6),
        )
        surface.blit(
            self._render_cached(
                "card_val", detail, settings.UI_PRIMARY_TEXT if danger else settings.UI_BODY_TEXT
            ),
            (t_rect.x + 12, t_rect.y + 23),
        )

    def _draw_tactical_map_safely(
        self, surface: pygame.Surface, snap: GameplaySnapshot
    ) -> None:
        """Render M-toggle mini-map safely below the top HUD when enabled."""
        if not self.show_tactical_map or snap.game_map is None:
            return
        # Offset world_renderer tactical map cleanly below _hud_bottom
        orig_y = self.world_renderer.viewport_rect.y
        self.world_renderer.viewport_rect = pygame.Rect(
            0, self._hud_bottom, self._win_size[0], max(200, self._win_size[1] - self._hud_bottom)
        )
        self.world_renderer._draw_tactical_map(surface, snap.game_map, snap)
        self.world_renderer.viewport_rect = self._viewport_rect

    def _draw_persistent_minimap(
        self, surface: pygame.Surface, snap: GameplaySnapshot
    ) -> None:
        """Render a small persistent known-map panel below the top HUD."""
        if snap.game_map is None:
            return
        orig_rect = self.world_renderer.viewport_rect
        minimap_rect = pygame.Rect(
            14,
            self._hud_bottom + 10,
            min(260, max(220, self._win_size[0] // 5)),
            min(200, max(150, self._win_size[1] // 5)),
        )
        self.world_renderer.viewport_rect = minimap_rect
        self.world_renderer._draw_tactical_map(surface, snap.game_map, snap)
        self.world_renderer.viewport_rect = orig_rect

    def _draw_objective_guidance(
        self, surface: pygame.Surface, snap: GameplaySnapshot
    ) -> None:
        """Draw real next-objective guidance from known logical map coordinates."""
        rect = pygame.Rect(14, self._win_size[1] - 150, 318, 72)
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (*settings.UI_PANEL, 205), panel.get_rect(), border_radius=12)
        pygame.draw.rect(
            panel,
            (*settings.UI_HOVER_ACCENT, 205),
            panel.get_rect(),
            width=1,
            border_radius=12,
        )

        if snap.next_objective_label and snap.next_objective_direction:
            label = f"NEXT OBJECTIVE: {snap.next_objective_label}"
            detail = (
                f"DIRECTION: {snap.next_objective_direction}   "
                f"DISTANCE: {snap.next_objective_distance} CELLS"
            )
        else:
            label = "NEXT OBJECTIVE"
            detail = "NO KNOWN OBJECTIVE. USE SONAR TO EXPLORE."

        label_surf = self._render_cached("card_head", label, settings.UI_HOVER_ACCENT)
        detail_surf = self._render_cached("card_val", detail, settings.UI_PRIMARY_TEXT)
        panel.blit(label_surf, (12, 10))
        panel.blit(detail_surf, (12, 34))
        surface.blit(panel, rect.topleft)

    def _draw_bottom_overlays(
        self, surface: pygame.Surface, snap: GameplaySnapshot
    ) -> None:
        """Draw contextual prompt/feedback pill and compact bottom control hints."""
        win_w, win_h = self._win_size

        banner_msg = snap.feedback_message or snap.interaction_prompt
        if banner_msg:
            msg_surf = self.fonts["hud_sub"].render(
                banner_msg, True, settings.UI_PRIMARY_TEXT
            )
            pill_w = min(win_w - 40, msg_surf.get_width() + 42)
            pill_h = 34
            pill_rect = pygame.Rect(
                win_w // 2 - pill_w // 2, win_h - 68, pill_w, pill_h
            )
            pill_surf = pygame.Surface((pill_w, pill_h), pygame.SRCALPHA)
            pygame.draw.rect(
                pill_surf, (*settings.UI_PANEL, 215), (0, 0, pill_w, pill_h), border_radius=12
            )
            pygame.draw.rect(
                pill_surf,
                (*settings.UI_HOVER_ACCENT, 225),
                (0, 0, pill_w, pill_h),
                width=1,
                border_radius=12,
            )
            pill_surf.blit(msg_surf, msg_surf.get_rect(center=(pill_w // 2, pill_h // 2)))
            surface.blit(pill_surf, pill_rect.topleft)

        hint_text = (
            "WASD / ARROWS: MOVE   ·   E: INTERACT   ·   SPACE: SONAR   ·   "
            "M: MAP   ·   F11: FULLSCREEN   ·   ESC: PAUSE"
        )
        hint_s = self.fonts["small"].render(hint_text, True, settings.UI_BODY_TEXT)
        bg_w = min(win_w - 28, hint_s.get_width() + 30)
        bg_rect = pygame.Rect(win_w // 2 - bg_w // 2, win_h - 26, bg_w, 20)
        hint_bg = pygame.Surface((bg_w, 20), pygame.SRCALPHA)
        pygame.draw.rect(hint_bg, (8, 22, 30, 155), (0, 0, bg_w, 20), border_radius=8)
        surface.blit(hint_bg, bg_rect.topleft)
        surface.blit(hint_s, hint_s.get_rect(center=bg_rect.center))

    def _draw_pause_overlay(self, surface: pygame.Surface) -> None:
        """Render centered MISSION PAUSED modal over the full-screen gameplay world."""
        surface.blit(self._pause_veil, (0, 0))
        rect = self._pause_card_rect
        surface.blit(self._pause_card_panel, (rect.x - 8, rect.y - 8))

        title = self.fonts["pause_title"].render(
            "MISSION PAUSED", True, settings.UI_TITLE_TEXT
        )
        surface.blit(title, title.get_rect(centerx=rect.centerx, top=rect.y + 30))

        sub = self.fonts["hud_sub"].render(
            self.level_name, True, settings.UI_HOVER_ACCENT
        )
        surface.blit(sub, sub.get_rect(centerx=rect.centerx, top=rect.y + 72))

        pygame.draw.line(
            surface,
            (*settings.UI_MUTED_BORDER, 150),
            (rect.x + 42, rect.y + 104),
            (rect.right - 42, rect.y + 104),
            1,
        )

        for btn in self._pause_buttons:
            btn.draw(surface)

    def draw(self, surface: pygame.Surface) -> None:
        """Render full-screen 2.5D world, PUBG top HUD, overlays, and pause screen."""
        win_w, win_h = surface.get_size()
        if (win_w, win_h) != self._win_size:
            self._rebuild_layout(win_w, win_h)

        snap = self.adapter.get_snapshot()

        # 1. Edge-to-edge 2.5D underwater world (without drawing map overlay above HUD)
        self.world_renderer.render(
            surface,
            self.camera,
            self.environment,
            snap,
            show_tactical_map=False,
        )

        # 2. Compact 2-row PUBG-style top HUD
        self._draw_top_hud_row1(surface, snap)
        self._draw_top_hud_row2(surface, snap)

        # 2b. Persistent known-terrain minimap and real objective guidance
        self._draw_persistent_minimap(surface, snap)
        self._draw_objective_guidance(surface, snap)

        # 3. Optional M tactical grid map anchored safely below top HUD
        self._draw_tactical_map_safely(surface, snap)

        # 4. Contextual interaction prompt pill & compact control footer
        self._draw_bottom_overlays(surface, snap)

        # 5. Pause overlay
        if self.paused:
            self._draw_pause_overlay(surface)
