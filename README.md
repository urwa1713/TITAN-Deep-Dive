# TITAN: Deep Dive

**AI-Powered Underwater Rescue and Survival Game**

A university Artificial Intelligence semester project built with Python 3 and Pygame.

## Overview

In **TITAN: Deep Dive**, the player pilots an experimental submarine through a dark underwater trench to explore hidden pathways using sonar, collect research data, evade underwater predators, manage battery, oxygen, and hull integrity, rescue stranded researchers, and return to the extraction point.

The game will feature three levels:

1. Shallow Descent
2. Abyssal Trench
3. Collapsed Research Zone

It will also include an **Architect Mode** to visually demonstrate the AI pathfinding and search algorithms operating inside the game.

## Stage 1 Status

Stage 1 establishes the foundational modular architecture, central configuration (`settings.py`), Pygame window initialization, main game loop (`main.py`), deep-navy underwater theme, title header, and the initial grid layout with reserved space for future HUD panels.

## Project Structure

```text
TITAN/
├── main.py
├── settings.py
├── requirements.txt
├── README.md
├── assets/
│   ├── images/
│   ├── sounds/
│   └── fonts/
├── screens/
│   ├── __init__.py
│   ├── menu.py
│   ├── level_select.py
│   ├── gameplay.py
│   ├── architect_mode.py
│   └── result_screen.py
├── game/
│   ├── __init__.py
│   ├── player.py
│   ├── map.py
│   ├── map_generator.py
│   ├── predator.py
│   ├── sonar.py
│   ├── resources.py
│   └── missions.py
├── algorithms/
│   ├── __init__.py
│   ├── bfs.py
│   ├── dfs.py
│   ├── dijkstra.py
│   ├── astar.py
│   └── flood_fill.py
└── utils/
    ├── __init__.py
    ├── drawing.py
    └── helpers.py
```

## Setup and Running

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Run the application from inside the `TITAN` directory:

```bash
python main.py
```
