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


def generate_level_map(level_id: int = 1) -> GameMap:
    """
    Build and validate the deterministic trench map for the requested level.

    Verifies via flood_fill that every research data item, researcher,
    and extraction point is reachable from the player start coordinate.
    """
    game_map = GameMap()
    layout = _LEVEL_01_LAYOUT  # Level 01 template (extensible for future levels)

    data_positions: list[tuple[int, int]] = []
    researcher_positions: list[tuple[int, int]] = []
    hazard_positions: list[tuple[int, int]] = []

    for row, line in enumerate(layout):
        if row >= game_map.rows:
            break
        for col, ch in enumerate(line):
            if col >= game_map.columns:
                break
            coord = (col, row)
            if ch == "#":
                game_map.set_cell(col, row, CELL_ROCK)
            elif ch == "S":
                game_map.set_cell(col, row, CELL_START)
                game_map.start_pos = coord
            elif ch == "D":
                game_map.set_cell(col, row, CELL_DATA)
                data_positions.append(coord)
            elif ch == "R":
                game_map.set_cell(col, row, CELL_RESEARCHER)
                researcher_positions.append(coord)
            elif ch == "E":
                game_map.set_cell(col, row, CELL_EXTRACTION)
                game_map.extraction_pos = coord
            elif ch == "~":
                game_map.set_cell(col, row, CELL_HAZARD)
                hazard_positions.append(coord)
            else:
                game_map.set_cell(col, row, CELL_WATER)

    game_map.data_positions = data_positions
    game_map.researcher_positions = researcher_positions
    game_map.hazard_positions = hazard_positions

    # Deterministic predator patrol route in the central-east trench
    patrol_candidates = [(12, 5), (15, 5), (15, 11), (12, 11)]
    valid_patrol = [
        pt for pt in patrol_candidates if game_map.is_walkable(pt[0], pt[1])
    ]
    if valid_patrol:
        game_map.predator_patrols = [valid_patrol]

    # Deterministic coral decoration positions on rock ledges near open water
    coral_spots = [
        (3, 2, 0),
        (11, 2, 1),
        (17, 6, 2),
        (4, 10, 1),
        (14, 13, 0),
        (19, 14, 2),
    ]
    game_map.coral_decor = [
        (c, r, variant)
        for c, r, variant in coral_spots
        if game_map.in_bounds(c, r) and game_map.get_cell(c, r) == CELL_ROCK
    ]

    # Validate connectivity using Flood Fill; clear blocking tile if ever unreachable
    fill_result = flood_fill(game_map.grid, game_map.start_pos)
    reachable = set(fill_result["visited"])

    required_targets = (
        list(game_map.data_positions)
        + list(game_map.researcher_positions)
        + [game_map.extraction_pos]
    )
    for target in required_targets:
        if target not in reachable:
            raise ValueError(
                f"Generated Level {level_id} map has unreachable objective at {target}."
            )

    # Reveal immediate starting area around submarine
    game_map.reveal_radius(game_map.start_pos, radius=3)
    return game_map
