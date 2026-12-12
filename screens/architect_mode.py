"""
Architect Mode screen module for TITAN: Deep Dive.

Provides an interactive AI visualization laboratory with an algorithm
selection panel (BFS, DFS, Dijkstra, A*, Flood Fill), central grid
visualizer with legend and playback controls, and an algorithm metrics panel
connected cleanly to algorithms/* via AlgorithmAdapter.
"""

import pygame

import settings
from screens.base_screen import BaseScreen
from screens.integrations import AlgorithmAdapter, AlgorithmDescriptor, AlgorithmRunResult
from utils.button import Button
from utils.ui_theme import (
    build_glass_panel,
    draw_screen_header,
    load_underwater_background,
    load_ui_font,
    wrap_text,
)


class ArchitectModeScreen(BaseScreen):
    """Interactive AI visualization screen for search and pathfinding algorithms."""

    GRID_COLS = 15
    GRID_ROWS = 11
    CELL_SIZE = 28
    SPEED_OPTIONS = (0.5, 1.0, 2.0, 4.0)
    BASE_STEP_INTERVAL = 0.14

    def __init__(self, screen_manager) -> None:
        """Initialize background, fonts, algorithm cards, grid, and controls."""
        super().__init__(screen_manager)

        self.fonts = {
            "header": load_ui_font(("georgia", "segoe ui"), 32, bold=True),
            "subtitle": load_ui_font(("segoe ui semilight", "segoe ui"), 15, bold=False),
            "panel_title": load_ui_font(("georgia", "segoe ui"), 17, bold=True),
            "alg_name": load_ui_font(("segoe ui semibold", "segoe ui"), 14, bold=False),
            "body": load_ui_font(("segoe ui semilight", "segoe ui"), 13, bold=False),
            "small": load_ui_font(("segoe ui semibold", "segoe ui"), 11, bold=False),
            "button": load_ui_font(("segoe ui semibold", "segoe ui"), 13, bold=False),
            "back": load_ui_font(("segoe ui semibold", "segoe ui"), 15, bold=False),
        }

        self._background_surface = load_underwater_background(veil_alpha=128)
        self._adapter = AlgorithmAdapter()
        self.selected_alg_index = 0
        self.hovered_alg_index: int | None = None

        # Pre-rendered glass panels for the three main regions
        self._left_rect = pygame.Rect(40, 144, 276, 548)
        self._center_rect = pygame.Rect(336, 144, 536, 548)
        self._right_rect = pygame.Rect(892, 144, 268, 548)

        self._left_panel = build_glass_panel(self._left_rect.width, self._left_rect.height)
        self._center_panel = build_glass_panel(self._center_rect.width, self._center_rect.height)
        self._right_panel = build_glass_panel(self._right_rect.width, self._right_rect.height)

        # Algorithm card hit rects inside left panel
        self._alg_rects = [
            pygame.Rect(
                self._left_rect.x + 18,
                self._left_rect.y + 58 + i * 94,
                self._left_rect.width - 36,
                84,
            )
            for i in range(len(self._adapter.algorithms))
        ]

        # Sample trench maze grid for visual demonstration (0 = water, 1 = rock)
        self._start_node = (1, 5)
        self._goal_node = (13, 5)
        self._sample_obstacles = {
            (4, 2), (4, 3), (4, 4), (4, 5), (4, 6), (4, 7),
            (7, 4), (7, 5), (7, 6), (7, 7), (7, 8), (7, 9),
            (10, 1), (10, 2), (10, 3), (10, 4), (10, 5), (10, 6),
        }
        # Weighted thermal-current cells (cost 4.0) to contrast Dijkstra/A* vs BFS
        self._sample_hazards = {(6, 2), (6, 3), (8, 2), (9, 8)}
        self._grid_matrix = self._build_grid_matrix()

        # Visualization playback state
        self._run_result: AlgorithmRunResult | None = None
        self._revealed_steps = 0
        self._playing = False
        self._step_timer = 0.0
        self._speed_index = 1  # 1.0x
        self._status_message = ""

        # Controls inside center panel & bottom back button
        self._control_buttons = self._create_control_buttons()
        self.back_button = self._create_back_button()
        self._refresh_selected_algorithm_state()

    def _build_grid_matrix(self) -> list[list[int]]:
        """Build 2D numeric grid matrix (0 water, 1 rock, 2 hazard) for algorithms."""
        matrix = [[0 for _ in range(self.GRID_COLS)] for _ in range(self.GRID_ROWS)]
        for col, row in self._sample_obstacles:
            if 0 <= row < self.GRID_ROWS and 0 <= col < self.GRID_COLS:
                matrix[row][col] = 1
        for col, row in self._sample_hazards:
            if 0 <= row < self.GRID_ROWS and 0 <= col < self.GRID_COLS:
                matrix[row][col] = 2
        return matrix

    def _button_palette_kwargs(self) -> dict:
        """Return shared official Deep Teal / Sea-Glass Teal Button style args."""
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
        return {
            "normal_color": (*panel_rgb, 118),
            "hover_color": (*hover_rgb, 154),
            "text_color": settings.UI_PRIMARY_TEXT,
            "border_color": (*settings.UI_MUTED_BORDER, 185),
            "hover_border_color": (*settings.UI_HOVER_ACCENT, 235),
            "click_color": (*press_rgb, 172),
            "accent_color": settings.UI_HOVER_ACCENT,
            "border_radius": 14,
        }

    def _create_control_buttons(self) -> list[Button]:
        """Create RUN, PAUSE, STEP, RESET, and SPEED buttons inside center panel."""
        kwargs = self._button_palette_kwargs()
        btn_y = self._center_rect.y + 474
        btn_h = 42
        specs = [
            ("RUN", 88, self._on_run),
            ("PAUSE", 88, self._on_pause),
            ("STEP", 88, self._on_step),
            ("RESET", 88, self._on_reset),
            (f"SPEED: {self.SPEED_OPTIONS[self._speed_index]}x", 116, self._on_cycle_speed),
        ]

        total_w = sum(w for _, w, _ in specs) + 10 * (len(specs) - 1)
        cursor_x = self._center_rect.centerx - total_w // 2
        buttons: list[Button] = []
        for label, width, cb in specs:
            buttons.append(
                Button(
                    rect=pygame.Rect(cursor_x, btn_y, width, btn_h),
                    label=label,
                    font=self.fonts["button"],
                    callback=cb,
                    **kwargs,
                )
            )
            cursor_x += width + 10
        return buttons

    def _create_back_button(self) -> Button:
        """Create bottom BACK TO MAIN MENU button."""
        kwargs = self._button_palette_kwargs()
        return Button(
            rect=pygame.Rect((settings.WINDOW_WIDTH - 256) // 2, 716, 256, 46),
            label="BACK TO MAIN MENU",
            font=self.fonts["back"],
            callback=lambda: self.screen_manager.set_screen("menu"),
            **kwargs,
        )

    @property
    def _current_alg(self) -> AlgorithmDescriptor:
        """Return currently selected algorithm descriptor."""
        return self._adapter.algorithms[self.selected_alg_index]

    def _refresh_selected_algorithm_state(self) -> None:
        """Reset playback and display accurate availability for selected algorithm."""
        self._playing = False
        self._revealed_steps = 0
        self._step_timer = 0.0
        self._run_result = None

        alg = self._current_alg
        if alg.available:
            self._status_message = f"{alg.name} ready. Press RUN or STEP to visualize."
        else:
            self._status_message = (
                f"{alg.name} unavailable: {alg.status_reason}."
            )

    def _ensure_algorithm_executed(self) -> bool:
        """Run the selected algorithm adapter once if available."""
        if self._run_result is not None:
            return self._run_result.available

        result = self._adapter.run_algorithm(
            self._current_alg,
            self._grid_matrix,
            self._start_node,
            self._goal_node,
        )
        self._run_result = result
        if not result.available:
            self._status_message = result.message
            return False
        return True

    def _on_run(self) -> None:
        """Start or resume animated algorithm step playback."""
        if not self._ensure_algorithm_executed():
            self._playing = False
            return
        assert self._run_result is not None
        if self._revealed_steps >= len(self._run_result.steps):
            self._revealed_steps = 0
        self._playing = True
        self._status_message = f"Running {self._current_alg.name}..."

    def _on_pause(self) -> None:
        """Pause playback while preserving the current trace progress."""
        self._playing = False
        if self._current_alg.available:
            self._status_message = f"{self._current_alg.name} paused."
        else:
            self._status_message = (
                f"{self._current_alg.name} unavailable: {self._current_alg.status_reason}."
            )

    def _on_step(self) -> None:
        """Advance visualization by one search step when available."""
        self._playing = False
        if not self._ensure_algorithm_executed():
            return
        assert self._run_result is not None
        total = len(self._run_result.steps)
        if self._revealed_steps < total:
            self._revealed_steps += 1
        self._status_message = (
            f"Step {self._revealed_steps}/{total}"
            if total > 0
            else f"{self._current_alg.name} completed (0 steps)."
        )

    def _on_reset(self) -> None:
        """Restore grid visualization to its initial state."""
        self._refresh_selected_algorithm_state()

    def _on_cycle_speed(self) -> None:
        """Cycle playback speed multiplier (0.5x -> 1x -> 2x -> 4x)."""
        self._speed_index = (self._speed_index + 1) % len(self.SPEED_OPTIONS)
        speed_val = self.SPEED_OPTIONS[self._speed_index]
        self._control_buttons[-1].label = f"SPEED: {speed_val}x"

    def on_enter(self, **kwargs) -> None:
        """Re-inspect algorithm modules cleanly when entering Architect Mode."""
        self._adapter = AlgorithmAdapter()
        self._refresh_selected_algorithm_state()

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle algorithm card selection, playback buttons, and navigation."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.selected_alg_index = (self.selected_alg_index - 1) % len(
                    self._adapter.algorithms
                )
                self._refresh_selected_algorithm_state()
                return
            if event.key == pygame.K_DOWN:
                self.selected_alg_index = (self.selected_alg_index + 1) % len(
                    self._adapter.algorithms
                )
                self._refresh_selected_algorithm_state()
                return
            if event.key == pygame.K_ESCAPE:
                self.screen_manager.set_screen("menu")
                return

        if event.type == pygame.MOUSEMOTION:
            self.hovered_alg_index = None
            for idx, rect in enumerate(self._alg_rects):
                if rect.collidepoint(event.pos):
                    self.hovered_alg_index = idx
                    break

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for idx, rect in enumerate(self._alg_rects):
                if rect.collidepoint(event.pos):
                    if self.selected_alg_index != idx:
                        self.selected_alg_index = idx
                        self._refresh_selected_algorithm_state()
                    return

        if self.back_button.handle_event(event):
            return

        for btn in self._control_buttons:
            if btn.handle_event(event):
                break

    def update(self, delta_time: float) -> None:
        """Advance step playback according to selected speed and animate buttons."""
        for btn in self._control_buttons:
            btn.update(delta_time)
        self.back_button.update(delta_time)

        if self._playing and self._run_result is not None and self._run_result.available:
            interval = self.BASE_STEP_INTERVAL / self.SPEED_OPTIONS[self._speed_index]
            self._step_timer += delta_time
            while self._step_timer >= interval:
                self._step_timer -= interval
                if self._revealed_steps < len(self._run_result.steps):
                    self._revealed_steps += 1
                else:
                    self._playing = False
                    self._status_message = f"{self._current_alg.name} visualization complete."
                    break

    # ------------------------------------------------------------------
    # Panel Renderers
    # ------------------------------------------------------------------

    def _draw_left_panel(self, surface: pygame.Surface) -> None:
        """Render the five selectable algorithm cards."""
        surface.blit(self._left_panel, (self._left_rect.x - 8, self._left_rect.y - 8))
        title = self.fonts["panel_title"].render("ALGORITHMS", True, settings.UI_TITLE_TEXT)
        surface.blit(title, (self._left_rect.x + 20, self._left_rect.y + 18))

        for idx, (alg, rect) in enumerate(zip(self._adapter.algorithms, self._alg_rects)):
            is_selected = idx == self.selected_alg_index
            is_hovered = idx == self.hovered_alg_index

            if is_selected or is_hovered:
                fill = (*settings.UI_PANEL, 165 if is_selected else 138)
                border = settings.UI_HOVER_ACCENT
            else:
                fill = (*settings.UI_PANEL, 95)
                border = settings.UI_MUTED_BORDER

            card_surf = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
            pygame.draw.rect(card_surf, fill, (0, 0, rect.width, rect.height), border_radius=14)
            pygame.draw.rect(
                card_surf,
                (*border, 225 if is_selected else 165),
                (0, 0, rect.width, rect.height),
                width=1,
                border_radius=14,
            )
            surface.blit(card_surf, rect.topleft)

            name_color = (
                settings.UI_HOVER_ACCENT if is_selected else settings.UI_PRIMARY_TEXT
            )
            surface.blit(
                self.fonts["alg_name"].render(alg.name, True, name_color),
                (rect.x + 14, rect.y + 10),
            )

            badge_text = "READY" if alg.available else "UNAVAILABLE"
            badge_color = (
                settings.UI_HOVER_ACCENT if alg.available else settings.UI_LOCKED
            )
            badge_surf = self.fonts["small"].render(badge_text, True, badge_color)
            surface.blit(
                badge_surf, (rect.right - 14 - badge_surf.get_width(), rect.y + 12)
            )

            desc_lines = wrap_text(self.fonts["body"], alg.short_description, rect.width - 28)
            for line_i, line in enumerate(desc_lines[:2]):
                surface.blit(
                    self.fonts["body"].render(line, True, settings.UI_BODY_TEXT),
                    (rect.x + 14, rect.y + 34 + line_i * 18),
                )

    def _draw_center_panel(self, surface: pygame.Surface) -> None:
        """Render the central search grid, legend, unavailable banner, and controls."""
        surface.blit(
            self._center_panel, (self._center_rect.x - 8, self._center_rect.y - 8)
        )
        title = self.fonts["panel_title"].render(
            "SEARCH GRID VISUALIZER", True, settings.UI_TITLE_TEXT
        )
        surface.blit(title, (self._center_rect.x + 22, self._center_rect.y + 18))

        grid_w = self.GRID_COLS * self.CELL_SIZE
        grid_h = self.GRID_ROWS * self.CELL_SIZE
        grid_x = self._center_rect.centerx - grid_w // 2
        grid_y = self._center_rect.y + 56

        # Determine active cells from real AlgorithmRunResult (empty if stub)
        visited_set: set[tuple[int, int]] = set()
        path_set: set[tuple[int, int]] = set()
        current_node: tuple[int, int] | None = None
        if self._run_result is not None and self._run_result.available:
            revealed = self._run_result.steps[: self._revealed_steps]
            visited_set = set(revealed)
            if revealed:
                current_node = revealed[-1]
            if self._revealed_steps >= len(self._run_result.steps):
                path_set = set(self._run_result.path)

        for row in range(self.GRID_ROWS):
            for col in range(self.GRID_COLS):
                cell_rect = pygame.Rect(
                    grid_x + col * self.CELL_SIZE,
                    grid_y + row * self.CELL_SIZE,
                    self.CELL_SIZE - 2,
                    self.CELL_SIZE - 2,
                )
                coord = (col, row)
                if coord == self._start_node:
                    color = settings.UI_HOVER_ACCENT
                elif coord == self._goal_node:
                    color = settings.UI_PRIMARY_TEXT
                elif coord in self._sample_obstacles:
                    color = (42, 54, 62)
                elif coord in path_set:
                    color = (128, 204, 188)
                elif coord == current_node:
                    color = settings.UI_HOVER_ACCENT
                elif coord in visited_set:
                    color = (56, 108, 108)
                elif coord in self._sample_hazards:
                    color = (74, 58, 48)
                else:
                    color = settings.UI_PANEL

                pygame.draw.rect(surface, color, cell_rect, border_radius=5)
                if coord == self._goal_node:
                    pygame.draw.rect(
                        surface, settings.UI_HOVER_ACCENT, cell_rect, width=2, border_radius=5
                    )
                elif coord == current_node:
                    pygame.draw.rect(
                        surface,
                        settings.UI_PRIMARY_TEXT,
                        cell_rect.inflate(-6, -6),
                        width=2,
                        border_radius=4,
                    )
                elif coord in path_set:
                    pygame.draw.rect(
                        surface,
                        settings.UI_PRIMARY_TEXT,
                        cell_rect.inflate(-8, -8),
                        width=1,
                        border_radius=3,
                    )
                else:
                    pygame.draw.rect(
                        surface,
                        settings.UI_MUTED_BORDER,
                        cell_rect,
                        width=1,
                        border_radius=5,
                    )

        # Legend row below grid
        legend_y = grid_y + grid_h + 16
        legend_items = [
            ("Start", settings.UI_HOVER_ACCENT),
            ("Goal", settings.UI_PRIMARY_TEXT),
            ("Rock", (42, 54, 62)),
            ("Hazard", (74, 58, 48)),
            ("Visited", (56, 108, 108)),
            ("Path", (128, 204, 188)),
        ]
        lx = self._center_rect.x + 28
        for name, swatch_color in legend_items:
            pygame.draw.rect(surface, swatch_color, (lx, legend_y + 2, 13, 13), border_radius=3)
            pygame.draw.rect(
                surface, settings.UI_MUTED_BORDER, (lx, legend_y + 2, 13, 13), width=1, border_radius=3
            )
            lbl = self.fonts["small"].render(name, True, settings.UI_BODY_TEXT)
            surface.blit(lbl, (lx + 18, legend_y + 1))
            lx += 18 + lbl.get_width() + 14

        # Honest status bar (reports pending algorithm modules cleanly)
        status_rect = pygame.Rect(
            self._center_rect.x + 24, legend_y + 30, self._center_rect.width - 48, 34
        )
        pygame.draw.rect(surface, (*settings.UI_PANEL, 165), status_rect, border_radius=10)
        pygame.draw.rect(
            surface, settings.UI_MUTED_BORDER, status_rect, width=1, border_radius=10
        )
        msg_color = (
            settings.UI_PRIMARY_TEXT if self._current_alg.available else settings.UI_BODY_TEXT
        )
        msg_surf = self.fonts["body"].render(self._status_message, True, msg_color)
        surface.blit(msg_surf, msg_surf.get_rect(center=status_rect.center))

        for btn in self._control_buttons:
            btn.draw(surface)

    def _draw_right_panel(self, surface: pygame.Surface) -> None:
        """Render algorithm information and authentic execution metrics."""
        surface.blit(self._right_panel, (self._right_rect.x - 8, self._right_rect.y - 8))
        alg = self._current_alg
        x = self._right_rect.x + 20
        y = self._right_rect.y + 18

        surface.blit(
            self.fonts["panel_title"].render("ALGORITHM INFO", True, settings.UI_TITLE_TEXT),
            (x, y),
        )
        y += 38

        surface.blit(
            self.fonts["panel_title"].render(alg.name, True, settings.UI_HOVER_ACCENT),
            (x, y),
        )
        y += 28

        status_text = "STATUS: READY" if alg.available else "STATUS: MODULE PENDING"
        status_color = (
            settings.UI_HOVER_ACCENT if alg.available else settings.UI_LOCKED
        )
        surface.blit(
            self.fonts["small"].render(status_text, True, status_color),
            (x, y),
        )
        y += 26

        for line in wrap_text(
            self.fonts["body"], alg.detailed_explanation, self._right_rect.width - 40
        ):
            surface.blit(self.fonts["body"].render(line, True, settings.UI_BODY_TEXT), (x, y))
            y += 20

        y += 14
        pygame.draw.line(
            surface,
            (*settings.UI_MUTED_BORDER, 135),
            (x, y),
            (self._right_rect.right - 20, y),
            1,
        )
        y += 16

        surface.blit(
            self.fonts["alg_name"].render("EXECUTION METRICS", True, settings.UI_PRIMARY_TEXT),
            (x, y),
        )
        y += 28

        if self._run_result is not None and self._run_result.available:
            nodes_val = str(self._run_result.nodes_explored)
            path_val = (
                f"{self._run_result.nodes_explored} reachable"
                if alg.key == "flood_fill"
                else str(self._run_result.path_length)
            )
            cost_val = (
                f"{self._run_result.path_cost:.1f}"
                if self._run_result.path_cost is not None
                else "N/A"
            )
            time_val = (
                f"{self._run_result.execution_ms:.2f} ms"
                if self._run_result.execution_ms is not None
                else "N/A"
            )
        elif alg.available:
            nodes_val = "Press RUN or STEP"
            path_val = "Press RUN or STEP"
            cost_val = "Press RUN or STEP"
            time_val = "Press RUN or STEP"
        else:
            nodes_val = "-- (Unavailable)"
            path_val = "-- (Unavailable)"
            cost_val = "-- (Unavailable)"
            time_val = "-- (Unavailable)"

        metrics = [
            ("Nodes Explored", nodes_val),
            ("Reachable Region" if alg.key == "flood_fill" else "Path Length", path_val),
            ("Not Applicable" if alg.key == "flood_fill" else "Path Cost", cost_val),
            ("Execution Time", time_val),
        ]
        for label, val in metrics:
            surface.blit(
                self.fonts["small"].render(label, True, settings.UI_SECONDARY_TEXT),
                (x, y),
            )
            val_color = (
                settings.UI_PRIMARY_TEXT if alg.available else settings.UI_LOCKED
            )
            surface.blit(self.fonts["body"].render(val, True, val_color), (x, y + 15))
            y += 42

    def _draw_footer_hint(self, surface: pygame.Surface) -> None:
        """Render bottom keyboard navigation hint."""
        hint = self.fonts["small"].render(
            "UP / DOWN: SWITCH ALGORITHM   |   ESC: MAIN MENU",
            True,
            settings.UI_BODY_TEXT,
        )
        surface.blit(
            hint,
            hint.get_rect(
                centerx=settings.WINDOW_WIDTH // 2, bottom=settings.WINDOW_HEIGHT - 12
            ),
        )

    def draw_background(self, surface: pygame.Surface) -> bool:
        """Render cover-fitted underwater background across the full surface."""
        size = surface.get_size()
        if size == (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT):
            surface.blit(self._background_surface, (0, 0))
        else:
            surface.blit(load_underwater_background(veil_alpha=128, size=size), (0, 0))
        return True

    def draw_foreground(self, surface: pygame.Surface) -> None:
        """Render Architect Mode header, 3-column panels, and controls."""
        draw_screen_header(
            surface,
            self.fonts["header"],
            self.fonts["subtitle"],
            "ARCHITECT MODE",
            "EXPLORE THE INTELLIGENCE BEHIND THE MISSION",
            top_y=28,
        )

        self._draw_left_panel(surface)
        self._draw_center_panel(surface)
        self._draw_right_panel(surface)

        self.back_button.draw(surface)
        self._draw_footer_hint(surface)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the complete Architect Mode screen."""
        self.draw_background(surface)
        self.draw_foreground(surface)
