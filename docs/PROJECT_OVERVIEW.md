# TITAN: DEEP DIVE — Project Preview, Architecture & Technical Overview

## 1. Project Preview

**TITAN: Deep Dive** is an AI-powered 2.5D underwater exploration, survival, and rescue game developed with **Python 3.12**, **Pygame 2.6.1**, and **Pillow**. Players pilot an experimental deep-sea submarine from a third-person rear-view camera through dark oceanic trenches across three progressively larger levels—recovering scattered Research Data, rescuing stranded researchers, scanning uncharted fog-of-war corridors with active Sonar, managing Oxygen/Battery/Hull Integrity, evading autonomous predators, and returning safely to the Extraction Point.

The application combines an **interactive multi-screen expedition** with **Architect Mode**, a real-time AI visualization laboratory demonstrating **BFS, DFS, Dijkstra, A\*, and Flood Fill** side by side.

### Playable Levels (All Unlocked Independently)

| Level | Title | Grid Size | Research Data | Researchers | Terrain Focus |
|---|---|---:|---:|---:|---|
| **01** | **Shallow Descent** | `22 × 17` | 3 | 2 | Introductory trench, obstacles, 3 hazards, 1 gentler predator patrol |
| **02** | **Abyssal Trench** | `30 × 22` | 4 | 3 | Multi-corridor reef canyon, 5 hazards, standard predator patrol |
| **03** | **Collapsed Research Zone** | `40 × 28` | 5 | 4 | Large multi-corridor sector, 6 hazards, heightened predator range & speed |

---

## 2. Technology Stack & Technical Standards

- **Language & Runtime**: Python `3.12`
- **Core Libraries (`requirements.txt`)**:
  - `pygame>=2.5.0` (verified on `2.6.1`): Single-window loop (`60 FPS`), event handling, Surface/SRCALPHA compositing, font rendering, and resize/fullscreen management.
  - `pillow>=10.0.0`: High-quality `ImageOps.fit(..., Image.Resampling.LANCZOS, centering=(0.5, 0.5))` cover-fit cropping for the 9-frame Main Menu GIF and underwater artwork, plus gameplay PNG asset loading.
- **Python Standard Library**: `collections.deque` (BFS/Flood Fill), `heapq` (Dijkstra/A\*), `time.perf_counter` (benchmarks & algorithm timings), `dataclasses`, `inspect`, `importlib`, `ctypes` (Windows DPI awareness & native maximize/fullscreen), `math`, `unittest`.
- **Approved Visual Design System (`settings.py`)**:
  - **Ice Mist** (`UI_TITLE_TEXT` / `UI_PRIMARY_TEXT`): `#DCEBE8` `(220, 235, 232)`
  - **Pale Seafoam** (`UI_BODY_TEXT` / `UI_SECONDARY_TEXT`): `#B7D2CB` `(183, 210, 203)`
  - **Sea-Glass Teal** (`UI_HOVER_ACCENT` / `UI_HOVER_GLOW`): `#68B7A7` `(104, 183, 167)`
  - **Ocean Slate** (`UI_MUTED_BORDER` / `UI_LOCKED`): `#6E7C80` `(110, 124, 128)`
  - **Deep Teal** (`UI_PANEL`): `#1C3A4A` `(28, 58, 74)`

---

## 3. Two-Layer Architecture & Folder Structure

TITAN strictly separates **authoritative logical simulation** from **visual 2.5D projection and UI**, connected via adapter classes so AI algorithms operate on clean discrete grid state while rendering stays smooth at `60 FPS`.

