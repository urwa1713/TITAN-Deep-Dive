# TITAN: DEEP DIVE

**AI-Powered 2.5D Underwater Exploration, Survival, and Rescue Simulation**

Built with **Python 3.12**, **Pygame 2.6.1**, and **Pillow**, *TITAN: Deep Dive* places the player inside an experimental research submarine descending through dangerous ocean trenches to recover research data, rescue stranded researchers, evade autonomous predators, and reach the extraction point.

---

## Core Features

### 1. Three Playable Levels (All Unlocked by Default)
- **Level 01 — Shallow Descent** (`22 × 17` grid): 3 Research Data nodes, 2 Stranded Researchers, 1 Predator patrol, gentle entry tuning.
- **Level 02 — Abyssal Trench** (`30 × 22` multi-corridor canyon): 4 Research Data nodes, 3 Stranded Researchers, 5 Thermal Hazards, 1 Predator patrol.
- **Level 03 — Collapsed Research Zone** (`40 × 28` multi-corridor research sector): 5 Research Data nodes, 4 Stranded Researchers, 6 Thermal Hazards, heightened Predator speed and range.

### 2. AI Algorithms (`algorithms/`)
- `bfs.py` (**Breadth-First Search**): Unweighted shortest-path search used in solvability validation and fallback routing.
- `dfs.py` (**Depth-First Search**): Chronological backtracking depth exploration.
- `dijkstra.py` (**Dijkstra's Algorithm**): Hazard-weighted (`cost=4.0` vs water `1.0`) optimal routing powering **route-aware objective guidance**.
- `astar.py` (**A\***): Heuristic-guided lowest-cost pathfinding (`g(n) + h(n)`) powering autonomous **Predator AI** navigation around obstacles.
- `flood_fill.py` (**Flood Fill**): Connected-component reachability analysis used by `game/map_generator.py` to validate every generated map.

### 3. Six Integrated Game Screens (`screens/`)
- **Main Menu (`menu.py`)**: Animated 9-frame GIF underwater canyon backdrop with console navigation (`NEW GAME`, `ARCHITECT MODE`, `HOW TO PLAY`, `EXIT GAME`).
- **Level Selection (`level_select.py`)**: Independent level launch for Levels 01, 02, and 03.
- **How to Play (`how_to_play.py`)**: Interactive briefing covering controls, survival systems, mission objectives, and live algorithm availability.
- **Architect Mode (`architect_mode.py`)**: Interactive AI algorithm visualizer (`RUN`, `PAUSE`, `STEP`, `RESET`, `SPEED`) displaying real explored nodes, paths, costs, and execution time.
- **Gameplay (`gameplay.py`)**: Third-person 2.5D perspective underwater renderer (`utils/world_renderer.py`), layered parallax underwater environment (`utils/environment_effects.py`), PUBG-style responsive two-row top HUD, persistent minimap / `M`-key expanded tactical radar with hazard/visibility legend, route-aware objective guidance, and Pause overlay (`ESC`).
- **Mission Result (`result_screen.py`)**: Victory/Failure summary with telemetry stats, failure cause, `REPLAY MISSION`, `LEVEL SELECTION`, and `MAIN MENU`.

---

## Project Structure

```text
TITAN/
├── main.py                        # Entry point, window/display management & 60 FPS loop
├── settings.py                    # Central configuration, dimensions, and approved colour theme
├── requirements.txt               # Python dependencies (pygame, Pillow)
├── README.md                      # Project overview and usage instructions
├── algorithms/                    # BFS, DFS, Dijkstra, A*, Flood Fill implementations
├── assets/                        # Main menu animated GIF, fonts, and gameplay sprites
├── docs/                          # Team handover & final project validation reports
├── game/                          # Map, generator, player, camera, predator, sonar, resources, missions
├── screens/                       # All six Pygame screens + integration adapters
├── utils/                         # 2.5D world renderer, underwater effects, display, UI theme & buttons
└── tests/                         # Comprehensive unit & end-to-end automated tests
```

---

## Running the Game

Using the project virtual environment from `D:\AI project`:

```powershell
.\TITAN\.venv\Scripts\python.exe .\TITAN\main.py
```

### Controls
| Key | Action |
|---|---|
| `W / A / S / D` or Arrow Keys | Move submarine |
| `E` | Interact (collect Research Data / rescue Researcher) |
| `SPACE` | Emit active Sonar pulse (`8%` battery, `3.5s` cooldown) |
| `M` | Toggle expanded Tactical Grid Map |
| `F11` | Toggle Fullscreen / Windowed mode |
| `ESC` | Pause / Resume mission |

---

## Verification & Testing

Run syntax compilation and all automated tests (`59` tests across 9 test modules):

```powershell
.\TITAN\.venv\Scripts\python.exe -m compileall -q TITAN
.\TITAN\.venv\Scripts\python.exe -m unittest discover -s TITAN/tests -v
```
