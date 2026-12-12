"""
Deterministic map generator module for TITAN: Deep Dive.

Generates playable underwater trench maps with rock formations, coral
accents, research data caches, stranded researchers, thermal hazards,
predator patrol routes, and an extraction point, verified for full
reachability using Flood Fill / BFS.
"""

from algorithms.flood_fill import flood_fill
from game.map import (
    CELL_DATA,
    CELL_EXTRACTION,
    CELL_HAZARD,
    CELL_RESEARCHER,
    CELL_ROCK,
    CELL_START,
    CELL_WATER,
    GameMap,
)


# 22x17 deterministic trench template for Level 01: Shallow Descent
# Legend: '#' = Rock, '.' = Water, 'S' = Start, 'D' = Research Data,
#         'R' = Researcher, 'E' = Extraction, '~' = Hazard
_LEVEL_01_LAYOUT: tuple[str, ...] = (
    "######################",
    "#....#..........#....#",
    "#.##.#.D...##...#.##.#",
    "#.#..#.....##.....#..#",
    "#.#..####......##.D..#",
    "#...............#....#",
    "#..###...~..##..###..#",
    "#....#......##..~....#",
    "#.S..#..............E#",
    "#....#..###....###...#",
    "#..###....#..~.#.....#",
    "#.........#....#..##.#",
    "#.#..R....#.......R..#",
    "#.#..###..#D.###..#..#",
    "#....#.......#....#..#",
    "#.........#..........#",
    "######################",
)

# 30x22 connected canyon layout for Level 02: Abyssal Trench
_LEVEL_02_LAYOUT: tuple[str, ...] = (
    "##############################",
    "#............................#",
    "#.S.........~.............D..#",
    "#............................#",
    "#..#####....#####....#####...#",
    "#............................#",
    "#..~................R........#",
    "#............................#",
    "#....#####....#####....#######",
    "#............................#",
    "#.......###........###.......#",
    "#..D..........R........~.D...#",
    "#............................#",
    "#..#####....####....#####....#",
    "#............................#",
    "#......##..........###.......#",
    "#..............~.............#",
    "#....#####.....#####....######",
    "#...~........................#",
    "#...D....................R.E.#",
    "#............................#",
    "##############################",
)

# 40x28 connected multi-corridor layout for Level 03: Collapsed Research Zone
_LEVEL_03_LAYOUT: tuple[str, ...] = (
    "########################################",
    "#......................................#",
    "#.S...............................D....#",
    "#.......##......~...........##.........#",
    "#......................................#",
    "#..#####.....#######.....######.....####",
    "#......................................#",
    "#......................................#",
    "#...D.............................R....#",
    "#......................................#",
    "#.....######.....#######.....######..###",
    "#......................................#",
    "#...~........R..............D..........#",
    "#.......###..........###........##.....#",
    "#....................................~.#",
    "#....#######.....######.....######.....#",
    "#......................................#",
    "#...........##..............###........#",
    "#....D.............~.........R.........#",
    "#......................................#",
    "#.....######.....#####.....#######.....#",
    "#......................................#",
    "#.....R.............................D..#",
    "#........##..........###.........##....#",
    "#....######.....######.....######...####",
    "#.....~..........................~.....#",
    "#....................................E.#",
    "########################################",
)

_LEVEL_LAYOUTS: dict[int, tuple[str, ...]] = {
    1: _LEVEL_01_LAYOUT,
    2: _LEVEL_02_LAYOUT,
    3: _LEVEL_03_LAYOUT,
}

_LEVEL_PREDATOR_PATROLS: dict[int, list[list[tuple[int, int]]]] = {
    1: [[(12, 5), (15, 5), (14, 11), (12, 11)]],
    2: [[(14, 2), (22, 6), (14, 7), (8, 2)]],
    3: [[(20, 2), (34, 7), (26, 8), (14, 8)]],
}

_LEVEL_CORAL_DECOR: dict[int, list[tuple[int, int, int]]] = {
    1: [
        (3, 2, 0),
        (11, 2, 1),
        (17, 6, 2),
        (4, 10, 1),
        (14, 13, 0),
        (18, 14, 2),
    ],
    2: [
        (3, 4, 0),
        (12, 4, 1),
        (27, 8, 2),
        (3, 13, 0),
        (16, 17, 1),
        (27, 17, 2),
    ],
    3: [
        (3, 5, 0),
        (16, 5, 1),
        (37, 10, 2),
        (10, 15, 0),
        (28, 20, 1),
        (37, 24, 2),
    ],
}