```text
TITAN/
├── main.py                         # TitanGame loop, virtual/native draw routing, DPI setup
├── settings.py                     # Window, grid, colour palette, typography, resource defaults
├── requirements.txt                # pygame & pillow dependencies
├── README.md                       # Usage guide and quick-start commands
├── algorithms/                     # Pure grid-based AI search & pathfinding implementations
│   ├── bfs.py                      # Unweighted shortest path & exploration trace
│   ├── dfs.py                      # Depth-first exploration with chronological backtracking
│   ├── dijkstra.py                 # Hazard-weighted lowest-cost pathfinding
│   ├── astar.py                    # Heuristic-guided lowest-cost pathfinding (f = g + h)
│   └── flood_fill.py               # Connected-component reachability & solvability check
├── game/                           # Core logical simulation & camera systems
│   ├── map.py                      # GameMap grid storage, cell constants, exploration & sonar TTL
│   ├── map_generator.py            # Deterministic level layouts & flood_fill validation
│   ├── player.py                   # PlayerSubmarine movement, collisions & hazard cooldowns
│   ├── resources.py                # ResourceManager (Oxygen, Battery, Hull & failure states)
│   ├── sonar.py                    # SonarSystem scan range, battery cost & pulse timers
│   ├── missions.py                 # MissionManager data/researcher tracking & extraction lock
│   ├── predator.py                 # Autonomous Predator AI, A* path caching & threat aggregation
│   └── camera.py                   # ThirdPersonCamera 2.5D perspective projection
├── screens/                        # UI screens & game/algorithm adapters
│   ├── base_screen.py              # BaseScreen lifecycle & background/foreground hooks
│   ├── screen_manager.py           # Screen registry & transition router
│   ├── integrations.py             # AlgorithmAdapter & GameplayAdapter (snapshot + guidance)
│   ├── menu.py                     # MainMenuScreen (9-frame animated GIF + left console)
│   ├── level_select.py             # LevelSelectionScreen (3 unlocked mission cards)
│   ├── how_to_play.py              # HowToPlayScreen (systems briefing & live AI status)
│   ├── architect_mode.py           # ArchitectModeScreen (live AI step/run visualizer)
│   ├── gameplay.py                 # GameplayScreen (2.5D scene, PUBG top HUD, Pause, M map)
│   └── result_screen.py            # ResultScreen (victory/failure telemetry & actions)
├── utils/                          # Rendering, display, theming, and reusable UI widgets
│   ├── display.py                  # DisplayManager (maximize, resize, F11 fullscreen, scaling)
│   ├── ui_theme.py                 # Glass panel builder, fonts, text wrap, LANCZOS backgrounds
│   ├── button.py                   # Reusable rounded glass Button with hover/focus/click FX
│   ├── world_renderer.py           # WorldRenderer25D (depth-sorted 2.5D sprites & tactical map)
│   ├── environment_effects.py      # UnderwaterEnvironment (parallax reefs, rays, particles)
│   ├── drawing.py                  # Preserved Stage 1 fallback rendering helpers
│   └── helpers.py                  # Project root resolution and safe font loading
├── assets/                         # Animated GIF, high-res backdrop JPEG, gameplay sprites, fonts
├── docs/                           # Team handover and technical project documentation
└── tests/                          # 60 automated unit, rendering, and full-mission tests
```

---

## 4. Main Classes & Module Responsibilities

### A. Application Shell, Display & Screen Routing
| Class / Module | Location | Purpose & Key Responsibilities |
|---|---|---|
| `TitanGame` | `main.py` | Initializes Pygame and `DisplayManager`, registers all 6 screens in `ScreenManager`, translates mouse coordinates for virtual UI overlays, routes `QUIT` / `F11` / `VIDEORESIZE`, caps `delta_time` (`0.1s`), and runs the `60 FPS` loop. |
| `DisplayManager` | `utils/display.py` | Manages the single `pygame.RESIZABLE` window, Windows DPI awareness (`enable_windows_dpi_awareness`), native Win32 maximize (`ShowWindow(..., 3)`), borderless `F11` fullscreen toggle (`pygame.NOFRAME`), `VIDEORESIZE` clamping (`MIN_WIDTH=960`, `MIN_HEIGHT=640`), and proportional `1200×800` UI scaling (`horizontal_align` `"left"` or `"center"`). |
| `BaseScreen` & `ScreenManager` | `screens/base_screen.py`, `screens/screen_manager.py` | Defines shared hooks (`supports_native_resize`, `ui_horizontal_align`, `on_enter`, `on_resize`, `handle_event`, `update`, `draw_background`, `draw_foreground`, `draw`) and manages transitions via `set_screen(name, **kwargs)`. |
| `Button` | `utils/button.py` | Reusable rounded translucent glass button supporting mouse hover/click transitions, keyboard focus (`is_focused`), disabled states, and click-flash animations. |

