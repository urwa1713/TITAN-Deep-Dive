"""
Screen manager module for TITAN: Deep Dive.

Registers named screen instances, tracks the active screen, and forwards
events, updates, and rendering calls without opening extra windows.
"""

import pygame
from screens.base_screen import BaseScreen


class ScreenManager:
    """Coordinates transitions and lifecycle calls between application screens."""

    def __init__(self) -> None:
        """Initialize an empty screen registry and quit flag."""
        self.screens: dict[str, BaseScreen] = {}
        self.current_screen: BaseScreen | None = None
        self.current_screen_name: str | None = None
        self.viewport_size: tuple[int, int] = (1200, 800)
        self.should_quit: bool = False

    def add_screen(self, name: str, screen: BaseScreen) -> None:
        """Register a screen instance under a unique string name."""
        self.screens[name] = screen

    def set_screen(self, name: str, **kwargs) -> None:
        """Switch the active screen to a registered screen and call on_enter."""
        if name not in self.screens:
            raise ValueError(f"Screen '{name}' is not registered in ScreenManager.")

        self.current_screen_name = name
        self.current_screen = self.screens[name]
        if self.current_screen.supports_native_resize:
            self.current_screen.on_resize(*self.viewport_size)
        self.current_screen.on_enter(**kwargs)

    def on_resize(self, width: int, height: int) -> None:
        """Update tracked viewport size and notify resize-aware screens."""
        self.viewport_size = (width, height)
        for screen in self.screens.values():
            if screen.supports_native_resize:
                screen.on_resize(width, height)

    def request_quit(self) -> None:
        """Signal the main application loop to exit cleanly."""
        self.should_quit = True

    def handle_event(self, event: pygame.event.Event) -> None:
        """Forward a Pygame event to the currently active screen."""
        if self.current_screen is not None:
            self.current_screen.handle_event(event)

    def update(self, delta_time: float) -> None:
        """Update the currently active screen."""
        if self.current_screen is not None:
            self.current_screen.update(delta_time)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the currently active screen onto the display surface."""
        if self.current_screen is not None:
            self.current_screen.draw(surface)
