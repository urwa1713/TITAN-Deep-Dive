"""
Flood Fill algorithm module for TITAN: Deep Dive.

Identifies all connected passable cells reachable from a starting coordinate,
supporting level solvability checks, cavity validation, and Architect Mode
reachability visualization.
"""

from collections import deque
import time


GridCoord = tuple[int, int]
_DIRECTIONS: tuple[GridCoord, ...] = ((0, -1), (1, 0), (0, 1), (-1, 0))
_BLOCKED_VALUES = {1, "rock", "wall", "#"}


def _is_valid_passable(grid: list[list], coord: GridCoord) -> bool:
    """Return True if (col, row) lies within grid bounds and is passable."""
    if not grid or not grid[0]:
        return False
    col, row = coord
    rows, cols = len(grid), len(grid[0])
    if not (0 <= row < rows and 0 <= col < cols):
        return False
    return grid[row][col] not in _BLOCKED_VALUES


def flood_fill(
    grid: list[list],
    start: GridCoord,
    goal: GridCoord | None = None,
) -> dict:
    """
    Explore the connected passable region starting from start.

    If goal is supplied, sets found to whether goal lies in the reachable set;
    otherwise found is True whenever start itself is valid and passable.
    """
    t0 = time.perf_counter()

    if not _is_valid_passable(grid, start):
        return {
            "found": False,
            "path": [],
            "visited": [],
            "steps": [],
            "nodes_explored": 0,
            "path_length": 0,
            "cost": None,
            "execution_ms": (time.perf_counter() - t0) * 1000.0,
        }

    queue: deque[GridCoord] = deque([start])
    visited_set: set[GridCoord] = {start}
    visited_order: list[GridCoord] = []

    while queue:
        current = queue.popleft()
        visited_order.append(current)

        col, row = current
        for dc, dr in _DIRECTIONS:
            neighbor = (col + dc, row + dr)
            if neighbor not in visited_set and _is_valid_passable(grid, neighbor):
                visited_set.add(neighbor)
                queue.append(neighbor)

    found = (goal in visited_set) if goal is not None else True

    return {
        "found": found,
        "path": [],
        "visited": visited_order,
        "steps": list(visited_order),
        "nodes_explored": len(visited_order),
        "path_length": 0,
        "cost": None,
        "execution_ms": (time.perf_counter() - t0) * 1000.0,
    }
