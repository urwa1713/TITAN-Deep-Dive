"""
Shared Pygame drawing functions for TITAN: Deep Dive.

Handles rendering the Stage 1 underwater background, title header,
map grid area, and reserved HUD panel frame using basic Pygame shapes.
"""

import pygame
import settings


def draw_background(surface: pygame.Surface) -> None:
    """Fill the window with the deep navy underwater background."""
    surface.fill(settings.BACKGROUND_COLOR)


def draw_header(
    surface: pygame.Surface,
    title_font: pygame.font.Font,
    subtitle_font: pygame.font.Font,
) -> None:
    """Draw the top header bar displaying the game title and subtitle."""
    header_rect = pygame.Rect(
        settings.UI_PADDING,
        settings.HEADER_TOP_MARGIN,
        settings.WINDOW_WIDTH - (settings.UI_PADDING * 2),
        settings.HEADER_HEIGHT,
    )
    pygame.draw.rect(surface, settings.PANEL_BG_COLOR, header_rect, border_radius=6)
    pygame.draw.rect(surface, settings.BORDER_COLOR, header_rect, width=1, border_radius=6)

    title_surface = title_font.render(settings.WINDOW_TITLE, True, settings.TEXT_COLOR)
    subtitle_surface = subtitle_font.render(settings.SUBTITLE_TEXT, True, settings.SUBTEXT_COLOR)

    total_text_height = (
        title_surface.get_height()
        + settings.HEADER_TEXT_GAP
        + subtitle_surface.get_height()
    )
    text_start_y = header_rect.y + (header_rect.height - total_text_height) // 2

    # Small vertical cyan accent strip aligned with the centered header text block
    accent_bar = pygame.Rect(
        header_rect.x + 14,
        text_start_y,
        4,
        total_text_height,
    )
    pygame.draw.rect(surface, settings.ACCENT_COLOR, accent_bar, border_radius=2)

    text_x = accent_bar.right + 14
    title_y = text_start_y
    subtitle_y = title_y + title_surface.get_height() + settings.HEADER_TEXT_GAP

    surface.blit(title_surface, (text_x, title_y))
    surface.blit(subtitle_surface, (text_x, subtitle_y))


def draw_map_grid(surface: pygame.Surface) -> None:
    """Draw the underwater map area and subtle square grid lines."""
    map_rect = pygame.Rect(
        settings.MAP_X,
        settings.MAP_Y,
        settings.MAP_WIDTH,
        settings.MAP_HEIGHT,
    )

    # Fill the designated map area with underwater water colour
    pygame.draw.rect(surface, settings.WATER_COLOR, map_rect)

    # Draw subtle alternating depth band near the bottom of the trench
    deep_band_height = settings.GRID_CELL_SIZE * 4
    deep_band_rect = pygame.Rect(
        settings.MAP_X,
        settings.MAP_Y + settings.MAP_HEIGHT - deep_band_height,
        settings.MAP_WIDTH,
        deep_band_height,
    )
    pygame.draw.rect(surface, settings.WATER_DEEP_COLOR, deep_band_rect)

    # Draw vertical grid lines inside the map area
    for col in range(1, settings.GRID_COLUMNS):
        x = settings.MAP_X + (col * settings.GRID_CELL_SIZE)
        pygame.draw.line(
            surface,
            settings.GRID_LINE_COLOR,
            (x, settings.MAP_Y),
            (x, settings.MAP_Y + settings.MAP_HEIGHT),
            1,
        )

    # Draw horizontal grid lines inside the map area
    for row in range(1, settings.GRID_ROWS):
        y = settings.MAP_Y + (row * settings.GRID_CELL_SIZE)
        pygame.draw.line(
            surface,
            settings.GRID_LINE_COLOR,
            (settings.MAP_X, y),
            (settings.MAP_X + settings.MAP_WIDTH, y),
            1,
        )

    # Draw a crisp outer border around the map area
    pygame.draw.rect(surface, settings.BORDER_COLOR, map_rect, width=2)


def draw_reserved_hud_area(surface: pygame.Surface) -> None:
    """Draw a clean, empty panel frame reserving space for future HUD widgets."""
    hud_rect = pygame.Rect(
        settings.HUD_X,
        settings.HUD_Y,
        settings.HUD_PANEL_WIDTH,
        settings.HUD_HEIGHT,
    )
    pygame.draw.rect(surface, settings.PANEL_BG_COLOR, hud_rect, border_radius=6)
    pygame.draw.rect(surface, settings.BORDER_COLOR, hud_rect, width=1, border_radius=6)
