"""
Missions and objectives module for TITAN: Deep Dive.

Tracks research data collection, stranded researcher rescues, and safe
arrival at the extraction point once all primary objectives are satisfied.
"""

from game.map import CELL_WATER, GameMap, GridCoord


class MissionManager:
    """Manages Level mission objectives, prompts, and completion checks."""

    _INTERACT_OFFSETS: tuple[GridCoord, ...] = (
        (0, 0),
        (0, -1),
        (1, 0),
        (0, 1),
        (-1, 0),
    )

    def __init__(self, game_map: GameMap) -> None:
        """Initialize objective targets from the generated GameMap."""
        self.game_map = game_map
        self.required_data = len(game_map.data_positions)
        self.required_researchers = len(game_map.researcher_positions)
        self.extraction_pos = game_map.extraction_pos

        self.collected_data: set[GridCoord] = set()
        self.rescued_researchers: set[GridCoord] = set()
        self.extraction_reached: bool = False
        self.last_feedback: str = ""

    def reset(self, game_map: GameMap) -> None:
        """Reset all objective tracking for a fresh mission attempt."""
        self.game_map = game_map
        self.required_data = len(game_map.data_positions)
        self.required_researchers = len(game_map.researcher_positions)
        self.extraction_pos = game_map.extraction_pos
        self.collected_data.clear()
        self.rescued_researchers.clear()
        self.extraction_reached = False
        self.last_feedback = ""

    def _find_nearby_target(
        self, player_pos: GridCoord, candidates: list[GridCoord], completed: set[GridCoord]
    ) -> GridCoord | None:
        """Return an uncompleted objective coordinate at or adjacent to player_pos."""
        px, py = player_pos
        for dx, dy in self._INTERACT_OFFSETS:
            coord = (px + dx, py + dy)
            if coord in candidates and coord not in completed:
                return coord
        return None

    def try_collect_data(self, coord: GridCoord) -> bool:
        """Collect research data at coord if valid and not already collected."""
        if coord in self.game_map.data_positions and coord not in self.collected_data:
            self.collected_data.add(coord)
            self.game_map.set_cell(coord[0], coord[1], CELL_WATER)
            self.last_feedback = (
                f"Research data collected ({len(self.collected_data)}/{self.required_data})."
            )
            return True
        return False

    def try_rescue_researcher(self, coord: GridCoord) -> bool:
        """Rescue a stranded researcher at coord if not already rescued."""
        if (
            coord in self.game_map.researcher_positions
            and coord not in self.rescued_researchers
        ):
            self.rescued_researchers.add(coord)
            self.game_map.set_cell(coord[0], coord[1], CELL_WATER)
            self.last_feedback = (
                f"Researcher rescued ({len(self.rescued_researchers)}/{self.required_researchers})."
            )
            return True
        return False

    def interact_near(self, player_pos: GridCoord) -> bool:
        """Attempt to collect data or rescue a researcher near player_pos."""
        data_target = self._find_nearby_target(
            player_pos, self.game_map.data_positions, self.collected_data
        )
        if data_target is not None:
            return self.try_collect_data(data_target)

        researcher_target = self._find_nearby_target(
            player_pos, self.game_map.researcher_positions, self.rescued_researchers
        )
        if researcher_target is not None:
            return self.try_rescue_researcher(researcher_target)

        return False

    def can_extract(self) -> bool:
        """Return True once all required data and researchers are secured."""
        return (
            len(self.collected_data) >= self.required_data
            and len(self.rescued_researchers) >= self.required_researchers
        )

    def check_extraction(self, player_pos: GridCoord) -> bool:
        """Complete mission only if objectives are satisfied and player reaches extraction."""
        if self.can_extract() and player_pos == self.extraction_pos:
            self.extraction_reached = True
            return True
        return False

    def get_interaction_prompt(self, player_pos: GridCoord) -> str | None:
        """Return contextual prompt when player is near an objective or extraction."""
        if (
            self._find_nearby_target(
                player_pos, self.game_map.data_positions, self.collected_data
            )
            is not None
        ):
            return "PRESS E: COLLECT RESEARCH DATA"

        if (
            self._find_nearby_target(
                player_pos,
                self.game_map.researcher_positions,
                self.rescued_researchers,
            )
            is not None
        ):
            return "PRESS E: RESCUE STRANDED RESEARCHER"

        if player_pos == self.extraction_pos and not self.can_extract():
            return "COMPLETE ALL DATA & RESCUE OBJECTIVES BEFORE EXTRACTION"

        if self.can_extract():
            return "OBJECTIVES COMPLETE — PROCEED TO EXTRACTION POINT"

        return None

    def get_objectives_status(self) -> list[tuple[str, bool]]:
        """Return formatted objective rows and completion booleans for the HUD."""
        data_done = len(self.collected_data) >= self.required_data
        rescue_done = len(self.rescued_researchers) >= self.required_researchers
        return [
            (
                f"Research Data: {len(self.collected_data)}/{self.required_data}",
                data_done,
            ),
            (
                f"Researchers: {len(self.rescued_researchers)}/{self.required_researchers}",
                rescue_done,
            ),
            (
                "Extraction: READY" if self.can_extract() else "Extraction: LOCKED",
                self.extraction_reached,
            ),
        ]
