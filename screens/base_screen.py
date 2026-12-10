"""
Base screen module for TITAN: Deep Dive.

Defines the shared interface that all game screens (Main Menu, Level Select,
Gameplay, Architect Mode, Result Screen) inherit from.
"""

from typing import TYPE_CHECKING
import pygame

if TYPE_CHECKING:
    from screens.screen_manager import ScreenManager


class BaseScreen:
    """Abstract base class for all application screens."""

    supports_native_resize: bool = False

    def __init__(self, screen_manager: "ScreenManager") -> None:
        """Store a reference to the managing ScreenManager instance."""
        self.screen_manager = screen_manager

    def on_enter(self, **kwargs) -> None:
        """Called whenever this screen becomes the active screen."""
        pass

    def on_resize(self, width: int, height: int) -> None:
        """Called when the display window changes dimensions."""
        pass

    def handle_event(self, event: pygame.event.Event) -> None:
        """Process a single Pygame event."""
        pass

    def update(self, delta_time: float) -> None:
        """Update screen state based on elapsed frame time in seconds."""
        pass

    def draw(self, surface: pygame.Surface) -> None:
        """Render this screen onto the target Pygame display surface."""
        pass