### B. The Six Screens
| Screen Class | File | Role |
|---|---|---|
| `MainMenuScreen` | `screens/menu.py` | Displays cover-fitted 9-frame animated `main_menu_background.gif` (`_get_gif_frames_for_size`), drifting particles, swaying light ray, left-aligned control console (`NEW GAME`, `ARCHITECT MODE`, `HOW TO PLAY`, `EXIT GAME`), and keyboard navigation. |
| `LevelSelectionScreen` | `screens/level_select.py` | Renders three `_LevelCard` rounded glass cards over full-window cover-fitted artwork allowing direct launch into Level 01, 02, or 03. |
| `HowToPlayScreen` | `screens/how_to_play.py` | Displays five glass cards covering Mission Overview, active controls, Survival Systems, Mission Objectives, and live AI module availability queried via `AlgorithmAdapter`. |
| `ArchitectModeScreen` | `screens/architect_mode.py` | Interactive `15 × 11` grid laboratory (with rock walls and weighted thermal cells) to visually `RUN`, `PAUSE`, `STEP`, `RESET`, and cycle `SPEED` (`0.5x`–`4.0x`) across all 5 AI algorithms while displaying live metrics (`Nodes Explored`, `Path Length`, `Path Cost`, `Execution Time`). |
| `GameplayScreen` | `screens/gameplay.py` | Native-resize (`supports_native_resize = True`) 2.5D expedition view featuring a two-row PUBG-style top HUD (`Row 1`: branding/level, timer/status, heading & Pause; `Row 2`: Oxygen, Battery, Hull, Sonar, Objectives, Threat Monitor), persistent minimap / `M`-key expanded tactical map, route-aware objective guidance card, contextual prompts, and Pause modal (`ESC`). |
| `ResultScreen` | `screens/result_screen.py` | Displays `MISSION COMPLETE` or `MISSION FAILED`, failure cause (if failed), telemetry tiles (Duration, Data, Researchers, Hull, Oxygen, Battery), and `REPLAY MISSION` / `LEVEL SELECTION` / `MAIN MENU` actions. |

### C. Integration Layer (`screens/integrations.py`)
- **`AlgorithmAdapter`, `AlgorithmDescriptor`, `AlgorithmRunResult`**: Dynamically inspects modules in `algorithms/` via `importlib` & `inspect`, normalizing their returned paths, visited traces, costs, and timings cleanly for `ArchitectModeScreen` and `HowToPlayScreen`.
- **`GameplayAdapter`, `GameplaySnapshot`**: Coordinates `GameMap`, `PlayerSubmarine`, `ResourceManager`, `MissionManager`, `SonarSystem`, and `Predator` instances. Configures level-scaled predator difficulty (`_LEVEL_PREDATOR_PROFILES`), aggregates threat state across all predators, computes cached Dijkstra/BFS **route-aware objective guidance** (`_get_next_objective`), and emits immutable-style `GameplaySnapshot` telemetry every frame.

