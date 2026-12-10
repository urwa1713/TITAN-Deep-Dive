"""
Depth-First Search (DFS) module for TITAN: Deep Dive.

Explores deep underwater corridors before backtracking at dead ends,
recording visited order and discovered path for Architect Mode comparison.
"""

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


def _reconstruct_path(
    came_from: dict[GridCoord, GridCoord | None], goal: GridCoord
) -> list[GridCoord]:
    """Trace parent pointers back from goal to start."""
    path: list[GridCoord] = []
    current: GridCoord | None = goal
    while current is not None:
        path.append(current)
        current = came_from.get(current)
    path.reverse()
    return path


def dfs(
    grid: list[list],
    start: GridCoord,
    goal: GridCoord,
) -> dict:
    """
    Run iterative Depth-First Search with backtracking from start to goal.

    Returns a dictionary with found, path, visited, steps, nodes_explored,
    path_length, cost, and execution_ms.
    """
    t0 = time.perf_counter()

    if not (_is_valid_passable(grid, start) and _is_valid_passable(grid, goal)):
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

    stack: list[GridCoord] = [start]
    came_from: dict[GridCoord, GridCoord | None] = {start: None}
    explored: set[GridCoord] = set()
    visited_order: list[GridCoord] = []

    found = False
    while stack:
        current = stack.pop()
        if current in explored:
            continue
        explored.add(current)
        visited_order.append(current)

        if current == goal:
            found = True
            break

        col, row = current
        # Push in reverse direction order so Up, Right, Down, Left is explored first
        for dc, dr in reversed(_DIRECTIONS):
            neighbor = (col + dc, row + dr)
            if neighbor not in explored and _is_valid_passable(grid, neighbor):
                came_from[neighbor] = current
                stack.append(neighbor)

    path = _reconstruct_path(came_from, goal) if found else []
    path_cost = float(max(0, len(path) - 1)) if found else None

    return {
        "found": found,
        "path": path,
        "visited": visited_order,
        "steps": list(visited_order),
        "nodes_explored": len(visited_order),
        "path_length": len(path),
        "cost": path_cost,
        "execution_ms": (time.perf_counter() - t0) * 1000.0,
    }
