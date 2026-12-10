# TITAN: DEEP DIVE — Member 1 UI & Integration Handover

This document summarizes the UI layer, display management, screen navigation architecture, integration contracts, team module ownership, known issues, and verification status handed over by **Member 1 (UI, Screens, Navigation, HUD, Display & Integration)**.

---

## A. Project Structure (Member 1 Modules)

### Entry Point & Configuration
- `main.py` (`TitanGame`): Enables Windows DPI awareness (`enable_windows_dpi_awareness`), initializes Pygame and `DisplayManager`, registers all six screens inside `ScreenManager`, forwards `QUIT` / `F11` / `VIDEORESIZE` events, translates mouse coordinates when displaying fixed `1200x800` virtual screens inside a maximized/fullscreen window, and runs the 60 FPS loop (`delta_time` capped at `0.1` seconds).
- `settings.py`: Defines shared window settings (`WINDOW_WIDTH = 1200`, `WINDOW_HEIGHT = 800`, `WINDOW_TITLE = "TITAN: DEEP DIVE"`, `FPS = 60`), grid geometry defaults (`GRID_CELL_SIZE = 40`, `GRID_COLUMNS = 22`, `GRID_ROWS = 17`), legacy Stage 1 constants, and the official shared UI colour palette:
  - `UI_TITLE_TEXT` / `UI_PRIMARY_TEXT`: `#DCEBE8` `(220, 235, 232)` (Ice Mist)
  - `UI_BODY_TEXT` / `UI_SECONDARY_TEXT`: `#B7D2CB` `(183, 210, 203)` (Pale Seafoam)
  - `UI_HOVER_ACCENT` / `UI_HOVER_GLOW`: `#68B7A7` `(104, 183, 167)` (Sea-Glass Teal)
  - `UI_MUTED_BORDER` / `UI_LOCKED`: `#6E7C80` `(110, 124, 128)` (Ocean Slate)
  - `UI_PANEL`: `#1C3A4A` `(28, 58, 74)` (Deep Teal)

### Screen Management & Screens (`screens/`)
- `screens/base_screen.py` (`BaseScreen`): Base interface providing `supports_native_resize: bool = False`, `on_enter(**kwargs)`, `on_resize(width, height)`, `handle_event(event)`, `update(delta_time)`, and `draw(surface)`.
- `screens/screen_manager.py` (`ScreenManager`): Stores registered screens in `self.screens`, manages active transitions via `set_screen(name, **kwargs)`, tracks `viewport_size` and calls `on_resize(width, height)` for resize-aware screens (`supports_native_resize = True`), and exposes `should_quit`.
- `screens/menu.py` (`MainMenuScreen`): Animated 9-frame GIF background (`assets/images/main_menu_background.gif`) cover-fitted with Pillow `LANCZOS`, translucent glass panel on the left, four navigation buttons (`NEW GAME`, `ARCHITECT MODE`, `HOW TO PLAY`, `EXIT GAME`), keyboard `UP`/`DOWN`/`ENTER`/`ESC`, and temporary notifications.
- `screens/level_select.py` (`LevelSelectionScreen`): Displays Level 01 (`SHALLOW DESCENT`, unlocked) and Levels 02–03 (`ABYSSAL TRENCH`, `COLLAPSED RESEARCH ZONE`, locked) over `assets/images/main_menu_background.jpeg` using `_LevelCard` rounded glass cards and `BACK TO MAIN MENU`.
- `screens/how_to_play.py` (`HowToPlayScreen`): Five-card briefing (`MISSION OVERVIEW`, `CONTROLS`, `SURVIVAL SYSTEMS`, `MISSION OBJECTIVES`, `AI AND EXPLORATION`), showing real gameplay key bindings and live algorithm status via `AlgorithmAdapter`.
- `screens/architect_mode.py` (`ArchitectModeScreen`): Three-column AI visualizer (`ALGORITHMS` selector on left, 15x11 `SEARCH GRID VISUALIZER` + legend + `RUN`/`PAUSE`/`STEP`/`RESET`/`SPEED` controls in center, `ALGORITHM INFO` & real `EXECUTION METRICS` on right).
- `screens/gameplay.py` (`GameplayScreen`): Full-screen (`supports_native_resize = True`) 2.5D underwater viewport + two-row PUBG-style top HUD (`Row 1`: branding/level, timer/status, compass heading & `PAUSE`; `Row 2`: `OXYGEN`, `BATTERY`, `HULL`, `SONAR`, `OBJECTIVES`, `THREAT MONITOR` wrapping cleanly at narrow widths below `1080px`), `M`-key tactical radar toggle, contextual bottom prompt/feedback pill, and centered Pause overlay (`RESUME`, `RESTART MISSION`, `RETURN TO MAIN MENU`).
- `screens/result_screen.py` (`ResultScreen`): Dynamic snug-height glass statistics card for `MISSION COMPLETE` / `MISSION FAILED`, failure cause line (when failed), 2-column authentic stats tiles, `REPLAY MISSION` / `LEVEL SELECTION` / `MAIN MENU` buttons, and `ESC` shortcut to Main Menu.
- `screens/integrations.py`: Adapter layer connecting Member 1 screens to `algorithms/*` (`AlgorithmAdapter`, `AlgorithmDescriptor`, `AlgorithmRunResult`) and `game/*` (`GameplayAdapter`, `GameplaySnapshot`).

