"""
General helper functions for TITAN: Deep Dive.

Provides safe font loading and small coordinate/layout utilities used
across screens and rendering helpers.
"""

import os
import pygame


def get_project_root() -> str:
    """Return the absolute path to the TITAN project root directory."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_font(font_name: str, size: int, bold: bool = False) -> pygame.font.Font:
    """
    Create a Pygame font using a system font, falling back safely to the
    default Pygame font if the requested family is unavailable.
    """
    try:
        matched_path = pygame.font.match_font(font_name, bold=bold)
        if matched_path:
            return pygame.font.Font(matched_path, size)
    except Exception:
        pass
    return pygame.font.Font(None, size)