### D. Core Simulation Systems (`game/`)
- **`GameMap` (`game/map.py`)**: Stores `grid[row][col]` with cell types (`CELL_WATER=0`, `CELL_ROCK=1`, `CELL_HAZARD=2`, `CELL_START=3`, `CELL_DATA=4`, `CELL_RESEARCHER=5`, `CELL_EXTRACTION=6`), tracks `explored` fog-of-war coordinates (`reveal_radius`), expires `sonar_highlighted` timers (`update_highlights`), and provides walkability/neighbor checks.
- **`generate_level_map` (`game/map_generator.py`)**: Constructs deterministic trench maps for Levels 1–3 with multi-opening coral reef canyons, rock outcrops, hazards, patrols, and coral metadata, validating reachability of every objective and patrol point via `flood_fill`.
- **`PlayerSubmarine` (`game/player.py`)**: Handles 4-directional WASD/Arrow movement (`STEP_REPEAT_INTERVAL = 0.15s`), wall/bounds collision, smooth visual interpolation (`VISUAL_LERP_SPEED = 16.0`), exploration reveal, `E` interactions, and hazard damage cooldown (`HAZARD_DAMAGE_COOLDOWN = 1.1s`).
- **`ResourceManager` (`game/resources.py`)**: Tracks Oxygen (`0.65%/s` drain), Battery (`0.32%/s` drain), and Hull Integrity (`12.0` thermal hazard damage, `16.0` default predator damage), recording `last_damage_source` and survival failure conditions (`oxygen <= 0` or `hull <= 0`).
- **`SonarSystem` (`game/sonar.py`)**: Consumes `8.0%` battery (`SONAR_BATTERY_COST`) with a `3.5s` cooldown, revealing tiles within `scan_range = 4`, animating an expanding `0.85s` seabed pulse, and highlighting nearby objectives, hazards, and predators for `4.0s`.
- **`MissionManager` (`game/missions.py`)**: Tracks collected research data and rescued researchers, supports `E` interaction on the current or adjacent cardinal tiles, clears completed map markers to `CELL_WATER`, and unlocks `can_extract()` + `check_extraction()` only after all primary objectives succeed.
- **`Predator` & `aggregate_threat_status` (`game/predator.py`)**: Autonomous `PATROL -> CHASE -> RETURN -> PATROL` state machine using A\* path step caching (`_compute_next_step`, BFS fallback), spawn grace protection (`SPAWN_GRACE_SECONDS = 3.0`), and cooldown-gated discrete hull attacks (`ATTACK_COOLDOWN = 1.8`). `aggregate_threat_status()` ranks threat across multiple predators (`ATTACKING > CHASING > DETECTED > RETURNING > CLEAR`).
- **`ThirdPersonCamera` (`game/camera.py`)**: Tracks behind the submarine (`FOLLOW_DISTANCE = 2.45`, `CAMERA_HEIGHT = 1.62`, `SUB_HEIGHT = 0.56`) with smooth yaw banking (`MAX_BANK_YAW = 0.14`) and height-locked square-aspect perspective projection (`grid_to_world`, `world_to_screen`, `is_visible`).

### E. 2.5D Rendering & Environment (`utils/`)
- **`UnderwaterEnvironment` (`utils/environment_effects.py`)**: Loads layered artwork from `assets/images/gameplay/`, pre-bakes parallax canyon, seabed, coral reef silhouettes, research spire beacon, swaying volumetric light rays, and drifting particles anchored dynamically to `world_cols × world_rows`.
- **`WorldRenderer25D` & `is_predator_visible` (`utils/world_renderer.py`)**: Depth-sorts rocks (3 fog bands), floor flora, thermal hazards, research capsules, researcher pods, extraction beacon, visible predators, and the rear-view `titan_sub_rear.png` submarine (with twin headlights and engine wake bubbles) via painter's algorithm. Shares `is_predator_visible()` between 2.5D rendering and `_draw_tactical_map()` (showing distinct amber hazard cells and an 8-symbol wrapped legend fitting `22×17`, `30×22`, and `40×28`).

---

## 5. AI Algorithms Integration (`algorithms/`)

Every algorithm returns a unified trace dictionary (`found`, `path`, `visited`, `steps`, `nodes_explored`, `path_length`, `cost`, `execution_ms`):

