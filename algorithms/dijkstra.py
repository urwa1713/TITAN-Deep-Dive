"""
Dijkstra's algorithm module for TITAN: Deep Dive.

Computes the lowest-cost path across weighted underwater grid cells
(normal water cost 1.0, hazard/turbulent cells cost 4.0) using a min-heap.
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
    """Return movement cost for entering cell coord."""
    val = grid[coord[1]][coord[0]]
    if val in _HAZARD_VALUES:
        return 4.0
    return 1.0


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


def dijkstra(
    grid: list[list],
    start: GridCoord,
    goal: GridCoord,
) -> dict:
    """
    Run Dijkstra's lowest-cost search from start to goal on a 2D grid.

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

    heap: list[tuple[float, int, GridCoord]] = [(0.0, 0, start)]
    best_cost: dict[GridCoord, float] = {start: 0.0}
    came_from: dict[GridCoord, GridCoord | None] = {start: None}
    settled: set[GridCoord] = set()
    visited_order: list[GridCoord] = []
    counter = 1

    found = False
    while heap:
        current_cost, _, current = heapq.heappop(heap)
        if current in settled:
            continue
        settled.add(current)
        visited_order.append(current)

        if current == goal:
            found = True
            break

        col, row = current
        for dc, dr in _DIRECTIONS:
            neighbor = (col + dc, row + dr)
            if neighbor in settled or not _is_valid_passable(grid, neighbor):
                continue
            new_cost = current_cost + _cell_cost(grid, neighbor)
            if new_cost < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_cost
                came_from[neighbor] = current
                heapq.heappush(heap, (new_cost, counter, neighbor))
                counter += 1

    path = _reconstruct_path(came_from, goal) if found else []
    total_cost = best_cost[goal] if found else None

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