### Display, 2.5D Rendering & UI Helpers (`utils/` & `game/camera.py`)
- `utils/display.py` (`DisplayManager`, `enable_windows_dpi_awareness`): Single `pygame.RESIZABLE` window starting natively maximized on Windows via Win32 `ShowWindow(..., 3)` (keeping the title bar), handling `VIDEORESIZE` updates (`MIN_WIDTH=960, MIN_HEIGHT=640`), borderless `F11` fullscreen toggling + restoration, and proportional centered scaling (`composite_virtual` / `map_mouse_to_virtual`) for fixed `1200x800` screens.
- `utils/button.py` (`Button`): Reusable rounded Deep Teal glass button supporting `style="menu"` / default, hover/focus border accents, click-flash animations, keyboard focus sync, and `DISABLED` support.
- `utils/ui_theme.py`: Shared helpers `load_ui_font`, `wrap_text`, `load_underwater_background`, `build_glass_panel`, and `draw_screen_header`.
- `utils/helpers.py`: Project root path helper `get_project_root()` and `load_font()`.
- `utils/drawing.py`: Preserved Stage 1 drawing utilities.
- `game/camera.py` (`ThirdPersonCamera`): Third-person perspective projection behind the submarine with `set_world_bounds(world_cols, world_rows)`, `resize(viewport_rect)`, `reset(col, row)`, `update(dt, vcol, vrow, facing)`, `grid_to_world`, `world_to_screen`, and `is_visible`.
- `utils/environment_effects.py` (`UnderwaterEnvironment`): Loads pre-layered underwater reference assets from `assets/images/gameplay/`, pre-composites the wide parallax horizon/seabed backdrop (`resize`), adapts flora/bioluminescent anchors dynamically (`sync_world_bounds`), and renders parallax canyon cliffs, submerged research tower beacon, swaying light beams, seabed flora, and rising ambient particles.
- `utils/world_renderer.py` (`WorldRenderer25D`): Painter's-algorithm depth-sorted 2.5D rendering of `titan_sub_rear.png` + forward twin searchlights + stern engine wake bubbles, textured rocks (`rock_formation_0..3.png` across 3 pre-baked depth fog bands), world-anchored floor props, thermal vents, research capsules, researcher pods, extraction beacon, animated `predator_patrol.png`/`predator_chase.png`, seabed sonar wave, and scalable `M` tactical mini-map / radar window.

---

## B. Screen Registration & Navigation Map

All screens are registered in `TitanGame.__init__` (`main.py`) with these exact keys in `ScreenManager`:

| Key | Class | Incoming Transitions | Outgoing Transitions |
|---|---|---|---|
| `"menu"` | `MainMenuScreen` | Startup default; `BACK`/`ESC` from `level_select`, `how_to_play`, `architect_mode`, `result`; `RETURN TO MAIN MENU` from `gameplay` pause | `"level_select"`, `"architect_mode"`, `"how_to_play"`, `screen_manager.request_quit()` |
| `"level_select"` | `LevelSelectionScreen` | `NEW GAME` on `"menu"`; `START EXPEDITION` on `"how_to_play"`; `LEVEL SELECTION` on `"result"` | `"gameplay"` (Level 01 only; Levels 02/03 locked with notification), `"menu"` |
| `"how_to_play"` | `HowToPlayScreen` | `HOW TO PLAY` on `"menu"` | `"level_select"`, `"menu"` |
| `"architect_mode"` | `ArchitectModeScreen` | `ARCHITECT MODE` on `"menu"` | `"menu"` |
| `"gameplay"` | `GameplayScreen` | Level 01 on `"level_select"`; `RESTART MISSION` in pause; `REPLAY MISSION` on `"result"` | `"result"` (`finish_mission`), `"menu"` (pause menu) |
| `"result"` | `ResultScreen` | `GameplayScreen.finish_mission(success, reason)` when `snap.outcome in ("complete", "failed")` | `"gameplay"` (`reset=True`), `"level_select"`, `"menu"` |

