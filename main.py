"""
Entry point for TITAN: Deep Dive.

Initializes Pygame, configures the window and ScreenManager, registers
screens, and runs the main game loop.
"""

import sys
import pygame

import settings
from screens.architect_mode import ArchitectModeScreen
from screens.gameplay import GameplayScreen
from screens.how_to_play import HowToPlayScreen
from screens.level_select import LevelSelectionScreen
from screens.menu import MainMenuScreen
from screens.result_screen import ResultScreen
from screens.screen_manager import ScreenManager
from utils.display import DisplayManager, enable_windows_dpi_awareness


class TitanGame:
    """Main application class managing the Pygame window, ScreenManager, and loop."""

    def __init__(self, start_maximized: bool = True) -> None:
        """Initialize Pygame, window surface, clock, and screen manager."""
        enable_windows_dpi_awareness()
        pygame.init()
        pygame.display.set_caption(settings.WINDOW_TITLE)

        self.display_manager = DisplayManager()
        self.screen = self.display_manager.create_window(start_maximized=start_maximized)
        self._virtual_surface = pygame.Surface(
            (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT),
            pygame.SRCALPHA,
        )
        self.clock = pygame.time.Clock()
        self.running = True

        self.screen_manager = ScreenManager()
        self.screen_manager.on_resize(*self.screen.get_size())
        self.screen_manager.add_screen("menu", MainMenuScreen(self.screen_manager))
        self.screen_manager.add_screen(
            "level_select", LevelSelectionScreen(self.screen_manager)
        )
        self.screen_manager.add_screen(
            "how_to_play", HowToPlayScreen(self.screen_manager)
        )
        self.screen_manager.add_screen(
            "architect_mode", ArchitectModeScreen(self.screen_manager)
        )
        self.screen_manager.add_screen(
            "gameplay", GameplayScreen(self.screen_manager)
        )
        self.screen_manager.add_screen(
            "result", ResultScreen(self.screen_manager)
        )
        self.screen_manager.set_screen("menu")

    def toggle_fullscreen(self) -> None:
        """Toggle F11 fullscreen mode and update active layout dimensions."""
        self.screen = self.display_manager.toggle_fullscreen()
        self.screen_manager.on_resize(*self.screen.get_size())

    def _translate_event_for_screen(self, event: pygame.event.Event) -> pygame.event.Event:
        """Map mouse coordinates to virtual 1200x800 when displaying fixed-canvas screens."""
        cur = self.screen_manager.current_screen
        if cur is not None and cur.supports_native_resize:
            return event
        win_size = self.screen.get_size()
        if win_size == (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT):
            return event
        if event.type in (
            pygame.MOUSEMOTION,
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
        ):
            align = (
                getattr(cur, "ui_horizontal_align", "center")
                if cur is not None
                else "center"
            )
            mapped = self.display_manager.map_mouse_to_virtual(
                event.pos, win_size, horizontal_align=align
            )
            attrs = event.dict.copy()
            attrs["pos"] = mapped
            return pygame.event.Event(event.type, attrs)
        return event

    def handle_events(self) -> None:
        """Process global display/quit events and forward input to the active screen."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                self.toggle_fullscreen()
                continue
            if event.type == pygame.VIDEORESIZE:
                self.screen = self.display_manager.handle_resize(event.w, event.h)
                self.screen_manager.on_resize(*self.screen.get_size())
                continue
            self.screen_manager.handle_event(self._translate_event_for_screen(event))

    def update(self, delta_time: float) -> None:
        """Update the active screen and check for requested application exit."""
        self.screen_manager.update(delta_time)
        if self.screen_manager.should_quit:
            self.running = False

    def draw(self) -> None:
        """Render the active screen cleanly onto the display surface."""
        cur = self.screen_manager.current_screen
        win_size = self.screen.get_size()
        if (cur is not None and cur.supports_native_resize) or win_size == (
            settings.WINDOW_WIDTH,
            settings.WINDOW_HEIGHT,
        ):
            self.screen_manager.draw(self.screen)
        elif cur is not None and cur.draw_background(self.screen):
            self._virtual_surface.fill((0, 0, 0, 0))
            cur.draw_foreground(self._virtual_surface)
            align = getattr(cur, "ui_horizontal_align", "center")
            self.display_manager.composite_virtual(
                self.screen,
                self._virtual_surface,
                horizontal_align=align,
                draw_backdrop=False,
            )
        else:
            self.screen_manager.draw(self._virtual_surface)
            self.display_manager.composite_virtual(self.screen, self._virtual_surface)
        pygame.display.flip()

    def run(self) -> None:
        """Run the main game loop and shut down cleanly on exit."""
        try:
            while self.running:
                # Cap delta_time to avoid large jumps when dragging/pausing the window
                delta_time = min(self.clock.tick(settings.FPS) / 1000.0, 0.1)
                self.handle_events()
                self.update(delta_time)
                if not self.running:
                    break
                self.draw()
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
