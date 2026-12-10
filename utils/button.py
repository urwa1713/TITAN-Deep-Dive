"""
Reusable UI Button component for TITAN: Deep Dive.

Implements rounded translucent glass buttons using the shared TITAN
interaction standard: Deep Teal surfaces, Ocean Slate muted borders,
Soft Sand primary labels, and Sea-Glass Teal hover/focus highlights.
"""

from typing import Callable
import pygame
import settings


ColorLike = tuple[int, int, int] | tuple[int, int, int, int]


def _to_rgba(color: ColorLike, default_alpha: int = 255) -> tuple[int, int, int, int]:
    """Normalize an RGB or RGBA colour tuple to a 4-channel RGBA tuple."""
    if len(color) == 4:
        return color  # type: ignore[return-value]
    return (color[0], color[1], color[2], default_alpha)


def _lerp_color(
    color_a: ColorLike,
    color_b: ColorLike,
    factor: float,
) -> tuple[int, int, int, int]:
    """Linearly interpolate between two RGB/RGBA colours with factor in [0.0, 1.0]."""
    a = _to_rgba(color_a)
    b = _to_rgba(color_b)
    clamped = max(0.0, min(1.0, factor))
    return (
        int(a[0] + (b[0] - a[0]) * clamped),
        int(a[1] + (b[1] - a[1]) * clamped),
        int(a[2] + (b[2] - a[2]) * clamped),
        int(a[3] + (b[3] - a[3]) * clamped),
    )


