"""
A* (A-Star) search module for TITAN: Deep Dive.

Computes an optimal heuristic-guided path on a 2D grid using cumulative path
cost g(n) plus Manhattan distance heuristic h(n) for four-directional travel.
"""

import heapq
import time


GridCoord = tuple[int, int]
_DIRECTIONS: tuple[GridCoord, ...] = ((0, -1), (1, 0), (0, 1), (-1, 0))
_BLOCKED_VALUES = {1, "rock", "wall", "#"}
_HAZARD_VALUES = {2, "hazard", "~"}


def _is_valid_passable(grid: list[list], coord: GridCoord) -> bool:
    """Return True if (col, row) lies within grid bounds and is passable."""
    if not grid or not grid[0]:
        return False
    col, row = coord
    rows, cols = len(grid), len(grid[0])
    if not (0 <= row < rows and 0 <= col < cols):
        return False
    return grid[row][col] not in _BLOCKED_VALUES


def _cell_cost(grid: list[list], coord: GridCoord) -> float:
    """Return step cost for entering cell coord."""
    if grid[coord[1]][coord[0]] in _HAZARD_VALUES:
        return 4.0
    return 1.0


def _manhattan(a: GridCoord, b: GridCoord) -> float:
    """Admissible Manhattan distance heuristic for 4-directional grid movement."""
    return float(abs(a[0] - b[0]) + abs(a[1] - b[1]))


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


def astar(
    grid: list[list],
    start: GridCoord,
    goal: GridCoord,
) -> dict:
    """
    Run A* pathfinding from start to goal on a 2D grid.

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

    heap: list[tuple[float, float, int, GridCoord]] = [
        (_manhattan(start, goal), 0.0, 0, start)
    ]
    g_score: dict[GridCoord, float] = {start: 0.0}
    came_from: dict[GridCoord, GridCoord | None] = {start: None}
    closed: set[GridCoord] = set()
    visited_order: list[GridCoord] = []
    counter = 1

    found = False
    while heap:
        _, current_g, _, current = heapq.heappop(heap)
        if current in closed:
            continue
        closed.add(current)
        visited_order.append(current)

        if current == goal:
            found = True
            break

        col, row = current
        for dc, dr in _DIRECTIONS:
            neighbor = (col + dc, row + dr)
            if neighbor in closed or not _is_valid_passable(grid, neighbor):
                continue
            tentative_g = current_g + _cell_cost(grid, neighbor)
            if tentative_g < g_score.get(neighbor, float("inf")):
                g_score[neighbor] = tentative_g
                came_from[neighbor] = current
                f_score = tentative_g + _manhattan(neighbor, goal)
                heapq.heappush(heap, (f_score, tentative_g, counter, neighbor))
                counter += 1

    path = _reconstruct_path(came_from, goal) if found else []
    total_cost = g_score[goal] if found else None

    return {
        "found": found,
        "path": path,
        "visited": visited_order,
        "steps": list(visited_order),
        "nodes_explored": len(visited_order),
        "path_length": len(path),
        "cost": total_cost,
        "execution_ms": (time.perf_counter() - t0) * 1000.0,
    }
