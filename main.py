"""
Entry point for TITAN: Deep Dive.

Initializes Pygame, creates the game window, and runs the main game loop
for the Stage 1 foundation.
"""

import ctypes
import sys
import pygame

import settings
from utils.drawing import (
    draw_background,
    draw_header,
    draw_map_grid,
    draw_reserved_hud_area,
)
from utils.helpers import load_font


def enable_windows_dpi_awareness() -> None:
    """
    Prevent Windows DPI scaling from enlarging and clipping the 1200x800
    window on high-DPI displays.
    """
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class TitanGame:
    """Main application class managing the Pygame window and game loop."""

    def __init__(self) -> None:
        """Initialize Pygame, window surface, clock, and fonts."""
        enable_windows_dpi_awareness()
        pygame.init()
        pygame.display.set_caption(settings.WINDOW_TITLE)

        self.screen = pygame.display.set_mode(
            (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
        )
        self.clock = pygame.time.Clock()
        self.running = True

        self.title_font = load_font(
            settings.FONT_FAMILY, settings.TITLE_FONT_SIZE, bold=True
        )
        self.subtitle_font = load_font(
            settings.FONT_FAMILY, settings.SUBTITLE_FONT_SIZE, bold=False
        )

    def handle_events(self) -> None:
        """Process all pending Pygame events."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

    def update(self) -> None:
        """Update the current game state (reserved for future stages)."""
        pass

    def draw(self) -> None:
        """Render the current frame to the display surface."""
        draw_background(self.screen)
        draw_header(self.screen, self.title_font, self.subtitle_font)
        draw_map_grid(self.screen)
        draw_reserved_hud_area(self.screen)
        pygame.display.flip()

    def run(self) -> None:
        """Run the main game loop and shut down cleanly on exit."""
        try:
            while self.running:
                self.handle_events()
                self.update()
                self.draw()
                self.clock.tick(settings.FPS)
        finally:
            pygame.quit()


def main() -> None:
    """Launch the TITAN: Deep Dive application."""
    try:
        app = TitanGame()
        app.run()
    except pygame.error as exc:
        print(f"Pygame error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
