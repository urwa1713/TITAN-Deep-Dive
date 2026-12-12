"""
Level selection screen module for TITAN: Deep Dive.

Displays the three expedition levels (Shallow Descent, Abyssal Trench,
and Collapsed Research Zone) as rounded transparent Deep Teal glass cards
using the official TITAN palette (Ice Mist, Pale Seafoam, Sea-Glass Teal,
Ocean Slate, and Deep Teal) and Georgia / Segoe UI typography.
"""

import os
import sys
from typing import Callable
import pygame
from PIL import Image, ImageOps

import settings
from screens.base_screen import BaseScreen
from utils.button import Button
from utils.helpers import get_project_root, load_font
from utils.ui_theme import load_underwater_background


def _lerp_rgba(
    color_a: tuple[int, int, int, int],
    color_b: tuple[int, int, int, int],
    factor: float,
) -> tuple[int, int, int, int]:
    """Linearly interpolate between two RGBA colour tuples."""
    clamped = max(0.0, min(1.0, factor))
    return (
        int(color_a[0] + (color_b[0] - color_a[0]) * clamped),
        int(color_a[1] + (color_b[1] - color_a[1]) * clamped),
        int(color_a[2] + (color_b[2] - color_a[2]) * clamped),
        int(color_a[3] + (color_b[3] - color_a[3]) * clamped),
    )


