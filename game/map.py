"""
Underwater map module for TITAN: Deep Dive.

Stores the 2D trench grid, cell types (water, rock, hazard, start,
research data, researcher, extraction), exploration visibility state,
collision/walkability checks, and coordinate conversions.
"""

import settings


GridCoord = tuple[int, int]

CELL_WATER = 0
CELL_ROCK = 1
CELL_HAZARD = 2
CELL_START = 3
CELL_DATA = 4
CELL_RESEARCHER = 5
CELL_EXTRACTION = 6

VALID_CELL_TYPES: frozenset[int] = frozenset({
    CELL_WATER,
    CELL_ROCK,
    CELL_HAZARD,
    CELL_START,
    CELL_DATA,
    CELL_RESEARCHER,
    CELL_EXTRACTION,
})


class GameMap:
    """Represents the 2D underwater grid world for a TITAN mission."""

    _DIRECTIONS: tuple[GridCoord, ...] = ((0, -1), (1, 0), (0, 1), (-1, 0))

    def __init__(
        self,
        columns: int = settings.GRID_COLUMNS,
        rows: int = settings.GRID_ROWS,
        cell_size: int = settings.GRID_CELL_SIZE,
        origin_x: int = settings.MAP_X,
        origin_y: int = settings.MAP_Y,
    ) -> None:
        """Initialize an empty underwater grid and exploration tracking."""
        self.columns = columns
        self.rows = rows
        self.cell_size = cell_size
        self.origin_x = origin_x
        self.origin_y = origin_y

        self.grid: list[list[int]] = [
            [CELL_WATER for _ in range(columns)] for _ in range(rows)
        ]
        self.explored: set[GridCoord] = set()
        self.sonar_highlighted: dict[GridCoord, float] = {}

        self.start_pos: GridCoord = (1, rows // 2)
        self.extraction_pos: GridCoord = (columns - 2, rows // 2)
        self.data_positions: list[GridCoord] = []
        self.researcher_positions: list[GridCoord] = []
        self.hazard_positions: list[GridCoord] = []
        self.predator_patrols: list[list[GridCoord]] = []
        self.coral_decor: list[tuple[int, int, int]] = []

    def in_bounds(self, col: int, row: int) -> bool:
        """Return True if (col, row) lies within the map grid."""
        return 0 <= col < self.columns and 0 <= row < self.rows

    def get_cell(self, col: int, row: int) -> int:
        """Return the cell type at (col, row), or CELL_ROCK if out of bounds."""
        if not self.in_bounds(col, row):
            return CELL_ROCK
        return self.grid[row][col]

    def set_cell(self, col: int, row: int, cell_type: int) -> None:
        """Validate cell_type, update grid at (col, row) if in bounds, and sync hazard metadata."""
        if (
            isinstance(cell_type, bool)
            or not isinstance(cell_type, int)
            or cell_type not in VALID_CELL_TYPES
        ):
            raise ValueError(f"Invalid cell type: {cell_type!r}")
        if not self.in_bounds(col, row):
            return

        coord = (col, row)
        prev_type = self.grid[row][col]
        self.grid[row][col] = cell_type
        if cell_type == CELL_HAZARD and coord not in self.hazard_positions:
            self.hazard_positions.append(coord)
        elif prev_type == CELL_HAZARD and cell_type != CELL_HAZARD:
            self.hazard_positions = [
                pos for pos in self.hazard_positions if pos != coord
            ]

    def is_walkable(self, col: int, row: int) -> bool:
        """Return True if (col, row) is inside bounds and not a rock/wall."""
        return self.in_bounds(col, row) and self.grid[row][col] != CELL_ROCK

    def is_hazard(self, col: int, row: int) -> bool:
        """Return True if (col, row) contains an environmental hazard."""
        return self.in_bounds(col, row) and self.grid[row][col] == CELL_HAZARD

    def get_neighbors(self, col: int, row: int) -> list[GridCoord]:
        """Return all valid 4-directional walkable neighbour coordinates."""
        neighbors: list[GridCoord] = []
        for dc, dr in self._DIRECTIONS:
            nc, nr = col + dc, row + dr
            if self.is_walkable(nc, nr):
                neighbors.append((nc, nr))
        return neighbors

    def grid_to_screen(self, col: int, row: int) -> tuple[int, int]:
        """Convert grid (col, row) to top-left screen pixel (x, y)."""
        return (
            self.origin_x + col * self.cell_size,
            self.origin_y + row * self.cell_size,
        )

    def grid_to_screen_center(self, col: int, row: int) -> tuple[int, int]:
        """Convert grid (col, row) to center screen pixel (x, y)."""
        x, y = self.grid_to_screen(col, row)
        half = self.cell_size // 2
        return (x + half, y + half)

    def screen_to_grid(self, x: int, y: int) -> GridCoord | None:
        """Convert screen pixel (x, y) to grid (col, row), or None if outside map."""
        rel_x = x - self.origin_x
        rel_y = y - self.origin_y
        if rel_x < 0 or rel_y < 0:
            return None
        col = rel_x // self.cell_size
        row = rel_y // self.cell_size
        if self.in_bounds(col, row):
            return (col, row)
        return None

    def reveal_radius(
        self, center: GridCoord, radius: int, highlight_duration: float = 0.0
    ) -> list[GridCoord]:
        """Mark cells within Euclidean radius around center as explored."""
        if radius < 0:
            return []
        cx, cy = center
        newly_revealed: list[GridCoord] = []
        r_sq = radius * radius
        for row in range(max(0, cy - radius), min(self.rows, cy + radius + 1)):
            for col in range(max(0, cx - radius), min(self.columns, cx + radius + 1)):
                if (col - cx) ** 2 + (row - cy) ** 2 <= r_sq:
                    coord = (col, row)
                    if coord not in self.explored:
                        self.explored.add(coord)
                        newly_revealed.append(coord)
                    if highlight_duration > 0.0:
                        self.sonar_highlighted[coord] = highlight_duration
        return newly_revealed

    def update_highlights(self, delta_time: float) -> None:
        """Decay temporary sonar highlight timers."""
        if not self.sonar_highlighted:
            return
        expired: list[GridCoord] = []
        for coord, remaining in self.sonar_highlighted.items():
            updated = remaining - delta_time
            if updated <= 0.0:
                expired.append(coord)
            else:
                self.sonar_highlighted[coord] = updated
        for coord in expired:
            del self.sonar_highlighted[coord]

    def is_explored(self, col: int, row: int) -> bool:
        """Return True if cell (col, row) has been explored or scanned."""
        return (col, row) in self.explored

    def get_render_data(self) -> dict:
        """Return a summary dictionary of map state for rendering."""
        return {
            "columns": self.columns,
            "rows": self.rows,
            "grid": self.grid,
            "explored": self.explored,
            "start": self.start_pos,
            "extraction": self.extraction_pos,
            "data_positions": list(self.data_positions),
            "researcher_positions": list(self.researcher_positions),
            "hazard_positions": list(self.hazard_positions),
        }