Global display shortcut (handled in `TitanGame.handle_events`): `F11` toggles fullscreen/windowed mode on any screen.

---

## C. Screen Data Contracts

1. **Level Selection -> Gameplay** (`ScreenManager.set_screen`):
   ```python
   screen_manager.set_screen("gameplay", level_id=1, level_name="SHALLOW DESCENT")
   ```
   `GameplayScreen.on_enter(**kwargs)` creates/resets `GameplayAdapter(level_id, level_name)`, syncs `camera.set_world_bounds(cols, rows)` and `environment.sync_world_bounds(cols, rows)`, and snaps `camera.reset(*adapter.player.position)`.

2. **Gameplay <-> GameplayAdapter (`screens/integrations.py`)**:
   - `adapter.handle_event(event)`: Routes `SPACE` to `SonarSystem.activate(...)`, movement/interaction keys to `PlayerSubmarine.handle_keydown(...)`, and checks immediate extraction.
   - `adapter.update(delta_time, pressed_keys)`: Updates `ResourceManager`, `PlayerSubmarine`, `GameMap.update_highlights`, `SonarSystem`, all `Predator` instances in `self.predators`, hull-damage toast, extraction completion (`outcome = "complete"`), and resource failure (`outcome = "failed"`, `failure_reason`).
   - `adapter.get_snapshot() -> GameplaySnapshot`: Exposes `level_id`, `level_name`, `game_map`, `grid`, `player_pos`, `player_visual_pos`, `player_facing`, `oxygen`, `battery`, `hull`, `sonar_status`, `sonar_pulse_active`, `sonar_pulse_origin`, `sonar_pulse_progress`, `sonar_range`, `objectives`, `interaction_prompt`, `feedback_message`, `predators`, `predator_status`, `predator_danger`, `research_data_collected`, `research_data_total`, `researchers_rescued`, `researchers_total`, `extraction_reached`, `can_extract`, `score` (currently `None`), `outcome`, and `failure_reason`.

3. **Gameplay -> ResultScreen**:
   `GameplayScreen.finish_mission(success, reason=None)` passes:
   ```python
   screen_manager.set_screen(
       "result",
       success=success,
       level_id=self.level_id,
       level_name=self.level_name,
       duration_seconds=self.mission_timer,
       research_data=(snap.research_data_collected, snap.research_data_total),
       researchers_rescued=(snap.researchers_rescued, snap.researchers_total),
       hull=snap.hull,
       oxygen=snap.oxygen,
       battery=snap.battery,
       score=snap.score,
       reason=reason or snap.failure_reason,
   )
   ```

4. **ArchitectMode & HowToPlay <-> AlgorithmAdapter**:
   - `AlgorithmAdapter` dynamically inspects `algorithms.bfs`, `algorithms.dfs`, `algorithms.dijkstra`, `algorithms.astar`, and `algorithms.flood_fill`.
   - `run_algorithm(descriptor, grid, start, goal) -> AlgorithmRunResult` normalizes returned dicts/tuples/lists into `available`, `found`, `steps`, `visited`, `path`, `nodes_explored`, `path_length`, `path_cost`, `execution_ms`, and `message`.

---

## D. Team Ownership Matrix

| Team Member | Owned Modules | Notes |
|---|---|---|
| **Member 1** | `main.py`, `settings.py`, `screens/*`, `utils/*`, `game/camera.py`, `assets/images/gameplay/*` | UI, navigation, HUD, display/fullscreen, 2.5D rendering, adapter integration |
| **Member 2** | `game/map.py`, `game/map_generator.py`, `game/player.py`, `algorithms/dfs.py` | Map dimensions & generation, walkability, player grid movement/collision, DFS |
| **Member 3** | `game/sonar.py`, `game/missions.py`, `game/resources.py`, `algorithms/bfs.py`, `algorithms/flood_fill.py` | Sonar system, objectives/extraction, Oxygen/Battery/Hull logic, BFS, Flood Fill |
| **Member 4** | `game/predator.py`, `algorithms/dijkstra.py`, `algorithms/astar.py` | Predator AI patrol/chase/attack, Dijkstra, A* |

*(No files owned by Members 2, 3, or 4 were modified in this Member 1 finalization.)*

---

## E. Integration Dependencies

