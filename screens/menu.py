"""
Main menu screen module for TITAN: Deep Dive.

Displays the animated underwater canyon GIF background across the 1200x800
window with a rounded transparent Deep Teal glass panel on the left side,
Georgia and Segoe UI typography, Sea-Glass Teal hover/selection accents,
interactive navigation buttons, keyboard support, and notifications.
"""

import os
import sys
import pygame
from PIL import Image, ImageOps, ImageSequence

import settings
from screens.base_screen import BaseScreen
from utils.button import Button
from utils.helpers import get_project_root, load_font


class MainMenuScreen(BaseScreen):
    """Main Menu screen featuring the animated GIF background and rounded glass panel."""

    ui_horizontal_align: str = "left"
    NOTIFICATION_DURATION = 3.5
    DEFAULT_FRAME_DURATION_MS = 180
    MENU_PANEL_RECT = pygame.Rect(42, 86, 388, 586)
    PANEL_SHADOW_PAD = 10
    PANEL_RADIUS = 16

    def __init__(self, screen_manager) -> None:
        """Load and cache animated GIF frames, rounded glass panel, and buttons."""
        super().__init__(screen_manager)

        # Official typography: Georgia Bold display heading + Segoe UI body/buttons
        self.title_font = self._load_ui_font(("georgia", "segoe ui"), 50, bold=True)
        self.subtitle_font = self._load_ui_font(("segoe ui semibold", "segoe ui"), 20, bold=False)
        self.tagline_font = self._load_ui_font(("segoe ui", "arial"), 13, bold=False)
        self.button_font = self._load_ui_font(("segoe ui semibold", "segoe ui"), 16, bold=False)
        self.notification_font = self._load_ui_font(("segoe ui", "arial"), 14, bold=False)
        self.hint_font = self._load_ui_font(("segoe ui semibold", "segoe ui"), 12, bold=False)

        # Load and pre-scale all animated GIF frames once at startup
        default_size = (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
        self._bg_frames, self._bg_frame_durations = self._load_gif_frames(default_size)
        self._bg_frames_cache: dict[tuple[int, int], list[pygame.Surface]] = {
            default_size: self._bg_frames
        }
        self._bg_frame_index = 0
        self._bg_frame_elapsed = 0.0
        self._menu_anim_time = 0.0
        self._menu_particles = [
            (18 + i * 137 % 1160, 88 + i * 83 % 650, 1 + i % 3)
            for i in range(28)
        ]
        self._menu_light_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._menu_light_surface = self._build_light_surface(default_size)

        # Pre-render the rounded transparent Deep Teal glass panel
        self._menu_panel_surface = self._build_menu_panel_surface()

        # Temporary notification banner state
        self._notification_text: str | None = None
        self._notification_timer: float = 0.0

        # Buttons and keyboard focus synchronization
        self.buttons = self._create_buttons()
        self.selected_index = 0
        self._sync_button_focus()

    # ------------------------------------------------------------------
    # Font & GIF Loading
    # ------------------------------------------------------------------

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

    def _get_background_gif_path(self) -> str:
        """Return the absolute path to the Main Menu animated GIF asset."""
        return os.path.join(
            get_project_root(), "assets", "images", "main_menu_background.gif"
        )

    def _build_light_surface(self, target_size: tuple[int, int]) -> pygame.Surface:
        """Build and cache a full-window translucent diagonal underwater light ray."""
        cached = self._menu_light_cache.get(target_size)
        if cached is not None:
            return cached
        w, h = target_size
        light = pygame.Surface((w, h), pygame.SRCALPHA)
        light.set_alpha(42)
        cx = w * 3 // 4
        dx = max(120, int(w * 0.15))
        pygame.draw.polygon(
            light,
            (116, 212, 224, 36),
            [(cx - dx, 0), (cx + dx, 0), (cx + dx * 2 + 60, h), (cx - 20, h)],
        )
        if len(self._menu_light_cache) >= 8:
            self._menu_light_cache.clear()
        self._menu_light_cache[target_size] = light
        return light

    def _get_gif_frames_for_size(
        self, target_size: tuple[int, int]
    ) -> list[pygame.Surface]:
        """Return animated GIF frames cover-fitted proportionally to target_size."""
        cached = self._bg_frames_cache.get(target_size)
        if cached is not None:
            return cached
        frames, _ = self._load_gif_frames(target_size)
        default_size = (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
        if len(self._bg_frames_cache) >= 4:
            self._bg_frames_cache = {default_size: self._bg_frames_cache[default_size]}
        self._bg_frames_cache[target_size] = frames
        return frames

    def _load_gif_frames(
        self, target_size: tuple[int, int] | None = None
    ) -> tuple[list[pygame.Surface], list[float]]:
        """
        Load every frame of main_menu_background.gif using Pillow, apply
        proportional LANCZOS cover-fit cropping to target_size, and cache
        each frame as a display-ready Pygame Surface.
        """
        gif_path = self._get_background_gif_path()
        target_size = target_size or (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)

        if not os.path.isfile(gif_path):
            error = FileNotFoundError(
                f"Required animated background GIF not found: {gif_path}"
            )
            print(f"[ERROR] {error}", file=sys.stderr)
            raise error

        frames: list[pygame.Surface] = []
        durations: list[float] = []

        try:
            with Image.open(gif_path) as gif_image:
                if gif_image.format != "GIF":
                    raise ValueError(
                        f"Expected GIF format for '{gif_path}', got '{gif_image.format}'."
                    )

                for raw_frame in ImageSequence.Iterator(gif_image):
                    duration_ms = raw_frame.info.get(
                        "duration", self.DEFAULT_FRAME_DURATION_MS
                    )
                    if not duration_ms or duration_ms <= 0:
                        duration_ms = self.DEFAULT_FRAME_DURATION_MS

                    rgb_frame = raw_frame.convert("RGB").copy()
                    fitted_frame = ImageOps.fit(
                        rgb_frame,
                        target_size,
                        method=Image.Resampling.LANCZOS,
                        centering=(0.5, 0.5),
                    )

                    frame_bytes = fitted_frame.tobytes()
                    pygame_surface = pygame.image.fromstring(
                        frame_bytes, fitted_frame.size, "RGB"
                    )
                    if pygame.display.get_surface() is not None:
                        pygame_surface = pygame_surface.convert()

                    frames.append(pygame_surface)
                    durations.append(duration_ms / 1000.0)

        except Exception as exc:
            print(
                f"[ERROR] Failed to load animated menu GIF '{gif_path}': {exc}",
                file=sys.stderr,
            )
            raise

        if not frames:
            error = RuntimeError(f"GIF '{gif_path}' contained zero readable frames.")
            print(f"[ERROR] {error}", file=sys.stderr)
            raise error

        return frames, durations

    # ------------------------------------------------------------------
    # Rounded Glass Panel & Buttons
    # ------------------------------------------------------------------

    def _build_menu_panel_surface(self) -> pygame.Surface:
        """Pre-render the rounded transparent Deep Teal glass panel with soft shadow."""
        pad = self.PANEL_SHADOW_PAD
        w = self.MENU_PANEL_RECT.width
        h = self.MENU_PANEL_RECT.height
        surface = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
        panel_rect = pygame.Rect(pad, pad, w, h)

        # Soft multi-step drop shadow
        for step in range(4, 0, -1):
            shadow_rect = panel_rect.move(0, 3).inflate(step * 2, step * 2)
            pygame.draw.rect(
                surface,
                (4, 10, 14, 12),
                shadow_rect,
                border_radius=self.PANEL_RADIUS + step,
            )

        # Sheer transparent Deep Teal glass surface
        pygame.draw.rect(
            surface,
            (*settings.UI_PANEL, 92),
            panel_rect,
            border_radius=self.PANEL_RADIUS,
        )

        # Subtle Ocean Slate border & delicate inner rim
        pygame.draw.rect(
            surface,
            (*settings.UI_MUTED_BORDER, 155),
            panel_rect,
            width=1,
            border_radius=self.PANEL_RADIUS,
        )
        pygame.draw.rect(
            surface,
            (*settings.UI_MUTED_BORDER, 55),
            panel_rect.inflate(-8, -8),
            width=1,
            border_radius=self.PANEL_RADIUS - 4,
        )

        # Subtle lower panel separator line
        pygame.draw.line(
            surface,
            (*settings.UI_MUTED_BORDER, 120),
            (pad + 28, pad + h - 48),
            (pad + w - 28, pad + h - 48),
            1,
        )
        return surface

    def _create_buttons(self) -> list[Button]:
        """Build the four vertically arranged rounded glass menu buttons."""
        button_width = 316
        button_height = 54
        button_spacing = 18
        start_y = 288
        button_x = self.MENU_PANEL_RECT.centerx - (button_width // 2)

        button_specs = [
            (
                "NEW GAME",
                lambda: self.screen_manager.set_screen("level_select"),
            ),
            (
                "ARCHITECT MODE",
                lambda: self.screen_manager.set_screen("architect_mode"),
            ),
            (
                "HOW TO PLAY",
                lambda: self.screen_manager.set_screen("how_to_play"),
            ),
            ("EXIT GAME", self._exit_game),
        ]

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

        buttons: list[Button] = []
        for index, (label, callback) in enumerate(button_specs):
            y = start_y + index * (button_height + button_spacing)
            rect = pygame.Rect(button_x, y, button_width, button_height)
            buttons.append(
                Button(
                    rect=rect,
                    label=label,
                    font=self.button_font,
                    callback=callback,
                    normal_color=(*panel_rgb, 108),
                    hover_color=(*hover_rgb, 144),
                    text_color=settings.UI_PRIMARY_TEXT,
                    border_color=(*settings.UI_MUTED_BORDER, 175),
                    hover_border_color=(*settings.UI_HOVER_ACCENT, 235),
                    click_color=(*press_rgb, 168),
                    accent_color=settings.UI_HOVER_ACCENT,
                    border_radius=14,
                )
            )
        return buttons

    def _show_notification(self, message: str) -> None:
        """Display a temporary status notification without blocking menu input."""
        self._notification_text = message
        self._notification_timer = self.NOTIFICATION_DURATION

    def _dismiss_notification(self) -> None:
        """Hide any currently active notification banner."""
        self._notification_text = None
        self._notification_timer = 0.0

    def _exit_game(self) -> None:
        """Request clean shutdown from the ScreenManager."""
        self.screen_manager.request_quit()

    def _sync_button_focus(self) -> None:
        """Mark only the currently selected button as keyboard-focused."""
        for index, button in enumerate(self.buttons):
            button.is_focused = index == self.selected_index

    def on_enter(self, **kwargs) -> None:
        """Reset transient notification and focus when entering Main Menu."""
        self._dismiss_notification()
        self.selected_index = 0
        self._sync_button_focus()

    # ------------------------------------------------------------------
    # Event Handling and Update Loop
    # ------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle keyboard navigation and mouse button interactions."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.selected_index = (self.selected_index - 1) % len(self.buttons)
                self._sync_button_focus()
                return
            if event.key == pygame.K_DOWN:
                self.selected_index = (self.selected_index + 1) % len(self.buttons)
                self._sync_button_focus()
                return
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.buttons[self.selected_index].trigger()
                return
            if event.key == pygame.K_ESCAPE:
                self._dismiss_notification()
                return

        if event.type == pygame.MOUSEMOTION:
            for index, button in enumerate(self.buttons):
                if button.is_hovered(event.pos):
                    if self.selected_index != index:
                        self.selected_index = index
                        self._sync_button_focus()
                    break

        for button in self.buttons:
            if button.handle_event(event):
                break

    def update(self, delta_time: float) -> None:
        """Advance animated GIF playback, buttons, and notification timer."""
        self._menu_anim_time += delta_time
        self._bg_frame_elapsed += delta_time
        current_duration = self._bg_frame_durations[self._bg_frame_index]
        while self._bg_frame_elapsed >= current_duration:
            self._bg_frame_elapsed -= current_duration
            self._bg_frame_index = (self._bg_frame_index + 1) % len(self._bg_frames)
            current_duration = self._bg_frame_durations[self._bg_frame_index]

        for button in self.buttons:
            button.update(delta_time)

        if self._notification_timer > 0.0:
            self._notification_timer = max(0.0, self._notification_timer - delta_time)
            if self._notification_timer == 0.0:
                self._notification_text = None

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _draw_title_block(self, surface: pygame.Surface) -> None:
        """Render TITAN, DEEP DIVE, divider, and tagline inside the panel."""
        center_x = self.MENU_PANEL_RECT.centerx

        title_glow = 28

        title_surface = self.title_font.render(
            "TITAN", True, settings.UI_PRIMARY_TEXT
        )
        title_rect = title_surface.get_rect(
            centerx=center_x, top=self.MENU_PANEL_RECT.y + 34
        )
        glow_surface = self.title_font.render(
            "TITAN", True, (*settings.UI_HOVER_ACCENT, title_glow)
        )
        surface.blit(glow_surface, title_rect.move(-2, 2))
        surface.blit(glow_surface, title_rect.move(2, 2))
        surface.blit(title_surface, title_rect)

        subtitle_surface = self.subtitle_font.render(
            "DEEP DIVE", True, settings.UI_SECONDARY_TEXT
        )
        subtitle_rect = subtitle_surface.get_rect(
            centerx=center_x, top=title_rect.bottom + 4
        )
        surface.blit(subtitle_surface, subtitle_rect)

        line_y = subtitle_rect.bottom + 14
        line_half = 136
        pygame.draw.line(
            surface,
            settings.UI_MUTED_BORDER,
            (center_x - line_half, line_y),
            (center_x + line_half, line_y),
            1,
        )
        pygame.draw.line(
            surface,
            settings.UI_HOVER_ACCENT,
            (center_x - 36, line_y),
            (center_x + 36, line_y),
            2,
        )
        pygame.draw.circle(surface, settings.UI_HOVER_ACCENT, (center_x, line_y), 3)

        tagline_surface = self.tagline_font.render(
            settings.SUBTITLE_TEXT, True, settings.UI_SECONDARY_TEXT
        )
        tagline_rect = tagline_surface.get_rect(centerx=center_x, top=line_y + 12)
        surface.blit(tagline_surface, tagline_rect)

    def _draw_console_status(self, surface: pygame.Surface) -> None:
        """Render a restrained status label inside the lower panel footer."""
        status_text = "CONTROL CONSOLE  //  SYSTEM READY"
        status_surface = self.hint_font.render(
            status_text, True, settings.UI_SECONDARY_TEXT
        )
        status_rect = status_surface.get_rect(
            centerx=self.MENU_PANEL_RECT.centerx,
            centery=self.MENU_PANEL_RECT.bottom - 24,
        )
        surface.blit(status_surface, status_rect)

    def _draw_notification(self, surface: pygame.Surface) -> None:
        """Draw the temporary rounded glass notification banner below the panel."""
        if not self._notification_text:
            return

        text_surface = self.notification_font.render(
            self._notification_text, True, settings.UI_PRIMARY_TEXT
        )
        banner_width = min(
            settings.WINDOW_WIDTH - 84,
            max(480, text_surface.get_width() + 56),
        )
        banner_height = 46
        banner_rect = pygame.Rect(
            self.MENU_PANEL_RECT.x,
            self.MENU_PANEL_RECT.bottom + 18,
            banner_width,
            banner_height,
        )

        banner_surf = pygame.Surface((banner_width, banner_height), pygame.SRCALPHA)
        pygame.draw.rect(
            banner_surf,
            (*settings.UI_PANEL, 185),
            (0, 0, banner_width, banner_height),
            border_radius=14,
        )
        pygame.draw.rect(
            banner_surf,
            (*settings.UI_HOVER_ACCENT, 210),
            (0, 0, banner_width, banner_height),
            width=1,
            border_radius=14,
        )
        pygame.draw.rect(
            banner_surf,
            (*settings.UI_HOVER_ACCENT, 230),
            (14, 11, 3, banner_height - 22),
            border_radius=2,
        )
        banner_surf.blit(
            text_surface,
            text_surface.get_rect(center=(banner_width // 2, banner_height // 2)),
        )
        surface.blit(banner_surf, banner_rect.topleft)

    def _draw_footer_hint(self, surface: pygame.Surface) -> None:
        """Render a subtle keyboard/mouse hint along the bottom-left margin."""
        hint_text = "UP / DOWN OR MOUSE TO SELECT  |  ENTER TO CONFIRM  |  ESC TO DISMISS"
        hint_surface = self.hint_font.render(hint_text, True, settings.UI_PRIMARY_TEXT)
        hint_bg = hint_surface.get_rect(x=42, bottom=settings.WINDOW_HEIGHT - 16).inflate(
            20, 12
        )
        hint_panel = pygame.Surface((hint_bg.width, hint_bg.height), pygame.SRCALPHA)
        pygame.draw.rect(
            hint_panel,
            (*settings.UI_PANEL, 145),
            (0, 0, hint_bg.width, hint_bg.height),
            border_radius=10,
        )
        pygame.draw.rect(
            hint_panel,
            (*settings.UI_MUTED_BORDER, 165),
            (0, 0, hint_bg.width, hint_bg.height),
            width=1,
            border_radius=10,
        )
        hint_panel.blit(
            hint_surface,
            hint_surface.get_rect(center=(hint_bg.width // 2, hint_bg.height // 2)),
        )
        surface.blit(hint_panel, hint_bg.topleft)

    def draw_background(self, surface: pygame.Surface) -> bool:
        """Render cover-fitted animated GIF background and lighting across the full surface."""
        target_size = surface.get_size()
        win_w, win_h = target_size
        frames = self._get_gif_frames_for_size(target_size)
        surface.blit(frames[self._bg_frame_index], (0, 0))

        sway = int(
            pygame.math.Vector2(1.0, 0.0).rotate(self._menu_anim_time * 3.0).x * 12
        )
        surface.blit(self._build_light_surface(target_size), (sway, 0))

        sx_scale = win_w / settings.WINDOW_WIDTH
        sy_scale = win_h / settings.WINDOW_HEIGHT
        for index, (x, y, radius) in enumerate(self._menu_particles):
            px = int((x * sx_scale + sway * (1 + radius) * 0.5) % max(1, win_w))
            py = int(
                (y * sy_scale - self._menu_anim_time * (5 + radius) + index * 11)
                % max(1, win_h)
            )
            pygame.draw.circle(surface, (183, 210, 203, 88), (px, py), radius)
        return True

    def draw_foreground(self, surface: pygame.Surface) -> None:
        """Render rounded menu panel, branding, buttons, notification, and footer."""
        panel_pos = (
            self.MENU_PANEL_RECT.x - self.PANEL_SHADOW_PAD,
            self.MENU_PANEL_RECT.y - self.PANEL_SHADOW_PAD,
        )
        surface.blit(self._menu_panel_surface, panel_pos)

        self._draw_title_block(surface)
        for button in self.buttons:
            button.draw(surface)
        self._draw_console_status(surface)

        self._draw_notification(surface)
        self._draw_footer_hint(surface)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the animated GIF frame, rounded panel, buttons, and overlays."""
        self.draw_background(surface)
        self.draw_foreground(surface)