class Button:
    """Interactive rounded-glass button with hover, focus, and click states."""

    SHADOW_PAD = 8

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        font: pygame.font.Font,
        callback: Callable[[], None] | None = None,
        normal_color: ColorLike = (*settings.UI_PANEL, 108),
        hover_color: ColorLike = (38, 76, 96, 142),
        text_color: ColorLike = settings.UI_PRIMARY_TEXT,
        border_color: ColorLike = (*settings.UI_MUTED_BORDER, 170),
        hover_border_color: ColorLike = (*settings.UI_HOVER_ACCENT, 235),
        click_color: ColorLike = (20, 44, 56, 165),
        disabled_color: ColorLike = (20, 40, 50, 95),
        accent_color: ColorLike | None = None,
        border_radius: int = 14,
        enabled: bool = True,
    ) -> None:
        """Configure button geometry, appearance, state, and click callback."""
        self.rect = rect
        self.label = label
        self.font = font
        self.callback = callback

        self.normal_color = normal_color
        self.hover_color = hover_color
        self.text_color = text_color
        self.border_color = border_color
        self.hover_border_color = hover_border_color
        self.click_color = click_color
        self.disabled_color = disabled_color
        self.accent_color = (
            accent_color if accent_color is not None else settings.UI_HOVER_ACCENT
        )
        self.border_radius = border_radius

        self.enabled = enabled
        self.hovered = False
        self.is_focused = False

        self._is_pressed = False
        self._hover_progress = 0.0
        self._click_flash_timer = 0.0

        # Pre-allocated offscreen SRCALPHA surface for soft shadows and glass blending
        pad = self.SHADOW_PAD * 2
        self._surface = pygame.Surface(
            (self.rect.width + pad, self.rect.height + pad), pygame.SRCALPHA
        )

    def is_hovered(self, mouse_position: tuple[int, int]) -> bool:
        """Return True if the button is enabled and the cursor is inside it."""
        return self.enabled and self.rect.collidepoint(mouse_position)

    def trigger(self) -> None:
        """Activate the button callback once and display brief click feedback."""
        if not self.enabled:
            return
        self._click_flash_timer = 0.14
        if self.callback is not None:
            self.callback()

    def handle_event(self, event: pygame.event.Event) -> bool:
        """
        Handle mouse motion and left-click events.

        Returns True when a click activation occurred on this button.
        """
        if not self.enabled:
            self.hovered = False
            self._is_pressed = False
            return False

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
        """Animate hover transitions and click feedback timers."""
        if not self.enabled:
            self._hover_progress = 0.0
            self._click_flash_timer = 0.0
            return

        target_hover = 1.0 if (self.hovered or self.is_focused) else 0.0
        transition_speed = 8.0
        if self._hover_progress < target_hover:
            self._hover_progress = min(
                target_hover, self._hover_progress + transition_speed * delta_time
            )
        elif self._hover_progress > target_hover:
            self._hover_progress = max(
                target_hover, self._hover_progress - transition_speed * delta_time
            )

        if self._click_flash_timer > 0.0:
            self._click_flash_timer = max(0.0, self._click_flash_timer - delta_time)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the rounded transparent glass button onto surface."""
        pad = self.SHADOW_PAD
        needed_size = (self.rect.width + pad * 2, self.rect.height + pad * 2)
        if self._surface.get_size() != needed_size:
            self._surface = pygame.Surface(needed_size, pygame.SRCALPHA)

        self._surface.fill((0, 0, 0, 0))
        local_rect = pygame.Rect(pad, pad, self.rect.width, self.rect.height)
        accent_rgb = _to_rgba(self.accent_color)[:3]

        if not self.enabled:
            fill_color = _to_rgba(self.disabled_color)
            outline_color = (*settings.UI_LOCKED, 145)
            label_color = settings.UI_LOCKED
        elif self._is_pressed or self._click_flash_timer > 0.0:
            fill_color = _to_rgba(self.click_color)
            outline_color = (*accent_rgb, 240)
            label_color = _to_rgba(self.text_color)[:3]
        else:
            fill_color = _lerp_color(
                self.normal_color, self.hover_color, self._hover_progress
            )
            outline_color = _lerp_color(
                self.border_color, self.hover_border_color, self._hover_progress
            )
            label_color = _to_rgba(self.text_color)[:3]

        # 1. Soft subtle drop shadow
        for step in range(3, 0, -1):
            shadow_rect = local_rect.move(0, 2).inflate(step * 2, step * 2)
            pygame.draw.rect(
                self._surface,
                (4, 10, 14, 12),
                shadow_rect,
                border_radius=self.border_radius + step,
            )

        # 2. Soft, low-opacity Sea-Glass Teal glow on hover or focus
        if self.enabled and (self.hovered or self.is_focused):
            active_mix = max(self._hover_progress, 0.75 if self.is_focused else 0.0)
            for step, alpha_base in ((4, 16), (2, 26)):
                glow_rect = local_rect.inflate(step * 2, step * 2)
                pygame.draw.rect(
                    self._surface,
                    (*settings.UI_HOVER_GLOW, int(alpha_base * active_mix)),
                    glow_rect,
                    width=2,
                    border_radius=self.border_radius + step,
                )

        # 3. Transparent Deep Teal glass body and subtle top edge sheen
        pygame.draw.rect(
            self._surface,
            fill_color,
            local_rect,
            border_radius=self.border_radius,
        )
        if self.enabled:
            sheen_alpha = int(28 + 26 * self._hover_progress)
            pygame.draw.line(
                self._surface,
                (*accent_rgb, sheen_alpha),
                (local_rect.left + self.border_radius, local_rect.top + 1),
                (local_rect.right - self.border_radius, local_rect.top + 1),
                1,
            )

        # 4. Thin subtle border (Ocean Slate normal, Sea-Glass Teal hover/focus)
        pygame.draw.rect(
            self._surface,
            outline_color,
            local_rect,
            width=1,
            border_radius=self.border_radius,
        )

        # 5. Restrained rounded focus/hover indicator pill
        if self.enabled:
            active_mix = max(self._hover_progress, 1.0 if self.is_focused else 0.0)
            dot_color = _lerp_color(
                (*settings.UI_MUTED_BORDER, 140),
                (*accent_rgb, 235),
                active_mix,
            )
            pill_h = 16 if self.is_focused else 10
            pill_rect = pygame.Rect(
                local_rect.left + 14,
                local_rect.centery - pill_h // 2,
                3,
                pill_h,
            )
            pygame.draw.rect(self._surface, dot_color, pill_rect, border_radius=2)

            if self.is_focused:
                right_pill = pygame.Rect(
                    local_rect.right - 17,
                    local_rect.centery - 8,
                    3,
                    16,
                )
                pygame.draw.rect(
                    self._surface, (*accent_rgb, 220), right_pill, border_radius=2
                )

        # 6. Centered label in primary text colour
        text_surface = self.font.render(self.label, True, label_color)
        text_rect = text_surface.get_rect(center=local_rect.center)
        self._surface.blit(text_surface, text_rect)

        draw_pos = (
            (self.rect.x - pad, self.rect.y - pad + 1)
            if self._is_pressed
            else (self.rect.x - pad, self.rect.y - pad)
        )
        surface.blit(self._surface, draw_pos)