- `MainMenuScreen`, `LevelSelectionScreen`, `ResultScreen`: UI-only; depend only on `settings`, `utils/*`, `ScreenManager`, and `assets/images/main_menu_background.*`.
- `HowToPlayScreen`: Uses `AlgorithmAdapter` for live module availability (`OPERATIONAL` vs `PENDING MODULE`) and `GameplayAdapter` only as a diagnostic reference.
- `ArchitectModeScreen`: Depends on `algorithms/bfs.py`, `dfs.py`, `dijkstra.py`, `astar.py`, and `flood_fill.py` through `AlgorithmAdapter`.
- `GameplayScreen` + `WorldRenderer25D` + `ThirdPersonCamera` + `UnderwaterEnvironment`: Consume `GameMap`, `PlayerSubmarine`, `ResourceManager`, `MissionManager`, `SonarSystem`, and `Predator` state through `GameplayAdapter` / `GameplaySnapshot`.

---

## F. Known Issues & Pending Work

1. **Predator Damage Balancing (~13–17s Early Mission Failure in Playtesting)**:
   - Owned by **Member 3 / Member 4** (`game/predator.py` and `game/resources.py`): `Predator.ATTACK_RANGE = 1.1`, `ATTACK_COOLDOWN = 1.4`, `CHASE_STEP_INTERVAL = 0.34`, combined with `ResourceManager.PREDATOR_DAMAGE`, can drain Hull Integrity from 100% to 0% in roughly 13–17 seconds if the predator corners the submarine during a live play session.
   - Left untouched by Member 1 per team ownership rules; needs balancing by Members 3/4.
2. **Additional Levels (Levels 02 & 03 Locked)**:
   - Level 02 (`ABYSSAL TRENCH`) and Level 03 (`COLLAPSED RESEARCH ZONE`) remain locked in `LevelSelectionScreen`. When Member 2 implements multi-level map generation in `game/map_generator.py`, `GameplayScreen`, `ThirdPersonCamera`, `UnderwaterEnvironment`, and `WorldRenderer25D` already accept dynamic dimensions, multiple predators, and varying objective counts without UI changes.
3. **Optional Mission Score Field**:
   - `GameplaySnapshot.score` defaults to `None`. `ResultScreen` hides the score tile until Members 2/3/4 populate a real score calculation inside `GameplayAdapter`.
4. **Adapter Summary Field for Multiple Predators**:
   - In `screens/integrations.py`, `GameplayAdapter.get_snapshot().predator_status` reads `self.predators[0].get_threat_status(...)`. `GameplayScreen`'s Top HUD already evaluates all `snap.predators` directly by highest threat priority, but `GameplayAdapter.get_snapshot()` can be updated later if another module consumes `snap.predator_status`.

---

## G. How to Run the Project

From `D:\AI project` using the project virtual environment:

```powershell
.\TITAN\.venv\Scripts\python.exe .\TITAN\main.py
```

### Keyboard Controls (Gameplay)
- `W / A / S / D` or Arrow keys: Move submarine
- `E`: Interact (collect research data / rescue researcher)
- `SPACE`: Emit sonar pulse
- `M`: Toggle compact tactical grid map / radar window
- `F11`: Toggle fullscreen / windowed mode
- `ESC`: Pause / resume mission

---

## H. Testing Summary (Verified on Final Code)

- **Compile Check (`compileall`)**: Passed cleanly (`exit code 0`).
- **Six-Screen Navigation & UI Regression (`verify_all_six_screens.py`)**: Passed (`exit code 0`):
  - Verified all six screens (`menu`, `level_select`, `how_to_play`, `architect_mode`, `gameplay`, `result`), button clicks, keyboard navigation (`UP`/`DOWN`/`LEFT`/`RIGHT`/`ENTER`/`ESC`), Levels 02/03 remaining locked, How to Play card spacing (all 5 algorithm rows inside `"AI AND EXPLORATION"`), Architect Mode pre-run `"Press RUN or STEP"` metrics and live metrics after `STEP`/`RUN`/`PAUSE`/`RESET`/`SPEED` across all 5 algorithms, Gameplay `W/A/S/D` movement, `SPACE` sonar, `E` interactions, `ESC` pause/resume/restart resetting timer & resources, `F11` fullscreen toggle & restore, complete mission victory (`ResultScreen` `MISSION COMPLETE`), replay state reset, genuine hull `0%` failure (`ResultScreen` `MISSION FAILED` with cause), and clean application exit.
- **Display & Scale Verification (`verify_fullscreen.py` + `verify_large_map.py`)**: Passed previously (`(1920, 986)` native maximize at launch, `1200x800` restore, `980x680` responsive HUD wrap, `1920x1080` fullscreen, `~106 FPS` on `22x17` and `~100 FPS` on synthetic `60x45` map).
- **Gameplay Balance Caveat**: Full manual human evasion under aggressive predator damage was observed to require balancing by Members 3/4 (documented in Section F); automated traversal verified end-to-end objective collection and extraction routes via BFS.
