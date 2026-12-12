"""
Integration adapters for TITAN: Deep Dive game and AI algorithm modules.

Connects ArchitectModeScreen, HowToPlayScreen, and GameplayScreen to the
real implementations inside algorithms/ and game/. Inspects modules dynamically
so any unimplemented module still reports an honest unavailable state.
"""

import importlib
import inspect
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from algorithms.bfs import bfs
from algorithms.dijkstra import dijkstra
from game.map import GameMap
from game.map_generator import generate_level_map
from game.missions import MissionManager
from game.player import PlayerSubmarine
from game.predator import Predator, aggregate_threat_status
from game.resources import ResourceManager
from game.sonar import SonarSystem


GridCoord = tuple[int, int]


@dataclass
class AlgorithmDescriptor:
    """Metadata and availability state for one AI search algorithm."""

    key: str
    name: str
    module_name: str
    short_description: str
    detailed_explanation: str
    available: bool = False
    callable_fn: Callable[..., Any] | None = None
    status_reason: str = ""


@dataclass
class AlgorithmRunResult:
    """Normalized trace and statistics returned by an algorithm execution."""

    available: bool
    found: bool = False
    steps: list[GridCoord] = field(default_factory=list)
    visited: list[GridCoord] = field(default_factory=list)
    path: list[GridCoord] = field(default_factory=list)
    nodes_explored: int = 0
    path_length: int = 0
    path_cost: float | None = None
    execution_ms: float | None = None
    message: str = ""