| Algorithm | Module | Mechanism & Weights | Role in TITAN |
|---|---|---|---|
| **BFS** | `algorithms/bfs.py` | FIFO queue (`deque`), uniform edge cost | Shortest unweighted fallback routing & Architect visualization |
| **DFS** | `algorithms/dfs.py` | Iterative stack exploration with backtracking | Labyrinth depth trace & Dead-end exploration in Architect Mode |
| **Dijkstra** | `algorithms/dijkstra.py` | Min-heap (`heapq`), normal water `1.0`, hazard `4.0` | **Objective Guidance** (`_get_next_objective`) avoiding hazards to nearest known target |
| **A\*** | `algorithms/astar.py` | Min-heap (`g(n) + Manhattan h(n)`), hazard weight `4.0` | **Autonomous Predator AI** pursuit & return navigation with step caching |
| **Flood Fill** | `algorithms/flood_fill.py` | BFS connected-region sweep | **Map Generation Validation** guaranteeing every objective & patrol waypoint is reachable |

---

## 6. Key Technical Flows

1. **Full-Window Display & Proportional UI Scaling**:
   - `GameplayScreen` renders natively across the full window surface (`(win_w, win_h)`).
   - Non-gameplay screens render their background (`ImageOps.fit` LANCZOS center-crop) across the full `(win_w, win_h)` window (eliminating vertical letterbox bars across `1200×800`, `1600×900`, `1920×1080`, and maximized/fullscreen displays), then composite their proportionally scaled `SRCALPHA` UI (`ui_horizontal_align = "left"` on Main Menu; `"center"` on Level Select, How to Play, Architect Mode, and Result Screen) while mapping mouse input back inversely via `DisplayManager.map_mouse_to_virtual()`.
2. **Controls Reference**:
   - `W / A / S / D` or Arrow keys: Move submarine
   - `E`: Interact (collect Research Data / rescue Researcher)
   - `SPACE`: Emit Sonar pulse (`8%` battery, `3.5s` cooldown)
   - `M`: Toggle expanded Tactical Grid Map
   - `F11`: Toggle Fullscreen / Windowed mode
   - `ESC`: Pause / Resume mission (or return/dismiss on menu screens)

---

## 7. Running & Verification Summary

### Launch Commands (from `D:\AI project`)
```powershell
# Run the game
.\TITAN\.venv\Scripts\python.exe .\TITAN\main.py

# Run syntax check + full automated test suite
.\TITAN\.venv\Scripts\python.exe -m compileall -q TITAN
.\TITAN\.venv\Scripts\python.exe -m unittest discover -s TITAN/tests -v
```

### Final Verification Results

| Check | Outcome | Observed Result |
|---|---|---|
| `compileall -q TITAN` | Passed | Exit code `0` |
| `unittest discover -s TITAN/tests -v` | Passed | `60` tests passed in `10.012s` across 10 test modules (`0` failures, `0` errors, `0` skipped) |
| Full-window sizing & edge coverage | Passed | Verified all 6 screens + Pause overlay fill `1200×800`, `1600×900`, `1920×1080`, and `960×640` edge-to-edge with zero black vertical side bars plus accurate mouse coordinate mapping |
| Automated Level 1–3 missions | Passed | Dijkstra/BFS-guided playthroughs completed Levels 01, 02, and 03; verified oxygen & hull depletion transitions, sonar low-battery cutoff, and replay resets |
| Headless SDL (`dummy` driver) benchmarks | Measured | 90-frame gameplay: L1 avg `12.94ms` (worst `19.72ms`), L2 avg `11.54ms` (worst `16.59ms`), L3 avg `13.03ms` (cold frame-0 cache build `50.01ms` / `36.62ms`; steady frames `10.75–12.73ms`). Warm 1600×900 non-gameplay: `menu` avg `24.51ms`, `level_select` avg `26.37ms`. |

*(Note: Runtime navigation, full-mission runs, and benchmarks were executed automatically under headless SDL (`dummy` driver); interactive live-window visual testing runs directly via `.\TITAN\.venv\Scripts\python.exe .\TITAN\main.py`.)*