def generate_level_map(level_id: int = 1) -> GameMap:
    """
    Build and validate the deterministic trench map for the requested level.

    Verifies via flood_fill that every research data item, researcher,
    extraction point, and predator patrol waypoint is reachable from start.
    """
    if (
        isinstance(level_id, bool)
        or not isinstance(level_id, int)
        or level_id not in _LEVEL_LAYOUTS
    ):
        raise ValueError(
            f"Unsupported level_id {level_id!r}; available levels: {sorted(_LEVEL_LAYOUTS)}."
        )

    layout = _LEVEL_LAYOUTS[level_id]
    if not layout or not layout[0] or any(
        len(line) != len(layout[0]) for line in layout
    ):
        raise ValueError(
            f"Level {level_id} layout must contain non-empty rows of equal length."
        )
    game_map = GameMap(columns=len(layout[0]), rows=len(layout))

    data_positions: list[tuple[int, int]] = []
    researcher_positions: list[tuple[int, int]] = []
    hazard_positions: list[tuple[int, int]] = []
    start_positions: list[tuple[int, int]] = []
    extraction_positions: list[tuple[int, int]] = []

    for row, line in enumerate(layout):
        for col, ch in enumerate(line):
            coord = (col, row)
            if ch == "#":
                game_map.set_cell(col, row, CELL_ROCK)
            elif ch == "S":
                game_map.set_cell(col, row, CELL_START)
                start_positions.append(coord)
            elif ch == "D":
                game_map.set_cell(col, row, CELL_DATA)
                data_positions.append(coord)
            elif ch == "R":
                game_map.set_cell(col, row, CELL_RESEARCHER)
                researcher_positions.append(coord)
            elif ch == "E":
                game_map.set_cell(col, row, CELL_EXTRACTION)
                extraction_positions.append(coord)
            elif ch == "~":
                game_map.set_cell(col, row, CELL_HAZARD)
                hazard_positions.append(coord)
            elif ch == ".":
                game_map.set_cell(col, row, CELL_WATER)
            else:
                raise ValueError(
                    f"Unknown character {ch!r} in Level {level_id} layout at {coord}."
                )

    if len(start_positions) != 1 or len(extraction_positions) != 1:
        raise ValueError(
            f"Level {level_id} must define exactly one start and one extraction cell."
        )
    if not data_positions or not researcher_positions:
        raise ValueError(
            f"Level {level_id} must define at least one data cache and one researcher."
        )

    game_map.start_pos = start_positions[0]
    game_map.extraction_pos = extraction_positions[0]
    game_map.data_positions = data_positions
    game_map.researcher_positions = researcher_positions
    game_map.hazard_positions = hazard_positions

    patrol_routes = _LEVEL_PREDATOR_PATROLS[level_id]
    for route in patrol_routes:
        if not route:
            raise ValueError(f"Level {level_id} predator patrol routes cannot be empty.")
        for pt in route:
            if not game_map.is_walkable(pt[0], pt[1]):
                raise ValueError(
                    f"Level {level_id} predator patrol waypoint {pt} is not walkable."
                )
    game_map.predator_patrols = [list(route) for route in patrol_routes]

    # Deterministic coral decoration positions on rock ledges near open water
    coral_spots = _LEVEL_CORAL_DECOR[level_id]
    for c, r, _ in coral_spots:
        if not game_map.in_bounds(c, r) or game_map.get_cell(c, r) != CELL_ROCK:
            raise ValueError(
                f"Level {level_id} coral decoration {(c, r)} must sit on an in-bounds rock tile."
            )
    game_map.coral_decor = list(coral_spots)

    # Validate full objective and patrol reachability using Flood Fill; raise on invalid map
    fill_result = flood_fill(game_map.grid, game_map.start_pos)
    reachable = set(fill_result["visited"])

    required_targets = (
        list(game_map.data_positions)
        + list(game_map.researcher_positions)
        + [game_map.extraction_pos]
        + [pt for route in patrol_routes for pt in route]
    )
    for target in required_targets:
        if target not in reachable:
            raise ValueError(
                f"Generated Level {level_id} map has unreachable objective at {target}."
            )

    for researcher in game_map.researcher_positions:
        if not any(
            neighbor in reachable for neighbor in game_map.get_neighbors(*researcher)
        ):
            raise ValueError(
                f"Generated Level {level_id} researcher at {researcher} has no "
                "reachable interaction position."
            )

    # Reveal immediate starting area around submarine
    game_map.reveal_radius(game_map.start_pos, radius=3)
    return game_map
