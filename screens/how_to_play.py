"""
How to Play screen module for TITAN: Deep Dive.

Presents the mission overview, currently supported controls, survival systems,
mission objectives, and live AI algorithm integration status using the official
underwater rounded glass UI theme.
"""

import pygame

import settings
from screens.base_screen import BaseScreen
from screens.integrations import AlgorithmAdapter, GameplayAdapter
from utils.button import Button
from utils.ui_theme import (
    build_glass_panel,
    draw_screen_header,
    load_underwater_background,
    load_ui_font,
    wrap_text,
)


class HowToPlayScreen(BaseScreen):
    """Informational briefing screen explaining TITAN systems and controls."""

    def __init__(self, screen_manager) -> None:
        """Initialize background, fonts, glass cards, and navigation buttons."""
        super().__init__(screen_manager)

        self.fonts = {
            "header": load_ui_font(("georgia", "segoe ui"), 32, bold=True),
            "subtitle": load_ui_font(("segoe ui semilight", "segoe ui"), 15, bold=False),
            "card_title": load_ui_font(("georgia", "segoe ui"), 18, bold=True),
            "label": load_ui_font(("segoe ui semibold", "segoe ui"), 14, bold=False),
            "body": load_ui_font(("segoe ui semilight", "segoe ui"), 14, bold=False),
            "small": load_ui_font(("segoe ui semibold", "segoe ui"), 12, bold=False),
            "button": load_ui_font(("segoe ui semibold", "segoe ui"), 15, bold=False),
        }

        self._background_surface = load_underwater_background(veil_alpha=126)
        self._gameplay_adapter = GameplayAdapter()
        self._algorithm_adapter = AlgorithmAdapter()

        # Pre-rendered rounded glass cards (zero per-frame surface allocations)
        self._cards = {
            "overview": (pygame.Rect(52, 148, 532, 148), build_glass_panel(532, 148)),
            "controls": (pygame.Rect(52, 310, 532, 178), build_glass_panel(532, 178)),
            "ai": (pygame.Rect(52, 502, 532, 190), build_glass_panel(532, 190)),
            "systems": (pygame.Rect(616, 148, 532, 258), build_glass_panel(532, 258)),
            "objectives": (pygame.Rect(616, 422, 532, 270), build_glass_panel(532, 270)),
        }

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

        button_kwargs = {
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

        self.back_button = Button(
            rect=pygame.Rect(324, 716, 256, 46),
            label="BACK TO MAIN MENU",
            callback=lambda: self.screen_manager.set_screen("menu"),
            **button_kwargs,
        )
        self.start_button = Button(
            rect=pygame.Rect(620, 716, 256, 46),
            label="START EXPEDITION",
            callback=lambda: self.screen_manager.set_screen("level_select"),
            **button_kwargs,
        )
        self.buttons = [self.back_button, self.start_button]
        self.selected_index = 0
        self._sync_focus()

        # Pre-wrap mission overview text
        self._overview_lines = wrap_text(
            self.fonts["body"],
            "You pilot an experimental submarine through dangerous underwater "
            "environments. Explore the trench, locate stranded researchers, "
            "collect research data, manage submarine resources, avoid predators, "
            "and reach the extraction point safely.",
            532 - 44,
        )

    def _sync_focus(self) -> None:
        """Keep keyboard focus synchronized across the two navigation buttons."""
        for idx, btn in enumerate(self.buttons):
            btn.is_focused = idx == self.selected_index

    def on_enter(self, **kwargs) -> None:
        """Refresh adapter status and reset button focus on screen entry."""
        self._gameplay_adapter = GameplayAdapter()
        self._algorithm_adapter = AlgorithmAdapter()
        self.selected_index = 0
        self._sync_focus()

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle keyboard and mouse navigation."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LEFT, pygame.K_UP):
                self.selected_index = (self.selected_index - 1) % len(self.buttons)
                self._sync_focus()
                return
            if event.key in (pygame.K_RIGHT, pygame.K_DOWN):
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
        """Animate hover transitions for screen navigation buttons."""
        for btn in self.buttons:
            btn.update(delta_time)

    # ------------------------------------------------------------------
    # Card Section Renderers
    # ------------------------------------------------------------------

    def _draw_card_header(
        self, surface: pygame.Surface, rect: pygame.Rect, title: str
    ) -> int:
        """Draw a card's Georgia title and divider, returning content start Y."""
        title_surf = self.fonts["card_title"].render(title, True, settings.UI_TITLE_TEXT)
        surface.blit(title_surf, (rect.x + 22, rect.y + 16))
        pygame.draw.circle(
            surface,
            settings.UI_HOVER_ACCENT,
            (rect.x + 12, rect.y + 26),
            3,
        )
        div_y = rect.y + 46
        pygame.draw.line(
            surface,
            (*settings.UI_MUTED_BORDER, 130),
            (rect.x + 22, div_y),
            (rect.right - 22, div_y),
            1,
        )
        return div_y + 12

    def _draw_overview_card(self, surface: pygame.Surface) -> None:
        """Render Mission Overview text."""
        rect, panel = self._cards["overview"]
        surface.blit(panel, (rect.x - 8, rect.y - 8))
        y = self._draw_card_header(surface, rect, "MISSION OVERVIEW")
        for line in self._overview_lines:
            surf = self.fonts["body"].render(line, True, settings.UI_BODY_TEXT)
            surface.blit(surf, (rect.x + 22, y))
            y += 22

    def _draw_controls_card(self, surface: pygame.Surface) -> None:
        """Render the exact active gameplay controls supported by GameplayScreen."""
        rect, panel = self._cards["controls"]
        surface.blit(panel, (rect.x - 8, rect.y - 8))
        y = self._draw_card_header(surface, rect, "CONTROLS")

        controls = [
            ("WASD / ARROWS", "Pilot submarine across the trench"),
            ("E", "Collect research data or rescue researcher"),
            ("SPACE", "Emit sonar pulse to reveal area"),
            ("M / F11", "Toggle tactical map or fullscreen"),
            ("ESC", "Pause or resume the current mission"),
        ]

        for key_label, desc in controls:
            key_surf = self.fonts["small"].render(key_label, True, settings.UI_PRIMARY_TEXT)
            cap_w = max(42, key_surf.get_width() + 16)
            cap_rect = pygame.Rect(rect.x + 22, y, cap_w, 20)
            pygame.draw.rect(surface, (*settings.UI_PANEL, 195), cap_rect, border_radius=6)
            pygame.draw.rect(
                surface, (*settings.UI_HOVER_ACCENT, 190), cap_rect, width=1, border_radius=6
            )
            surface.blit(key_surf, key_surf.get_rect(center=cap_rect.center))
            desc_surf = self.fonts["body"].render(desc, True, settings.UI_BODY_TEXT)
            surface.blit(desc_surf, (cap_rect.right + 12, y))
            y += 24

    def _draw_ai_card(self, surface: pygame.Surface) -> None:
        """Render AI search algorithms with truthful availability status."""
        rect, panel = self._cards["ai"]
        surface.blit(panel, (rect.x - 8, rect.y - 8))
        y = self._draw_card_header(surface, rect, "AI AND EXPLORATION")

        intro = (
            "TITAN integrates pathfinding and search algorithms in Architect Mode:"
        )
        surface.blit(
            self.fonts["body"].render(intro, True, settings.UI_BODY_TEXT),
            (rect.x + 22, y),
        )
        y += 24

        for alg in self._algorithm_adapter.algorithms:
            dot_color = (
                settings.UI_HOVER_ACCENT if alg.available else settings.UI_LOCKED
            )
            status = "OPERATIONAL" if alg.available else "PENDING MODULE"
            status_color = (
                settings.UI_HOVER_ACCENT if alg.available else settings.UI_LOCKED
            )
            pygame.draw.circle(surface, dot_color, (rect.x + 28, y + 9), 3)
            name_surf = self.fonts["label"].render(alg.name, True, settings.UI_PRIMARY_TEXT)
            surface.blit(name_surf, (rect.x + 40, y))
            st_surf = self.fonts["small"].render(status, True, status_color)
            surface.blit(st_surf, (rect.right - 22 - st_surf.get_width(), y + 1))
            y += 20

    def _draw_systems_card(self, surface: pygame.Surface) -> None:
        """Render Oxygen, Battery, and Hull Integrity survival explanations."""
        rect, panel = self._cards["systems"]
        surface.blit(panel, (rect.x - 8, rect.y - 8))
        y = self._draw_card_header(surface, rect, "SURVIVAL SYSTEMS")

        systems = [
            (
                "OXYGEN",
                "Represents the submarine's available breathing supply. Monitor closely during exploration.",
                0.78,
            ),
            (
                "BATTERY",
                "Represents available submarine power supporting core navigation systems and sonar.",
                0.65,
            ),
            (
                "HULL INTEGRITY",
                "Represents submarine structural condition against hazards and underwater predators.",
                0.88,
            ),
        ]

        for name, desc, fill_ratio in systems:
            title_surf = self.fonts["label"].render(name, True, settings.UI_PRIMARY_TEXT)
            surface.blit(title_surf, (rect.x + 22, y))

            # Clean visual indicator bar beside the system name
            bar_rect = pygame.Rect(rect.right - 152, y + 5, 130, 10)
            pygame.draw.rect(surface, (*settings.UI_PANEL, 200), bar_rect, border_radius=5)
            fill_w = int((bar_rect.width - 2) * fill_ratio)
            pygame.draw.rect(
                surface,
                settings.UI_HOVER_ACCENT,
                (bar_rect.x + 1, bar_rect.y + 1, fill_w, bar_rect.height - 2),
                border_radius=4,
            )
            pygame.draw.rect(
                surface,
                (*settings.UI_MUTED_BORDER, 165),
                bar_rect,
                width=1,
                border_radius=5,
            )

            y += 22
            for line in wrap_text(self.fonts["body"], desc, rect.width - 44):
                surf = self.fonts["body"].render(line, True, settings.UI_BODY_TEXT)
                surface.blit(surf, (rect.x + 22, y))
                y += 19
            y += 8

    def _draw_objectives_card(self, surface: pygame.Surface) -> None:
        """Render the six core mission objectives."""
        rect, panel = self._cards["objectives"]
        surface.blit(panel, (rect.x - 8, rect.y - 8))
        y = self._draw_card_header(surface, rect, "MISSION OBJECTIVES")

        objectives = [
            "Explore the dark underwater trench map.",
            "Use sonar to reveal nearby hidden pathways.",
            "Collect valuable research data caches.",
            "Locate and rescue stranded researchers.",
            "Avoid underwater predators and terrain hazards.",
            "Return safely to the extraction point.",
        ]

        for item in objectives:
            pygame.draw.circle(
                surface, settings.UI_HOVER_ACCENT, (rect.x + 28, y + 10), 4
            )
            surf = self.fonts["body"].render(item, True, settings.UI_BODY_TEXT)
            surface.blit(surf, (rect.x + 44, y))
            y += 32

    def _draw_footer_hint(self, surface: pygame.Surface) -> None:
        """Render bottom keyboard hint."""
        hint = self.fonts["small"].render(
            "LEFT / RIGHT: SELECT BUTTON   |   ENTER: CONFIRM   |   ESC: MAIN MENU",
            True,
            settings.UI_BODY_TEXT,
        )
        surface.blit(
            hint,
            hint.get_rect(
                centerx=settings.WINDOW_WIDTH // 2, bottom=settings.WINDOW_HEIGHT - 12
            ),
        )

    def draw_background(self, surface: pygame.Surface) -> bool:
        """Render cover-fitted underwater background across the full surface."""
        size = surface.get_size()
        if size == (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT):
            surface.blit(self._background_surface, (0, 0))
        else:
            surface.blit(load_underwater_background(veil_alpha=126, size=size), (0, 0))
        return True

    def draw_foreground(self, surface: pygame.Surface) -> None:
        """Render How to Play header, briefing cards, buttons, and footer."""
        draw_screen_header(
            surface,
            self.fonts["header"],
            self.fonts["subtitle"],
            "HOW TO PLAY",
            "LEARN THE SYSTEMS. PREPARE FOR THE DEEP.",
            top_y=28,
        )

        self._draw_overview_card(surface)
        self._draw_controls_card(surface)
        self._draw_ai_card(surface)
        self._draw_systems_card(surface)
        self._draw_objectives_card(surface)

        for btn in self.buttons:
            btn.draw(surface)
        self._draw_footer_hint(surface)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the complete How to Play screen."""
        self.draw_background(surface)
        self.draw_foreground(surface)