class AlgorithmAdapter:
    """Discovers and invokes available algorithm modules in algorithms/."""

    SPECS = (
        (
            "bfs",
            "BFS",
            "algorithms.bfs",
            "Explores nearby nodes level by level.",
            "Breadth-First Search expands all neighbours at the current depth "
            "before moving deeper. On unweighted grids it guarantees the shortest "
            "path in number of steps.",
            ("bfs", "breadth_first_search", "search", "find_path", "run"),
        ),
        (
            "dfs",
            "DFS",
            "algorithms.dfs",
            "Explores one route deeply before backtracking.",
            "Depth-First Search follows each corridor as far as possible before "
            "backtracking at dead ends. It uses little memory but does not "
            "guarantee the shortest route.",
            ("dfs", "depth_first_search", "search", "find_path", "run"),
        ),
        (
            "dijkstra",
            "DIJKSTRA",
            "algorithms.dijkstra",
            "Finds the lowest-cost path using weighted costs.",
            "Dijkstra's Algorithm expands nodes in order of lowest cumulative "
            "movement cost, routing around high-cost hazard cells to guarantee "
            "the optimal weighted path.",
            ("dijkstra", "dijkstra_search", "search", "find_path", "run"),
        ),
        (
            "astar",
            "A*",
            "algorithms.astar",
            "Uses path cost and a heuristic to guide its search.",
            "A* combines actual cost g(n) with Manhattan heuristic h(n) toward "
            "the goal, reducing explored nodes while finding an optimal path.",
            ("astar", "a_star", "search", "find_path", "run"),
        ),
        (
            "flood_fill",
            "FLOOD FILL",
            "algorithms.flood_fill",
            "Identifies reachable connected cells.",
            "Flood Fill sweeps outward through connected passable water cells "
            "to map reachable regions and validate level solvability.",
            ("flood_fill", "floodfill", "fill", "search", "run"),
        ),
    )

    def __init__(self) -> None:
        """Inspect all algorithm modules and record real availability."""
        self.algorithms: list[AlgorithmDescriptor] = [
            self._inspect_algorithm(*spec) for spec in self.SPECS
        ]

    @staticmethod
    def _inspect_algorithm(
        key: str,
        name: str,
        module_name: str,
        short_desc: str,
        detail: str,
        candidate_names: tuple[str, ...],
    ) -> AlgorithmDescriptor:
        """Check whether module_name exposes a usable algorithm function."""
        descriptor = AlgorithmDescriptor(
            key=key,
            name=name,
            module_name=module_name,
            short_description=short_desc,
            detailed_explanation=detail,
        )
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            descriptor.status_reason = f"Failed to import {module_name}: {exc}"
            return descriptor

        for fn_name in candidate_names:
            candidate = getattr(module, fn_name, None)
            if callable(candidate):
                descriptor.available = True
                descriptor.callable_fn = candidate
                descriptor.status_reason = f"Connected to {module_name}.{fn_name}()"
                return descriptor

        for _, obj in inspect.getmembers(module, inspect.isfunction):
            if obj.__module__ == module_name and not obj.__name__.startswith("_"):
                descriptor.available = True
                descriptor.callable_fn = obj
                descriptor.status_reason = f"Connected to {module_name}.{obj.__name__}()"
                return descriptor

        rel_path = module_name.replace(".", "/") + ".py"
        descriptor.status_reason = f"Waiting for implementation in {rel_path}"
        return descriptor

    def get_available_names(self) -> list[str]:
        """Return display names of algorithms currently implemented."""
        return [alg.name for alg in self.algorithms if alg.available]

    def run_algorithm(
        self,
        descriptor: AlgorithmDescriptor,
        grid: list[list[int]],
        start: GridCoord,
        goal: GridCoord,
    ) -> AlgorithmRunResult:
        """Execute a connected algorithm module and normalize its output."""
        if not descriptor.available or descriptor.callable_fn is None:
            return AlgorithmRunResult(
                available=False,
                message=descriptor.status_reason,
            )

        t0 = time.perf_counter()
        try:
            sig = inspect.signature(descriptor.callable_fn)
            param_count = len(sig.parameters)
            if param_count >= 3:
                raw = descriptor.callable_fn(grid, start, goal)
            elif param_count == 2:
                raw = descriptor.callable_fn(grid, start)
            else:
                raw = descriptor.callable_fn(grid)
        except Exception as exc:
            return AlgorithmRunResult(
                available=False,
                message=f"Algorithm call failed: {exc}",
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return self._normalize_result(raw, elapsed_ms)

    @staticmethod
    def _normalize_result(raw: Any, elapsed_ms: float) -> AlgorithmRunResult:
        """Adapt dict, tuple, or list return values into AlgorithmRunResult."""
        if isinstance(raw, dict):
            visited = list(raw.get("visited", raw.get("explored", [])))
            path = list(raw.get("path", []))
            steps = list(raw.get("steps", visited))
            cost = raw.get("cost", raw.get("path_cost"))
            exec_ms = raw.get("execution_ms", elapsed_ms)
            found = bool(raw.get("found", bool(path) or bool(visited)))
            return AlgorithmRunResult(
                available=True,
                found=found,
                steps=steps,
                visited=visited,
                path=path,
                nodes_explored=int(raw.get("nodes_explored", len(visited))),
                path_length=int(raw.get("path_length", len(path))),
                path_cost=float(cost) if cost is not None else None,
                execution_ms=float(exec_ms) if exec_ms is not None else elapsed_ms,
                message="Algorithm trace loaded.",
            )

        if isinstance(raw, tuple) and len(raw) >= 2:
            path = list(raw[0]) if raw[0] else []
            visited = list(raw[1]) if raw[1] else []
            cost = raw[2] if len(raw) > 2 else None
            return AlgorithmRunResult(
                available=True,
                found=bool(path) or bool(visited),
                steps=visited,
                visited=visited,
                path=path,
                nodes_explored=len(visited),
                path_length=len(path),
                path_cost=float(cost) if cost is not None else None,
                execution_ms=elapsed_ms,
                message="Algorithm trace loaded.",
            )

        if isinstance(raw, list):
            return AlgorithmRunResult(
                available=True,
                found=bool(raw),
                steps=list(raw),
                visited=list(raw),
                path=list(raw),
                nodes_explored=len(raw),
                path_length=len(raw),
                execution_ms=elapsed_ms,
                message="Algorithm result loaded.",
            )

        return AlgorithmRunResult(
            available=False,
            message="Algorithm returned an unsupported output structure.",
        )


@dataclass
class GameplaySnapshot:
    """Read-only state snapshot supplied by GameplayAdapter to GameplayScreen."""

    level_id: int
    level_name: str
    map_available: bool = True
    player_available: bool = True
    resources_available: bool = True
    sonar_available: bool = True
    missions_available: bool = True
    predator_available: bool = True
    game_map: GameMap | None = None
    grid: list[list[int]] | None = None
    player_pos: GridCoord | None = None
    player_visual_pos: tuple[float, float] | None = None
    player_facing: GridCoord = (1, 0)
    oxygen: float = 100.0
    battery: float = 100.0
    hull: float = 100.0
    sonar_status: str = "READY (PRESS SPACE)"
    sonar_pulse_active: bool = False
    sonar_pulse_origin: GridCoord | None = None
    sonar_pulse_progress: float = 0.0
    sonar_range: int = 4
    objectives: list[tuple[str, bool]] = field(default_factory=list)
    interaction_prompt: str | None = None
    feedback_message: str = ""
    predators: list[Predator] = field(default_factory=list)
    predator_status: str = "PATROL SECTOR CLEAR"
    predator_danger: bool = False
    research_data_collected: int = 0
    research_data_total: int = 0
    researchers_rescued: int = 0
    researchers_total: int = 0
    extraction_reached: bool = False
    can_extract: bool = False
    score: int | None = None
    outcome: str | None = None  # None, "complete", or "failed"
    failure_reason: str | None = None
    damage_source: str | None = None
    next_objective_label: str | None = None
    next_objective_direction: str | None = None
    next_objective_distance: int | None = None


class GameplayAdapter:
    """
    Coordinates core gameplay modules (map, player, resources, missions,
    sonar, and predator AI) for GameplayScreen.
    """

    MODULES = (
        ("map", "game.map"),
        ("map_generator", "game.map_generator"),
        ("player", "game.player"),
        ("sonar", "game.sonar"),
        ("missions", "game.missions"),
        ("resources", "game.resources"),
        ("predator", "game.predator"),
    )

    _LEVEL_PREDATOR_PROFILES: dict[int, dict[str, float]] = {
        1: {
            "detection_range": 4.5,
            "lose_interest_range": 6.5,
            "attack_range": 1.1,
            "patrol_step_interval": 0.90,
            "chase_step_interval": 0.60,
            "attack_cooldown": 2.0,
            "spawn_grace_seconds": 4.0,
            "attack_damage": 12.0,
        },
        2: {
            "detection_range": 5.0,
            "lose_interest_range": 7.5,
            "attack_range": 1.1,
            "patrol_step_interval": 0.80,
            "chase_step_interval": 0.52,
            "attack_cooldown": 1.8,
            "spawn_grace_seconds": 3.5,
            "attack_damage": 16.0,
        },
        3: {
            "detection_range": 5.5,
            "lose_interest_range": 8.0,
            "attack_range": 1.1,
            "patrol_step_interval": 0.75,
            "chase_step_interval": 0.48,
            "attack_cooldown": 1.7,
            "spawn_grace_seconds": 3.0,
            "attack_damage": 18.0,
        },
    }

    def __init__(self, level_id: int = 1, level_name: str = "SHALLOW DESCENT") -> None:
        """Initialize all playable game subsystems for the chosen level."""
        self.level_id = level_id
        self.level_name = level_name
        self.availability: dict[str, bool] = {k: True for k, _ in self.MODULES}
        self.missing_modules: list[str] = []

        self.game_map: GameMap = generate_level_map(level_id)
        self.resources: ResourceManager = ResourceManager()
        self.missions: MissionManager = MissionManager(self.game_map)
        self.sonar: SonarSystem = SonarSystem()
        self.player: PlayerSubmarine = PlayerSubmarine(self.game_map.start_pos)
        self.predators: list[Predator] = self._build_predators()

        self._feedback_message: str = ""
        self._feedback_timer: float = 0.0
        self._outcome: str | None = None
        self._failure_reason: str | None = None
        self._guidance_cache_key: Any = None
        self._guidance_cache_val: tuple[str | None, str | None, int | None] = (
            None,
            None,
            None,
        )

    def _build_predators(self) -> list[Predator]:
        """Create predators tuned to the current level difficulty."""
        profile = self._LEVEL_PREDATOR_PROFILES.get(self.level_id, {})
        return [
            Predator(route, **profile) for route in self.game_map.predator_patrols
        ]

    def reset(self, level_id: int | None = None, level_name: str | None = None) -> None:
        """Regenerate the map and reset player, resources, missions, sonar, and predators."""
        if level_id is not None:
            self.level_id = level_id
        if level_name is not None:
            self.level_name = level_name

        self.game_map = generate_level_map(self.level_id)
        self.resources.reset()
        self.missions.reset(self.game_map)
        self.sonar.reset()
        self.player.reset(self.game_map.start_pos)
        self.predators = self._build_predators()
        self._feedback_message = ""
        self._feedback_timer = 0.0
        self._outcome = None
        self._failure_reason = None
        self._guidance_cache_key = None
        self._guidance_cache_val = (None, None, None)

    def _set_feedback(self, message: str, duration: float = 2.6) -> None:
        """Display a brief gameplay feedback toast."""
        self._feedback_message = message
        self._feedback_timer = duration

    @staticmethod
    def _direction_label(origin: GridCoord, target: GridCoord) -> str:
        """Return a compass direction computed from real grid coordinates."""
        dx = target[0] - origin[0]
        dy = target[1] - origin[1]
        horizontal = "EAST" if dx > 0 else "WEST" if dx < 0 else ""
        vertical = "SOUTH" if dy > 0 else "NORTH" if dy < 0 else ""
        if horizontal and vertical:
            return f"{vertical}-{horizontal}"
        if horizontal:
            return horizontal
        if vertical:
            return vertical
        return "HERE"

    def _get_next_objective(self) -> tuple[str | None, str | None, int | None]:
        """Find nearest navigable known objective via Dijkstra/BFS without exposing hidden targets."""
        player_pos = self.player.position
        candidates: list[tuple[str, GridCoord]] = []

        if not self.missions.can_extract():
            for coord in self.game_map.data_positions:
                if coord in self.missions.collected_data:
                    continue
                if (
                    self.game_map.is_explored(*coord)
                    or self.game_map.sonar_highlighted.get(coord, 0.0) > 0.0
                ):
                    candidates.append(("RESEARCH DATA", coord))

            for coord in self.game_map.researcher_positions:
                if coord in self.missions.rescued_researchers:
                    continue
                if (
                    self.game_map.is_explored(*coord)
                    or self.game_map.sonar_highlighted.get(coord, 0.0) > 0.0
                ):
                    candidates.append(("STRANDED RESEARCHER", coord))
        else:
            extraction = self.game_map.extraction_pos
            if (
                self.game_map.is_explored(*extraction)
                or self.game_map.sonar_highlighted.get(extraction, 0.0) > 0.0
            ):
                candidates.append(("EXTRACTION POINT", extraction))

        if not candidates:
            self._guidance_cache_key = None
            self._guidance_cache_val = (None, None, None)
            return (None, None, None)

        cache_key = (
            player_pos,
            self.missions.can_extract(),
            tuple(sorted(self.missions.collected_data)),
            tuple(sorted(self.missions.rescued_researchers)),
            tuple(candidates),
            len(self.game_map.explored),
        )
        if cache_key == self._guidance_cache_key:
            return self._guidance_cache_val

        best_choice: tuple[float, int, str, str, int] | None = None
        for label, target in candidates:
            result = dijkstra(self.game_map.grid, player_pos, target)
            path = result.get("path", [])
            cost = result.get("cost")
            if not result.get("found") or not path:
                bfs_res = bfs(self.game_map.grid, player_pos, target)
                if bfs_res.get("found") and bfs_res.get("path"):
                    path = bfs_res["path"]
                    cost = float(len(path) - 1)
                else:
                    continue

            steps = max(0, len(path) - 1)
            route_cost = float(cost) if cost is not None else float(steps)
            direction = (
                "HERE"
                if steps == 0
                else self._direction_label(player_pos, path[1])
            )
            score_tuple = (route_cost, steps, label, direction, steps)
            if best_choice is None or (route_cost, steps) < (best_choice[0], best_choice[1]):
                best_choice = score_tuple

        if best_choice is None:
            fallback_label, _ = min(
                candidates,
                key=lambda item: abs(item[1][0] - player_pos[0])
                + abs(item[1][1] - player_pos[1]),
            )
            value: tuple[str | None, str | None, int | None] = (
                fallback_label,
                "NO ROUTE",
                None,
            )
        else:
            _, _, best_label, best_dir, best_steps = best_choice
            value = (best_label, best_dir, best_steps)

        self._guidance_cache_key = cache_key
        self._guidance_cache_val = value
        return value

    def handle_event(self, event: Any) -> None:
        """Forward keydown events to player movement, interaction, and sonar."""
        import pygame

        if self._outcome is not None or event.type != pygame.KEYDOWN:
            return

        if event.key == pygame.K_SPACE:
            predator_coords = [p.position for p in self.predators]
            fired = self.sonar.activate(
                self.player.position,
                self.game_map,
                self.resources,
                self.missions,
                predator_coords,
            )
            if fired:
                self._set_feedback(f"Sonar {self.sonar.status_message}")
            else:
                self._set_feedback(f"Sonar {self.sonar.status_message}")
            return

        action = self.player.handle_keydown(
            event.key, self.game_map, self.resources, self.missions
        )
        if action == "interacted" and self.missions.last_feedback:
            self._set_feedback(self.missions.last_feedback)

        if self.missions.check_extraction(self.player.position):
            self._outcome = "complete"

    def update(self, delta_time: float, pressed_keys=None) -> None:
        """Advance resources, player, sonar, map highlights, predators, and win/loss."""
        if self._outcome is not None:
            return

        if self._feedback_timer > 0.0:
            self._feedback_timer = max(0.0, self._feedback_timer - delta_time)
            if self._feedback_timer == 0.0:
                self._feedback_message = ""

        prev_hull = self.resources.hull
        self.resources.update(delta_time)
        self.player.update(delta_time, self.game_map, self.resources, pressed_keys)
        self.game_map.update_highlights(delta_time)
        self.sonar.update(delta_time, self.resources)

        for predator in self.predators:
            predator.update(
                delta_time, self.game_map, self.player.position, self.resources
            )

        if self.resources.hull < prev_hull:
            source = self.resources.last_damage_source
            if source == "HAZARD":
                self._set_feedback("WARNING: THERMAL HAZARD DAMAGE!", duration=1.8)
            elif source == "PREDATOR":
                self._set_feedback("WARNING: PREDATOR ATTACK!", duration=1.8)
            else:
                self._set_feedback("WARNING: HULL DAMAGED!", duration=1.8)

        # Check win and loss conditions
        if self.missions.check_extraction(self.player.position):
            self._outcome = "complete"
            return

        fail_reason = self.resources.get_failure_reason()
        if fail_reason is not None:
            self._outcome = "failed"
            self._failure_reason = fail_reason

    def get_snapshot(self) -> GameplaySnapshot:
        """Return current live gameplay state for GameplayScreen rendering and HUD."""
        _, _, threat_text, threat_danger, _ = aggregate_threat_status(
            self.predators, self.player.position
        )
        next_label, next_direction, next_distance = self._get_next_objective()

        return GameplaySnapshot(
            level_id=self.level_id,
            level_name=self.level_name,
            game_map=self.game_map,
            grid=self.game_map.grid,
            player_pos=self.player.position,
            player_visual_pos=(self.player.visual_col, self.player.visual_row),
            player_facing=self.player.facing,
            oxygen=self.resources.oxygen,
            battery=self.resources.battery,
            hull=self.resources.hull,
            sonar_status=self.sonar.status_message,
            sonar_pulse_active=self.sonar.pulse_active,
            sonar_pulse_origin=self.sonar.pulse_origin,
            sonar_pulse_progress=self.sonar.get_pulse_progress(),
            sonar_range=self.sonar.scan_range,
            objectives=self.missions.get_objectives_status(),
            interaction_prompt=self.missions.get_interaction_prompt(
                self.player.position
            ),
            feedback_message=self._feedback_message,
            predators=self.predators,
            predator_status=threat_text,
            predator_danger=threat_danger,
            research_data_collected=len(self.missions.collected_data),
            research_data_total=self.missions.required_data,
            researchers_rescued=len(self.missions.rescued_researchers),
            researchers_total=self.missions.required_researchers,
            extraction_reached=self.missions.extraction_reached,
            can_extract=self.missions.can_extract(),
            outcome=self._outcome,
            failure_reason=self._failure_reason,
            damage_source=self.resources.last_damage_source,
            next_objective_label=next_label,
            next_objective_direction=next_direction,
            next_objective_distance=next_distance,
        )
