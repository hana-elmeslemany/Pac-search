# PAC-SEARCH 🟡

An interactive Pac-Man game built with **Python** and **Pygame**, demonstrating how AI search algorithms can guide enemies through a maze.

## Screenshots

### Main Menu
![PAC-SEARCH main menu](screenshots/main-menu.png)

### Level 1 — BFS
![PAC-SEARCH Level 1 with one ghost](screenshots/level-1-bfs.png)

### Level 2 — BFS and DFS
![PAC-SEARCH Level 2 with two ghosts](screenshots/level-2-bfs-dfs.png)

## About the project

In PAC-SEARCH, ghosts use different search strategies to find their way toward Pac-Man:

- **Level 1:** Blinky uses Breadth-First Search (BFS).
- **Level 2:** Blinky uses BFS, while Pinky uses Depth-First Search (DFS).

The game visualizes each ghost's planned path and the tiles explored by its search algorithm, helping make the difference between BFS and DFS easier to see.

## Features

- Two playable difficulty levels.
- BFS and DFS enemy pathfinding.
- Visual display of ghost paths and explored tiles.
- Pellets and power pellets.
- Score, lives, levels, and saved best score.
- Pause, resume, and fullscreen controls.

## Requirements

- Python 3.8 or newer
- Pygame

## Installation

1. Clone this repository:

   ```bash
   git clone https://github.com/hana-elmeslemany/Pac-search.git
   cd Pac-search
   ```

2. Install the dependency:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the game:

   ```bash
   python pac_search.py
   ```

## Controls

| Key | Action |
|---|---|
| Arrow keys / WASD | Move Pac-Man |
| P or Esc | Pause / resume |
| V | Cycle the search visualization |
| F11 | Toggle fullscreen |

There are also **PAUSE** and **EXIT** buttons below the game board.

## BFS vs. DFS

- **BFS** explores the maze level by level using a queue. In an unweighted maze, it finds a shortest path when one exists.
- **DFS** explores one branch deeply before backtracking, using a stack. It does not guarantee the shortest path.

Try both levels and watch the search visualization to compare how the algorithms explore the maze.

## Built with

- Python
- Pygame
- Breadth-First Search (BFS)
- Depth-First Search (DFS)

---

Made as an AI search algorithms project.
