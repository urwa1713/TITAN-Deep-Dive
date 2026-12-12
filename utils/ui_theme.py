"""
Shared UI theme, glass rendering, font loading, and background helpers for
TITAN: Deep Dive.

Centralizes rounded Deep Teal glass surface rendering, Sea-Glass Teal hover
accents, Georgia/Segoe UI font selection, text wrapping, and proportional
cover-fit background loading so all screens stay visually consistent.
"""

import os
import sys
import pygame
from PIL import Image, ImageOps

import settings
from utils.helpers import get_project_root, load_font


def load_ui_font(
    preferred_families: tuple[str, ...],
    size: int,
    bold: bool = False,
) -> pygame.font.Font:
    """Load the first matching system font via the shared load_font helper."""
    for family in preferred_families:
        if pygame.font.match_font(family, bold=bold):
            return load_font(family, size, bold=bold)
    return load_font(settings.FONT_FAMILY, size, bold=bold)


def wrap_text(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
    """Split text into lines that fit within max_width pixels."""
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


_BG_SURFACE_CACHE: dict[tuple[tuple[int, int], int], pygame.Surface] = {}


def load_underwater_background(
    veil_alpha: int = 122,
    size: tuple[int, int] | None = None,
) -> pygame.Surface:
    """
    Load assets/images/main_menu_background.jpeg with Pillow, cover-fit it
    proportionally to target size using LANCZOS (center-cropped), cache by size,
    and apply a subtle dark translucent veil for readable glass overlays.
    """
    target_size = size or (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
    target_size = (max(1, int(target_size[0])), max(1, int(target_size[1])))
    cache_key = (target_size, int(veil_alpha))
    cached = _BG_SURFACE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    image_path = os.path.join(
        get_project_root(), "assets", "images", "main_menu_background.jpeg"
    )
    if not os.path.isfile(image_path):
        error = FileNotFoundError(
            f"Required underwater background image not found: {image_path}"
        )
        print(f"[ERROR] {error}", file=sys.stderr)
        raise error

    try:
        with Image.open(image_path) as img:
            rgb = img.convert("RGB")
            fitted = ImageOps.fit(
                rgb,
                target_size,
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
            f"[ERROR] Failed to load underwater background '{image_path}': {exc}",
            file=sys.stderr,
        )
        raise

    veil = pygame.Surface(target_size, pygame.SRCALPHA)
    veil.fill((6, 14, 22, veil_alpha))
    bg_surface.blit(veil, (0, 0))
    if len(_BG_SURFACE_CACHE) >= 16:
        _BG_SURFACE_CACHE.clear()
    _BG_SURFACE_CACHE[cache_key] = bg_surface
    return bg_surface


def build_glass_panel(
    width: int,
    height: int,
    radius: int = 16,
    fill_alpha: int = 112,
    border_color: tuple[int, int, int] = settings.UI_MUTED_BORDER,
    border_alpha: int = 175,
    shadow_pad: int = 8,
    glow: bool = False,
) -> pygame.Surface:
    """
    Pre-render a rounded Deep Teal glass panel surface with soft shadow,
    subtle inner rim, and thin Ocean Slate or Sea-Glass Teal border.
    """
    surface = pygame.Surface(
        (width + shadow_pad * 2, height + shadow_pad * 2), pygame.SRCALPHA
    )
    panel_rect = pygame.Rect(shadow_pad, shadow_pad, width, height)

    # Soft drop shadow
    for step in range(4, 0, -1):
        shadow_rect = panel_rect.move(0, 3).inflate(step * 2, step * 2)
        pygame.draw.rect(
            surface,
            (4, 10, 14, 12),
            shadow_rect,
            border_radius=radius + step,
        )

    # Optional restrained Sea-Glass Teal glow
    if glow:
        for step, alpha_val in ((4, 14), (2, 24)):
            glow_rect = panel_rect.inflate(step * 2, step * 2)
            pygame.draw.rect(
                surface,
                (*settings.UI_HOVER_GLOW, alpha_val),
                glow_rect,
                width=2,
                border_radius=radius + step,
            )

    # Translucent Deep Teal fill, subtle inner rim, and thin border
    pygame.draw.rect(
        surface,
        (*settings.UI_PANEL, fill_alpha),
        panel_rect,
        border_radius=radius,
    )
    pygame.draw.rect(
        surface,
        (*settings.UI_MUTED_BORDER, 50),
        panel_rect.inflate(-8, -8),
        width=1,
        border_radius=max(4, radius - 4),
    )
    pygame.draw.rect(
        surface,
        (*border_color, border_alpha),
        panel_rect,
        width=1,
        border_radius=radius,
    )
    return surface


def draw_screen_header(
    surface: pygame.Surface,
    title_font: pygame.font.Font,
    subtitle_font: pygame.font.Font,
    title: str,
    subtitle: str,
    top_y: int = 34,
) -> int:
    """
    Draw a centered Georgia Bold Ice Mist heading, Pale Seafoam subtitle,
    and Ocean Slate / Sea-Glass Teal separator. Returns separator Y coordinate.
    """
    center_x = settings.WINDOW_WIDTH // 2

    title_surf = title_font.render(title, True, settings.UI_TITLE_TEXT)
    title_rect = title_surf.get_rect(centerx=center_x, top=top_y)
    surface.blit(title_surf, title_rect)

    subtitle_surf = subtitle_font.render(subtitle, True, settings.UI_BODY_TEXT)
    subtitle_rect = subtitle_surf.get_rect(
        centerx=center_x, top=title_rect.bottom + 6
    )
    surface.blit(subtitle_surf, subtitle_rect)

    sep_y = subtitle_rect.bottom + 14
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
    return sep_y
