"""
Mission result screen module for TITAN: Deep Dive.

Displays MISSION COMPLETE or MISSION FAILED summaries using the official
rounded Deep Teal glass theme, actual mission statistics from the completed
gameplay session, and REPLAY MISSION / LEVEL SELECTION / MAIN MENU navigation.
"""

import pygame

import settings
from screens.base_screen import BaseScreen
from utils.button import Button
from utils.ui_theme import (
    build_glass_panel,
    load_underwater_background,
    load_ui_font,
)


class ResultScreen(BaseScreen):
    """Displays mission completion or failure summary and post-mission actions."""

    def __init__(self, screen_manager) -> None:
        """Initialize background, fonts, statistics card, and navigation buttons."""
        super().__init__(screen_manager)

        self.fonts = {
            "heading": load_ui_font(("georgia", "segoe ui"), 38, bold=True),
            "subtitle": load_ui_font(("segoe ui semibold", "segoe ui"), 15, bold=False),
            "card_title": load_ui_font(("georgia", "segoe ui"), 20, bold=True),
            "stat_label": load_ui_font(("segoe ui semilight", "segoe ui"), 14, bold=False),
            "stat_value": load_ui_font(("segoe ui semibold", "segoe ui"), 17, bold=False),
            "badge": load_ui_font(("segoe ui semibold", "segoe ui"), 13, bold=False),
            "button": load_ui_font(("segoe ui semibold", "segoe ui"), 15, bold=False),
            "hint": load_ui_font(("segoe ui semibold", "segoe ui"), 12, bold=False),
        }

        self._background_surface = load_underwater_background(veil_alpha=132)

        # Result state populated via on_enter(**kwargs)
        self.success: bool = True
        self._anim_time: float = 0.0
        self.level_id: int = 1
        self.level_name: str = "SHALLOW DESCENT"
        self.duration_seconds: float = 0.0
        self.research_data = None
        self.researchers_rescued = None
        self.hull: float | None = None
        self.oxygen: float | None = None
        self.battery: float | None = None
        self.score: int | None = None
        self.reason: str | None = None

        # Pre-render compact/medium/extended glass panels so bottom spacing fits tightly
        self._card_panels: dict[tuple[int, bool], pygame.Surface] = {}
        for h_val in (306, 340, 384):
            self._card_panels[(h_val, True)] = build_glass_panel(
                740,
                h_val,
                fill_alpha=116,
                border_color=settings.UI_HOVER_ACCENT,
                glow=True,
            )
            self._card_panels[(h_val, False)] = build_glass_panel(
                740,
                h_val,
                fill_alpha=122,
                border_color=settings.UI_MUTED_BORDER,
                glow=False,
            )
        self._card_rect = pygame.Rect(230, 210, 740, 306)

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
        btn_kwargs = {
            "font": self.fonts["button"],
            "normal_color": (*panel_rgb, 118),
            "hover_color": (*hover_rgb, 154),
            "text_color": settings.UI_PRIMARY_TEXT,
            "border_color": (*settings.UI_MUTED_BORDER, 185),
            "hover_border_color": (*settings.UI_HOVER_ACCENT, 235),
            "click_color": (*press_rgb, 172),
            "accent_color": settings.UI_HOVER_ACCENT,
            "border_radius": 14,
        }

        self.buttons = [
            Button(
                rect=pygame.Rect(186, 634, 256, 48),
                label="REPLAY MISSION",
                callback=self._replay_mission,
                **btn_kwargs,
            ),
            Button(
                rect=pygame.Rect(472, 634, 256, 48),
                label="LEVEL SELECTION",
                callback=lambda: self.screen_manager.set_screen("level_select"),
                **btn_kwargs,
            ),
            Button(
                rect=pygame.Rect(758, 634, 256, 48),
                label="MAIN MENU",
                callback=lambda: self.screen_manager.set_screen("menu"),
                **btn_kwargs,
            ),
        ]
        self.selected_index = 0
        self._sync_focus()
        self._recompute_layout()

    def _recompute_layout(self) -> None:
        """Fit statistics panel height snugly to actual stat rows and center vertically."""
        rows = self._build_stat_rows()
        num_stat_rows = (len(rows) + 1) // 2
        has_reason = bool(not self.success and self.reason)
        if num_stat_rows <= 3 and not has_reason:
            card_h = 306
        elif num_stat_rows <= 3 or not has_reason:
            card_h = 340
        else:
            card_h = 384

        # Center stats card + button row comfortably inside y=170..735 band
        btn_gap = 34
        btn_h = 48
        block_h = card_h + btn_gap + btn_h
        card_top = max(168, 166 + (565 - block_h) // 2)
        self._card_rect = pygame.Rect(230, card_top, 740, card_h)
        btn_y = self._card_rect.bottom + btn_gap
        btn_xs = (186, 472, 758)
        for btn, bx in zip(self.buttons, btn_xs):
            btn.rect = pygame.Rect(bx, btn_y, 256, btn_h)

    def _sync_focus(self) -> None:
        """Synchronize keyboard focus across the three action buttons."""
        for idx, btn in enumerate(self.buttons):
            btn.is_focused = idx == self.selected_index

    def _replay_mission(self) -> None:
        """Start a fresh gameplay instance of the completed/failed level."""
        self.screen_manager.set_screen(
            "gameplay",
            level_id=self.level_id,
            level_name=self.level_name,
            reset=True,
        )

    def on_enter(self, **kwargs) -> None:
        """Populate mission outcome and authentic session statistics."""
        self._anim_time = 0.0
        self.success = bool(kwargs.get("success", True))
        self.level_id = int(kwargs.get("level_id", 1))
        self.level_name = str(kwargs.get("level_name", "SHALLOW DESCENT"))
        self.duration_seconds = float(kwargs.get("duration_seconds", 0.0))
        self.research_data = kwargs.get("research_data")
        self.researchers_rescued = kwargs.get("researchers_rescued")
        self.hull = kwargs.get("hull")
        self.oxygen = kwargs.get("oxygen")
        self.battery = kwargs.get("battery")
        self.score = kwargs.get("score")
        self.reason = kwargs.get("reason")
        self.selected_index = 0
        self._sync_focus()
        self._recompute_layout()

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle keyboard navigation and action buttons."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT:
                self.selected_index = (self.selected_index - 1) % len(self.buttons)
                self._sync_focus()
                return
            if event.key == pygame.K_RIGHT:
                self.selected_index = (self.selected_index + 1) % len(self.buttons)
                self._sync_focus()
                return
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.buttons[self.selected_index].trigger()
                return
            if event.key == pygame.K_ESCAPE:
                self.screen_manager.set_screen("menu")
                return

        if event.type == pygame.MOUSEMOTION:
            for idx, btn in enumerate(self.buttons):
                if btn.is_hovered(event.pos):
                    if self.selected_index != idx:
                        self.selected_index = idx
                        self._sync_focus()
                    break

        for btn in self.buttons:
            if btn.handle_event(event):
                break

    def update(self, delta_time: float) -> None:
        """Animate hover transitions for result screen buttons."""
        self._anim_time += delta_time
        for btn in self.buttons:
            btn.update(delta_time)

    # ------------------------------------------------------------------
    # Helpers & Rendering
    # ------------------------------------------------------------------

    @staticmethod
    def _format_duration(seconds: float) -> str:
        """Format duration seconds as MM:SS."""
        total = max(0, int(seconds))
        return f"{total // 60:02d}:{total % 60:02d}"

    @staticmethod
    def _format_pair_or_value(value, unit: str = "") -> str:
        """Format scalar, (current, total) pair, or unavailable value honestly."""
        if value is None:
            return "Unavailable"
        if isinstance(value, (tuple, list)) and len(value) >= 2:
            return f"{value[0]} / {value[1]}"
        if isinstance(value, float):
            return f"{int(round(value))}{unit}"
        return f"{value}{unit}"

    def _build_stat_rows(self) -> list[tuple[str, str]]:
        """Assemble authentic statistics rows from the mission session."""
        rows = [
            ("Mission Duration", self._format_duration(self.duration_seconds)),
            ("Research Data Collected", self._format_pair_or_value(self.research_data)),
            ("Researchers Rescued", self._format_pair_or_value(self.researchers_rescued)),
            ("Final Hull Integrity", self._format_pair_or_value(self.hull, "%")),
            ("Final Oxygen", self._format_pair_or_value(self.oxygen, "%")),
            ("Final Battery", self._format_pair_or_value(self.battery, "%")),
        ]
        if self.score is not None:
            rows.append(("Mission Score", str(self.score)))
        return rows

    def draw_background(self, surface: pygame.Surface) -> bool:
        """Render cover-fitted underwater background across the full surface."""
        size = surface.get_size()
        if size == (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT):
            surface.blit(self._background_surface, (0, 0))
        else:
            surface.blit(load_underwater_background(veil_alpha=132, size=size), (0, 0))
        return True

    def draw_foreground(self, surface: pygame.Surface) -> None:
        """Render the Mission Result statistics card and action buttons."""
        center_x = settings.WINDOW_WIDTH // 2
        pulse = 0.5 + 0.5 * pygame.math.Vector2(
            1.0, 0.0
        ).rotate(self._anim_time * 32.0).x
        outcome_color = (
            settings.UI_HOVER_ACCENT if self.success else (216, 108, 96)
        )
        pygame.draw.circle(
            surface,
            (*outcome_color, 70),
            (center_x, 34),
            int(18 + 8 * pulse),
            2,
        )

        heading = "MISSION COMPLETE" if self.success else "MISSION FAILED"
        subtitle = (
            "EXPEDITION SUCCESSFULLY COMPLETED"
            if self.success
            else "EXPEDITION TERMINATED"
        )
        sub_color = (
            settings.UI_HOVER_ACCENT if self.success else settings.UI_BODY_TEXT
        )

        h_surf = self.fonts["heading"].render(heading, True, settings.UI_TITLE_TEXT)
        h_rect = h_surf.get_rect(centerx=center_x, top=48)
        surface.blit(h_surf, h_rect)

        s_surf = self.fonts["subtitle"].render(subtitle, True, sub_color)
        s_rect = s_surf.get_rect(centerx=center_x, top=h_rect.bottom + 8)
        surface.blit(s_surf, s_rect)

        # Separator
        sep_y = s_rect.bottom + 16
        pygame.draw.line(
            surface, settings.UI_MUTED_BORDER, (center_x - 240, sep_y), (center_x + 240, sep_y), 1
        )
        accent_line_color = (
            settings.UI_HOVER_ACCENT if self.success else settings.UI_MUTED_BORDER
        )
        pygame.draw.line(
            surface, accent_line_color, (center_x - 58, sep_y), (center_x + 58, sep_y), 2
        )

        # Central statistics card sized cleanly around the actual stat grid
        card_panel = self._card_panels[(self._card_rect.height, self.success)]
        surface.blit(card_panel, (self._card_rect.x - 8, self._card_rect.y - 8))

        # Card top bar: Level title & status pill
        lvl_surf = self.fonts["card_title"].render(
            f"LEVEL 0{self.level_id}: {self.level_name}", True, settings.UI_TITLE_TEXT
        )
        surface.blit(lvl_surf, (self._card_rect.x + 28, self._card_rect.y + 22))

        badge_text = "COMPLETED" if self.success else "FAILED"
        badge_fg = settings.UI_PRIMARY_TEXT if self.success else settings.UI_LOCKED
        badge_border = (
            settings.UI_HOVER_ACCENT if self.success else settings.UI_LOCKED
        )
        badge_surf = self.fonts["badge"].render(badge_text, True, badge_fg)
        badge_rect = pygame.Rect(
            self._card_rect.right - 28 - (badge_surf.get_width() + 26),
            self._card_rect.y + 20,
            badge_surf.get_width() + 26,
            28,
        )
        pygame.draw.rect(surface, (*settings.UI_PANEL, 185), badge_rect, border_radius=8)
        pygame.draw.rect(
            surface, badge_border, badge_rect, width=1, border_radius=8
        )
        surface.blit(badge_surf, badge_surf.get_rect(center=badge_rect.center))

        # Optional failure reason provided by game system
        stats_top = self._card_rect.y + 72
        if not self.success and self.reason:
            reason_surf = self.fonts["stat_label"].render(
                f"Cause: {self.reason}", True, settings.UI_SECONDARY_TEXT
            )
            surface.blit(reason_surf, (self._card_rect.x + 28, stats_top))
            stats_top += 34

        # Stat tiles arranged cleanly in a 2-column grid
        rows = self._build_stat_rows()
        tile_w = 326
        tile_h = 58
        col_gap = 32
        row_gap = 12
        start_x = self._card_rect.x + 28

        for idx, (label, val) in enumerate(rows):
            col = idx % 2
            row = idx // 2
            tx = start_x + col * (tile_w + col_gap)
            ty = stats_top + row * (tile_h + row_gap)
            tile_rect = pygame.Rect(tx, ty, tile_w, tile_h)
            pygame.draw.rect(
                surface, (*settings.UI_PANEL, 150), tile_rect, border_radius=12
            )
            pygame.draw.rect(
                surface,
                (*settings.UI_MUTED_BORDER, 150),
                tile_rect,
                width=1,
                border_radius=12,
            )
            surface.blit(
                self.fonts["stat_label"].render(label, True, settings.UI_BODY_TEXT),
                (tx + 16, ty + 8),
            )
            val_color = (
                settings.UI_LOCKED if val == "Unavailable" else settings.UI_PRIMARY_TEXT
            )
            surface.blit(
                self.fonts["stat_value"].render(val, True, val_color),
                (tx + 16, ty + 29),
            )

        for btn in self.buttons:
            btn.draw(surface)

        hint = self.fonts["hint"].render(
            "LEFT / RIGHT: SELECT ACTION   |   ENTER: CONFIRM   |   ESC: MAIN MENU",
            True,
            settings.UI_BODY_TEXT,
        )
        surface.blit(
            hint,
            hint.get_rect(
                centerx=center_x, bottom=settings.WINDOW_HEIGHT - 12
            ),
        )

    def draw(self, surface: pygame.Surface) -> None:
        """Render the complete Mission Result screen."""
        self.draw_background(surface)
        self.draw_foreground(surface)
