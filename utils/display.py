"""
Display, native window maximize, resize, and F11 fullscreen utilities for TITAN: Deep Dive.

Supports starting natively maximized on supported desktop OSes while keeping the
title bar intact, dynamic VIDEORESIZE updates, single-window F11 fullscreen toggling,
and crisp proportional scaling for fixed-design menu screens.
"""

import ctypes
import sys
import pygame

import settings


def enable_windows_dpi_awareness() -> None:
    """Prevent Windows DPI scaling from enlarging or clipping the game window."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class DisplayManager:
    """Manages a single resizable Pygame window with maximize and F11 fullscreen support."""

    MIN_WIDTH = 960
    MIN_HEIGHT = 640

    def __init__(self) -> None:
        self.windowed_size: tuple[int, int] = (
            settings.WINDOW_WIDTH,
            settings.WINDOW_HEIGHT,
        )
        self.is_fullscreen: bool = False
        self.was_maximized: bool = False
        self.surface: pygame.Surface | None = None
        self._virtual_backdrop: pygame.Surface | None = None
        self._virtual_backdrop_size: tuple[int, int] = (0, 0)

    def _get_win32_hwnd(self) -> int | None:
        """Return native Win32 window handle if running on Windows."""
        if sys.platform != "win32":
            return None
        try:
            return int(pygame.display.get_wm_info().get("window"))
        except Exception:
            return None

    def is_window_maximized(self) -> bool:
        """Return True if the native window is currently maximized."""
        hwnd = self._get_win32_hwnd()
        if hwnd is None:
            return False
        try:
            return bool(ctypes.windll.user32.IsZoomed(hwnd))
        except Exception:
            return False

    def maximize_window(self) -> None:
        """Maximize the resizable window while preserving its native title bar."""
        hwnd = self._get_win32_hwnd()
        if hwnd is not None:
            try:
                ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
                pygame.event.pump()
                self.surface = pygame.display.get_surface()
                return
            except Exception:
                pass

        # Safe cross-platform fallback if Win32 ShowWindow is unavailable
        try:
            desk_w, desk_h = pygame.display.get_desktop_sizes()[0]
            target = (max(self.MIN_WIDTH, desk_w - 40), max(self.MIN_HEIGHT, desk_h - 80))
            self.surface = pygame.display.set_mode(target, pygame.RESIZABLE)
        except Exception:
            pass

    def create_window(self, start_maximized: bool = True) -> pygame.Surface:
        """Create the single application display surface, optionally maximized."""
        self.surface = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
        if start_maximized:
            self.maximize_window()
        current = pygame.display.get_surface()
        if current is not None:
            self.surface = current
        return self.surface

    def handle_resize(self, width: int, height: int) -> pygame.Surface:
        """Handle live user resizing or native maximize/restore transitions."""
        clamped_w = max(self.MIN_WIDTH, width)
        clamped_h = max(self.MIN_HEIGHT, height)
        if not self.is_fullscreen:
            if (clamped_w, clamped_h) != (width, height):
                self.surface = pygame.display.set_mode(
                    (clamped_w, clamped_h), pygame.RESIZABLE
                )
            else:
                self.surface = pygame.display.get_surface()
            if not self.is_window_maximized():
                self.windowed_size = (clamped_w, clamped_h)
        else:
            self.surface = pygame.display.get_surface()
        return self.surface

    def toggle_fullscreen(self) -> pygame.Surface:
        """Switch seamlessly between windowed mode and fullscreen on the same window."""
        hwnd = self._get_win32_hwnd()
        try:
            desk_w, desk_h = pygame.display.get_desktop_sizes()[0]
        except Exception:
            desk_w, desk_h = self.windowed_size

        if not self.is_fullscreen:
            self.was_maximized = self.is_window_maximized()
            if not self.was_maximized and self.surface is not None:
                self.windowed_size = self.surface.get_size()

            if sys.platform == "win32":
                # Un-zoom before switching to NOFRAME so Windows doesn't clamp height to taskbar work area
                if hwnd is not None and self.was_maximized:
                    try:
                        ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    except Exception:
                        pass
                # Borderless desktop fullscreen avoids GPU mode-switch flicker/failures
                # and guarantees Alt-Tab + zero extra windows on Windows.
                self.surface = pygame.display.set_mode((desk_w, desk_h), pygame.NOFRAME)
                if hwnd is not None:
                    try:
                        ctypes.windll.user32.SetWindowPos(
                            hwnd, 0, 0, 0, desk_w, desk_h, 0x0040
                        )
                    except Exception:
                        pass
            else:
                try:
                    self.surface = pygame.display.set_mode(
                        (desk_w, desk_h), pygame.FULLSCREEN
                    )
                except pygame.error:
                    self.surface = pygame.display.set_mode(
                        (desk_w, desk_h), pygame.NOFRAME
                    )

            self.is_fullscreen = True
            pygame.event.pump()
            return pygame.display.get_surface() or self.surface

        # Returning from fullscreen -> windowed resizable
        self.is_fullscreen = False
        self.surface = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
        if hwnd is not None:
            try:
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                if self.was_maximized:
                    ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
            except Exception:
                pass
        pygame.event.pump()
        self.surface = pygame.display.get_surface() or self.surface
        return self.surface

    def get_size(self) -> tuple[int, int]:
        """Return active display surface dimensions."""
        surf = pygame.display.get_surface() or self.surface
        if surf is None:
            return self.windowed_size
        return surf.get_size()

    def get_virtual_transform(
        self,
        win_size: tuple[int, int],
        virtual_size: tuple[int, int] = (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT),
        horizontal_align: str = "center",
    ) -> tuple[float, int, int, int, int]:
        """Return (scale, offset_x, offset_y, scaled_w, scaled_h) for fixed-canvas screens."""
        win_w, win_h = win_size
        vw, vh = virtual_size
        scale = min(win_w / vw, win_h / vh)
        sw = max(1, int(round(vw * scale)))
        sh = max(1, int(round(vh * scale)))
        ox = 0 if horizontal_align == "left" else (win_w - sw) // 2
        oy = (win_h - sh) // 2
        return scale, ox, oy, sw, sh

    def map_mouse_to_virtual(
        self,
        pos: tuple[int, int],
        win_size: tuple[int, int],
        virtual_size: tuple[int, int] = (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT),
        horizontal_align: str = "center",
    ) -> tuple[int, int]:
        """Convert physical window mouse position to 1200x800 virtual screen coords."""
        scale, ox, oy, _, _ = self.get_virtual_transform(
            win_size, virtual_size, horizontal_align=horizontal_align
        )
        vx = int((pos[0] - ox) / max(1e-5, scale))
        vy = int((pos[1] - oy) / max(1e-5, scale))
        vx = max(0, min(virtual_size[0] - 1, vx))
        vy = max(0, min(virtual_size[1] - 1, vy))
        return (vx, vy)

    def _get_backdrop(self, size: tuple[int, int]) -> pygame.Surface:
        """Cache a smooth deep-ocean background fill for virtual letterbox borders."""
        if self._virtual_backdrop is not None and self._virtual_backdrop_size == size:
            return self._virtual_backdrop
        w, h = size
        surf = pygame.Surface((w, h))
        top = (8, 22, 34)
        bot = (4, 12, 20)
        for y in range(h):
            t = y / max(1, h - 1)
            col = (
                int(top[0] + (bot[0] - top[0]) * t),
                int(top[1] + (bot[1] - top[1]) * t),
                int(top[2] + (bot[2] - top[2]) * t),
            )
            pygame.draw.line(surf, col, (0, y), (w, y))
        self._virtual_backdrop = surf
        self._virtual_backdrop_size = size
        return surf

    def composite_virtual(
        self,
        dest_surface: pygame.Surface,
        virtual_surface: pygame.Surface,
        horizontal_align: str = "center",
        draw_backdrop: bool = True,
    ) -> None:
        """Render a fixed-resolution virtual screen scaled proportionally onto dest_surface."""
        win_size = dest_surface.get_size()
        if win_size == virtual_surface.get_size():
            dest_surface.blit(virtual_surface, (0, 0))
            return

        _, ox, oy, sw, sh = self.get_virtual_transform(
            win_size,
            virtual_surface.get_size(),
            horizontal_align=horizontal_align,
        )
        if draw_backdrop:
            dest_surface.blit(self._get_backdrop(win_size), (0, 0))
        scaled = pygame.transform.smoothscale(virtual_surface, (sw, sh))
        dest_surface.blit(scaled, (ox, oy))