def _wrap_text(
    font: pygame.font.Font, text: str, max_width: int
) -> list[str]:
    """Split text into lines that fit comfortably within max_width pixels."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if font.size(candidate)[0] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


class _LevelCard:
    """Private helper rendering and handling input for one rounded glass mission card."""

    CARD_RADIUS = 16
    SHADOW_PAD = 10

    def __init__(
        self,
        level_number: str,
        level_name: str,
        description: str,
        unlocked: bool,
        rect: pygame.Rect,
        fonts: dict[str, pygame.font.Font],
        on_activate: Callable[[], None],
    ) -> None:
        """Initialize card metadata, layout, fonts, and offscreen glass surface."""
        self.level_number = level_number
        self.level_name = level_name
        self.description = description
        self.unlocked = unlocked
        self.rect = rect
        self.fonts = fonts
        self.on_activate = on_activate

        self.hovered = False
        self.is_focused = False
        self._is_pressed = False
        self._hover_progress = 0.0
        self._click_flash_timer = 0.0

        self._wrapped_title = _wrap_text(
            self.fonts["card_title"], self.level_name, self.rect.width - 48
        )
        self._wrapped_description = _wrap_text(
            self.fonts["body"], self.description, self.rect.width - 48
        )
        self._action_rect = pygame.Rect(
            26, self.rect.height - 76, self.rect.width - 52, 46
        )
        pad = self.SHADOW_PAD * 2
        self._surface = pygame.Surface(
            (self.rect.width + pad, self.rect.height + pad), pygame.SRCALPHA
        )

    def is_hovered(self, mouse_position: tuple[int, int]) -> bool:
        """Return True if the mouse cursor is inside this card."""
        return self.rect.collidepoint(mouse_position)

    def trigger(self) -> None:
        """Activate this card once and show brief click feedback."""
        self._click_flash_timer = 0.14
        self.on_activate()

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle mouse motion and left-click activation for the card."""
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.is_hovered(event.pos)
            return False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.is_hovered(event.pos):
                self._is_pressed = True
            return False

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was_pressed = self._is_pressed
            self._is_pressed = False
            if was_pressed and self.is_hovered(event.pos):
                self.trigger()
                return True
            return False

        return False

    def update(self, delta_time: float) -> None:
        """Smoothly animate hover/focus highlights and click feedback."""
        target = 1.0 if (self.hovered or self.is_focused) else 0.0
        speed = 8.0
        if self._hover_progress < target:
            self._hover_progress = min(target, self._hover_progress + speed * delta_time)
        elif self._hover_progress > target:
            self._hover_progress = max(target, self._hover_progress - speed * delta_time)

        if self._click_flash_timer > 0.0:
            self._click_flash_timer = max(0.0, self._click_flash_timer - delta_time)

    def _draw_lock_icon(
        self, surface: pygame.Surface, center_x: int, top_y: int
    ) -> None:
        """Draw an unlocked or locked padlock symbol using the official palette."""
        if self.unlocked:
            icon_color = settings.UI_HOVER_ACCENT
            pygame.draw.arc(
                surface,
                icon_color,
                pygame.Rect(center_x - 7, top_y, 14, 14),
                0.35,
                3.14,
                2,
            )
            pygame.draw.line(
                surface, icon_color, (center_x - 6, top_y + 7), (center_x - 6, top_y + 12), 2
            )
            body_rect = pygame.Rect(center_x - 9, top_y + 11, 18, 14)
            pygame.draw.rect(surface, (*settings.UI_PANEL, 210), body_rect, border_radius=4)
            pygame.draw.rect(surface, icon_color, body_rect, width=1, border_radius=4)
            pygame.draw.circle(surface, settings.UI_PRIMARY_TEXT, (center_x, top_y + 17), 2)
        else:
            icon_color = settings.UI_LOCKED
            pygame.draw.arc(
                surface,
                icon_color,
                pygame.Rect(center_x - 7, top_y + 2, 14, 14),
                0.0,
                3.14,
                2,
            )
            pygame.draw.line(
                surface, icon_color, (center_x - 6, top_y + 8), (center_x - 6, top_y + 12), 2
            )
            pygame.draw.line(
                surface, icon_color, (center_x + 6, top_y + 8), (center_x + 6, top_y + 12), 2
            )
            body_rect = pygame.Rect(center_x - 9, top_y + 11, 18, 14)
            pygame.draw.rect(surface, (*settings.UI_PANEL, 185), body_rect, border_radius=4)
            pygame.draw.rect(surface, icon_color, body_rect, width=1, border_radius=4)
            pygame.draw.circle(surface, icon_color, (center_x, top_y + 17), 2)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the rounded transparent glass mission card onto surface."""
        pad = self.SHADOW_PAD
        self._surface.fill((0, 0, 0, 0))
        local_rect = pygame.Rect(pad, pad, self.rect.width, self.rect.height)

        panel_rgb = settings.UI_PANEL
        hover_rgb = (
            min(255, panel_rgb[0] + 12),
            min(255, panel_rgb[1] + 22),
            min(255, panel_rgb[2] + 24),
        )
        darker_rgb = (
            max(0, panel_rgb[0] - 10),
            max(0, panel_rgb[1] - 18),
            max(0, panel_rgb[2] - 22),
        )

        # Normal: Ocean Slate border; Hover / Selected: Sea-Glass Teal
        if self.unlocked:
            base_fill = (*panel_rgb, 102)
            hover_fill = (*hover_rgb, 138)
            base_border = (*settings.UI_MUTED_BORDER, 185)
            hover_border = (*settings.UI_HOVER_ACCENT, 235)
        else:
            base_fill = (*darker_rgb, 114)
            hover_fill = (*panel_rgb, 134)
            base_border = (*settings.UI_LOCKED, 165)
            hover_border = (*settings.UI_HOVER_ACCENT, 195)

        fill_rgba = _lerp_rgba(base_fill, hover_fill, self._hover_progress)
        border_rgba = _lerp_rgba(base_border, hover_border, self._hover_progress)

        # 1. Soft multi-step drop shadow
        for step in range(4, 0, -1):
            shadow_rect = local_rect.move(0, 3).inflate(step * 2, step * 2)
            pygame.draw.rect(
                self._surface,
                (4, 10, 14, 12),
                shadow_rect,
                border_radius=self.CARD_RADIUS + step,
            )

        # 2. Restrained low-opacity Sea-Glass Teal glow on hover or selection
        if self.hovered or self.is_focused:
            active_mix = max(self._hover_progress, 0.75 if self.is_focused else 0.0)
            glow_cap = 26 if self.unlocked else 18
            for step, alpha_base in ((4, glow_cap - 10), (2, glow_cap)):
                glow_rect = local_rect.inflate(step * 2, step * 2)
                pygame.draw.rect(
                    self._surface,
                    (*settings.UI_HOVER_GLOW, int(alpha_base * active_mix)),
                    glow_rect,
                    width=2,
                    border_radius=self.CARD_RADIUS + step,
                )

        # 3. Transparent Deep Teal glass body, subtle inner rim, and thin border
        pygame.draw.rect(
            self._surface, fill_rgba, local_rect, border_radius=self.CARD_RADIUS
        )
        pygame.draw.rect(
            self._surface,
            (*settings.UI_MUTED_BORDER, 55),
            local_rect.inflate(-8, -8),
            width=1,
            border_radius=self.CARD_RADIUS - 4,
        )
        pygame.draw.rect(
            self._surface,
            border_rgba,
            local_rect,
            width=1,
            border_radius=self.CARD_RADIUS,
        )

        pad_x = local_rect.left + 24
        right_x = local_rect.right - 24

        # 4. Level number (Sea-Glass Teal) & padlock icon row
        lvl_surf = self.fonts["badge"].render(
            f"LEVEL {self.level_number}", True, settings.UI_HOVER_ACCENT
        )
        self._surface.blit(lvl_surf, (pad_x, local_rect.top + 24))
        self._draw_lock_icon(self._surface, right_x - 12, local_rect.top + 20)

        # 5. Mission title (Georgia Bold, Ice Mist)
        title_y = local_rect.top + 56
        for index, title_line in enumerate(self._wrapped_title):
            title_surf = self.fonts["card_title"].render(
                title_line, True, settings.UI_TITLE_TEXT
            )
            self._surface.blit(title_surf, (pad_x, title_y + index * 26))

        # 6. Divider line aligned cleanly below up to 2-line titles
        div_y = local_rect.top + 118
        div_color = (
            (*settings.UI_HOVER_ACCENT, 150)
            if (self.unlocked and (self.hovered or self.is_focused))
            else (*settings.UI_MUTED_BORDER, 140)
        )
        pygame.draw.line(self._surface, div_color, (pad_x, div_y), (right_x, div_y), 1)

        # 7. Status badge (AVAILABLE in Ice Mist + Sea-Glass Teal vs LOCKED in Ocean Slate)
        status_text = "AVAILABLE" if self.unlocked else "LOCKED"
        if self.unlocked:
            status_fg = settings.UI_PRIMARY_TEXT
            status_bg = (*panel_rgb, 165)
            status_border = (*settings.UI_HOVER_ACCENT, 215)
            dot_color = settings.UI_HOVER_ACCENT
        else:
            status_fg = settings.UI_LOCKED
            status_bg = (*darker_rgb, 165)
            status_border = (*settings.UI_LOCKED, 165)
            dot_color = settings.UI_LOCKED

        status_surf = self.fonts["status"].render(status_text, True, status_fg)
        badge_rect = pygame.Rect(
            pad_x,
            div_y + 14,
            status_surf.get_width() + 28,
            28,
        )
        pygame.draw.rect(self._surface, status_bg, badge_rect, border_radius=8)
        pygame.draw.rect(self._surface, status_border, badge_rect, width=1, border_radius=8)
        pygame.draw.circle(self._surface, dot_color, (badge_rect.x + 12, badge_rect.centery), 3)
        self._surface.blit(
            status_surf,
            (badge_rect.x + 20, badge_rect.centery - status_surf.get_height() // 2),
        )

        # 8. Wrapped mission description (Pale Seafoam for crisp contrast on all cards)
        desc_y = badge_rect.bottom + 18
        line_spacing = 24
        for index, line in enumerate(self._wrapped_description):
            line_surf = self.fonts["body"].render(line, True, settings.UI_BODY_TEXT)
            self._surface.blit(line_surf, (pad_x, desc_y + index * line_spacing))

        # 9. Bottom rounded action control (SELECT MISSION or MISSION LOCKED)
        action_rect = self._action_rect.move(pad, pad)
        if self.unlocked:
            if self._is_pressed or self._click_flash_timer > 0.0:
                btn_fill = (*darker_rgb, 175)
                btn_border = (*settings.UI_HOVER_ACCENT, 240)
            else:
                btn_fill = _lerp_rgba(
                    (*panel_rgb, 125), (*hover_rgb, 160), self._hover_progress
                )
                btn_border = _lerp_rgba(
                    (*settings.UI_MUTED_BORDER, 185),
                    (*settings.UI_HOVER_ACCENT, 235),
                    self._hover_progress,
                )
            pygame.draw.rect(self._surface, btn_fill, action_rect, border_radius=14)
            pygame.draw.rect(
                self._surface, btn_border, action_rect, width=1, border_radius=14
            )
            btn_label = self.fonts["card_btn"].render(
                "SELECT MISSION", True, settings.UI_PRIMARY_TEXT
            )
            self._surface.blit(btn_label, btn_label.get_rect(center=action_rect.center))
        else:
            pygame.draw.rect(
                self._surface, (*darker_rgb, 125), action_rect, border_radius=14
            )
            pygame.draw.rect(
                self._surface,
                (*settings.UI_LOCKED, 165),
                action_rect,
                width=1,
                border_radius=14,
            )
            lock_label = self.fonts["card_btn"].render(
                "MISSION LOCKED", True, settings.UI_LOCKED
            )
            self._surface.blit(lock_label, lock_label.get_rect(center=action_rect.center))

        draw_pos = (
            (self.rect.x - pad, self.rect.y - pad + 1)
            if self._is_pressed
            else (self.rect.x - pad, self.rect.y - pad)
        )
        surface.blit(self._surface, draw_pos)


class LevelSelectionScreen(BaseScreen):
    """Level Selection screen displaying the three rounded glass expedition cards."""

    NOTIFICATION_DURATION = 3.0

    def __init__(self, screen_manager) -> None:
        """Initialize background, fonts, mission cards, back button, and state."""
        super().__init__(screen_manager)

        # Official typography: Georgia Bold for headings/titles, Segoe UI for body/buttons
        self.fonts = {
            "header": self._load_ui_font(("georgia", "segoe ui"), 34, bold=True),
            "subtitle": self._load_ui_font(("segoe ui semilight", "segoe ui"), 15, bold=False),
            "badge": self._load_ui_font(("segoe ui semibold", "segoe ui"), 13, bold=False),
            "card_title": self._load_ui_font(("georgia", "segoe ui"), 22, bold=True),
            "status": self._load_ui_font(("segoe ui semibold", "segoe ui"), 13, bold=False),
            "body": self._load_ui_font(("segoe ui semilight", "segoe ui"), 15, bold=False),
            "card_btn": self._load_ui_font(("segoe ui semibold", "segoe ui"), 15, bold=False),
            "back_btn": self._load_ui_font(("segoe ui semibold", "segoe ui"), 15, bold=False),
            "notification": self._load_ui_font(("segoe ui semilight", "segoe ui"), 14, bold=False),
            "hint": self._load_ui_font(("segoe ui semibold", "segoe ui"), 12, bold=False),
        }

        self._background_surface = self._load_background_surface()

        self._notification_lines: list[str] = []
        self._notification_timer = 0.0

        self.cards = self._create_cards()
        self.selected_index = 0
        self._sync_card_focus()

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

        back_width = 256
        back_height = 46
        back_rect = pygame.Rect(
            (settings.WINDOW_WIDTH - back_width) // 2,
            716,
            back_width,
            back_height,
        )
        self.back_button = Button(
            rect=back_rect,
            label="BACK TO MAIN MENU",
            font=self.fonts["back_btn"],
            callback=self._return_to_menu,
            normal_color=(*panel_rgb, 118),
            hover_color=(*hover_rgb, 154),
            text_color=settings.UI_SECONDARY_TEXT,
            border_color=(*settings.UI_MUTED_BORDER, 185),
            hover_border_color=(*settings.UI_HOVER_ACCENT, 235),
            click_color=(*press_rgb, 172),
            accent_color=settings.UI_HOVER_ACCENT,
            border_radius=14,
        )

    @staticmethod
    def _load_ui_font(
        preferred_families: tuple[str, ...],
        size: int,
        bold: bool = False,
    ) -> pygame.font.Font:
        """Select the first available UI font via the shared load_font helper."""
        for family in preferred_families:
            if pygame.font.match_font(family, bold=bold):
                return load_font(family, size, bold=bold)
        return load_font(settings.FONT_FAMILY, size, bold=bold)

    def _load_background_surface(self) -> pygame.Surface:
        """
        Load main_menu_background.jpeg using Pillow, apply proportional
        LANCZOS cover-fit scaling to 1200x800, and apply a restrained dark
        translucent overlay so cards remain readable.
        """
        image_path = os.path.join(
            get_project_root(), "assets", "images", "main_menu_background.jpeg"
        )
        if not os.path.isfile(image_path):
            error = FileNotFoundError(
                f"Required Level Selection background image not found: {image_path}"
            )
            print(f"[ERROR] {error}", file=sys.stderr)
            raise error

        try:
            with Image.open(image_path) as img:
                rgb = img.convert("RGB")
                fitted = ImageOps.fit(
                    rgb,
                    (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )
                bg_surface = pygame.image.fromstring(
                    fitted.tobytes(), fitted.size, "RGB"
                )
                if pygame.display.get_surface() is not None:
                    bg_surface = bg_surface.convert()
        except Exception as exc:
            print(
                f"[ERROR] Failed to load Level Selection background '{image_path}': {exc}",
                file=sys.stderr,
            )
            raise

        veil = pygame.Surface(
            (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT), pygame.SRCALPHA
        )
        veil.fill((6, 12, 18, 108))
        bg_surface.blit(veil, (0, 0))
        return bg_surface

    def _create_cards(self) -> list[_LevelCard]:
        """Create the three horizontally aligned mission cards."""
        left_margin = 65
        card_width = 338
        card_gap = 28
        card_top = 195
        card_height = 435

        specs = [
            (
                "01",
                "SHALLOW DESCENT",
                "Begin your underwater expedition. Explore the upper trench, "
                "discover hidden pathways, learn sonar exploration and prepare "
                "to rescue stranded researchers.",
                True,
                lambda: self.screen_manager.set_screen(
                    "gameplay",
                    level_id=1,
                    level_name="SHALLOW DESCENT",
                    reset=True,
                ),
            ),
            (
                "02",
                "ABYSSAL TRENCH",
                "Descend into a deeper underwater region. Navigate dangerous "
                "terrain, avoid predators and manage limited survival resources.",
                True,
                lambda: self.screen_manager.set_screen(
                    "gameplay",
                    level_id=2,
                    level_name="ABYSSAL TRENCH",
                    reset=True,
                ),
            ),
            (
                "03",
                "COLLAPSED RESEARCH ZONE",
                "Explore a damaged underwater research area, navigate unstable "
                "terrain and prepare for difficult rescue operations.",
                True,
                lambda: self.screen_manager.set_screen(
                    "gameplay",
                    level_id=3,
                    level_name="COLLAPSED RESEARCH ZONE",
                    reset=True,
                ),
            ),
        ]

        cards: list[_LevelCard] = []
        for index, (num, name, desc, unlocked, callback) in enumerate(specs):
            x = left_margin + index * (card_width + card_gap)
            rect = pygame.Rect(x, card_top, card_width, card_height)
            cards.append(
                _LevelCard(
                    level_number=num,
                    level_name=name,
                    description=desc,
                    unlocked=unlocked,
                    rect=rect,
                    fonts=self.fonts,
                    on_activate=callback,
                )
            )
        return cards

    def _show_notification(self, lines: list[str]) -> None:
        """Show a temporary non-blocking status notification banner."""
        self._notification_lines = lines
        self._notification_timer = self.NOTIFICATION_DURATION

    def _dismiss_notification(self) -> None:
        """Clear any currently visible notification banner."""
        self._notification_lines = []
        self._notification_timer = 0.0

    def _sync_card_focus(self) -> None:
        """Ensure only selected_index holds keyboard focus."""
        for index, card in enumerate(self.cards):
            card.is_focused = index == self.selected_index

    def _return_to_menu(self) -> None:
        """Navigate back to the registered Main Menu screen."""
        self.screen_manager.set_screen("menu")

    def on_enter(self, **kwargs) -> None:
        """Reset transient focus and notification when opening Level Selection."""
        self._dismiss_notification()
        self.selected_index = 0
        self._sync_card_focus()

    def handle_event(self, event: pygame.event.Event) -> None:
        """Process keyboard navigation, card selection, and Back button clicks."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT:
                self.selected_index = (self.selected_index - 1) % len(self.cards)
                self._sync_card_focus()
                return
            if event.key == pygame.K_RIGHT:
                self.selected_index = (self.selected_index + 1) % len(self.cards)
                self._sync_card_focus()
                return
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.cards[self.selected_index].trigger()
                return
            if event.key == pygame.K_ESCAPE:
                self._return_to_menu()
                return

        if event.type == pygame.MOUSEMOTION:
            for index, card in enumerate(self.cards):
                if card.is_hovered(event.pos):
                    if self.selected_index != index:
                        self.selected_index = index
                        self._sync_card_focus()
                    break

        if self.back_button.handle_event(event):
            return

        for card in self.cards:
            if card.handle_event(event):
                break

    def update(self, delta_time: float) -> None:
        """Update card hover animations, back button, and notification timer."""
        for card in self.cards:
            card.update(delta_time)

        self.back_button.update(delta_time)

        if self._notification_timer > 0.0:
            self._notification_timer = max(0.0, self._notification_timer - delta_time)
            if self._notification_timer == 0.0:
                self._notification_lines = []

    def _draw_header(self, surface: pygame.Surface) -> None:
        """Render the top screen heading, subtitle, and subtle separator line."""
        center_x = settings.WINDOW_WIDTH // 2

        title_surf = self.fonts["header"].render(
            "SELECT YOUR EXPEDITION", True, settings.UI_TITLE_TEXT
        )
        title_rect = title_surf.get_rect(centerx=center_x, top=44)
        surface.blit(title_surf, title_rect)

        subtitle_surf = self.fonts["subtitle"].render(
            "CHOOSE YOUR DEPTH AND BEGIN THE RESCUE MISSION",
            True,
            settings.UI_BODY_TEXT,
        )
        subtitle_rect = subtitle_surf.get_rect(
            centerx=center_x, top=title_rect.bottom + 8
        )
        surface.blit(subtitle_surf, subtitle_rect)

        sep_y = subtitle_rect.bottom + 18
        pygame.draw.line(
            surface,
            settings.UI_MUTED_BORDER,
            (center_x - 240, sep_y),
            (center_x + 240, sep_y),
            1,
        )
        pygame.draw.line(
            surface,
            settings.UI_HOVER_ACCENT,
            (center_x - 58, sep_y),
            (center_x + 58, sep_y),
            2,
        )
        pygame.draw.circle(surface, settings.UI_HOVER_ACCENT, (center_x, sep_y), 3)

    def _draw_notification(self, surface: pygame.Surface) -> None:
        """Draw the temporary rounded glass notification banner."""
        if not self._notification_lines:
            return

        rendered = [
            self.fonts["notification"].render(
                line,
                True,
                settings.UI_PRIMARY_TEXT if idx == 0 else settings.UI_SECONDARY_TEXT,
            )
            for idx, line in enumerate(self._notification_lines)
        ]
        max_text_w = max(s.get_width() for s in rendered)
        banner_w = min(settings.WINDOW_WIDTH - 130, max(440, max_text_w + 64))
        banner_h = 44 if len(rendered) == 1 else 58
        banner_y = 646 if len(rendered) > 1 else 652

        banner_rect = pygame.Rect(
            (settings.WINDOW_WIDTH - banner_w) // 2,
            banner_y,
            banner_w,
            banner_h,
        )

        panel = pygame.Surface((banner_rect.width, banner_rect.height), pygame.SRCALPHA)
        pygame.draw.rect(
            panel,
            (*settings.UI_PANEL, 190),
            (0, 0, banner_rect.width, banner_rect.height),
            border_radius=14,
        )
        pygame.draw.rect(
            panel,
            (*settings.UI_HOVER_ACCENT, 215),
            (0, 0, banner_rect.width, banner_rect.height),
            width=1,
            border_radius=14,
        )
        pygame.draw.rect(
            panel,
            (*settings.UI_HOVER_ACCENT, 230),
            (14, 11, 3, banner_rect.height - 22),
            border_radius=2,
        )

        total_h = sum(s.get_height() for s in rendered) + (len(rendered) - 1) * 3
        text_y = (banner_rect.height - total_h) // 2
        for s in rendered:
            panel.blit(s, s.get_rect(centerx=banner_rect.width // 2, top=text_y))
            text_y += s.get_height() + 3

        surface.blit(panel, banner_rect.topleft)

    def _draw_footer_hint(self, surface: pygame.Surface) -> None:
        """Render a concise keyboard hint below the Back button."""
        hint_surf = self.fonts["hint"].render(
            "LEFT / RIGHT: BROWSE MISSIONS   |   ENTER: SELECT   |   ESC: MAIN MENU",
            True,
            settings.UI_BODY_TEXT,
        )
        hint_rect = hint_surf.get_rect(
            centerx=settings.WINDOW_WIDTH // 2,
            bottom=settings.WINDOW_HEIGHT - 12,
        )
        surface.blit(hint_surf, hint_rect)

    def draw_background(self, surface: pygame.Surface) -> bool:
        """Render cover-fitted underwater background across the full surface."""
        size = surface.get_size()
        if size == (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT):
            surface.blit(self._background_surface, (0, 0))
        else:
            surface.blit(load_underwater_background(veil_alpha=108, size=size), (0, 0))
        return True

    def draw_foreground(self, surface: pygame.Surface) -> None:
        """Render Level Selection header, cards, notifications, and controls."""
        self._draw_header(surface)

        for card in self.cards:
            card.draw(surface)

        self._draw_notification(surface)
        self.back_button.draw(surface)
        self._draw_footer_hint(surface)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the complete Level Selection screen."""
        self.draw_background(surface)
        self.draw_foreground(surface)
