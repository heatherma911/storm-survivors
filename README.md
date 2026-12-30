# Storm Survivors

A small top-down survival game made with Python and [Pygame](https://www.pygame.org/).
You and 5 bots fight on a grass field while a purple storm closes in.
Stay inside the safe circle and be the last one standing!

## Controls

| Action | Keys |
|---|---|
| Move | Arrow keys or WASD |
| Shoot | Press or hold Space |
| Aim | Automatic: your gun aims at the nearest enemy (red ring) |
| Build a wall | E (10 walls each round; walls block bullets and break after 5 hits) |
| Pick up | Walk over it: a health pack (white box, red cross) heals 30, a wall crate (wooden box) gives +3 walls |

## How to run

1. Install [Python 3](https://www.python.org/downloads/).
2. Install Pygame:
   ```
   pip3 install pygame
   ```
3. In this folder, run:
   ```
   python3 storm_survivors.py
   ```

## Tweak the game

All the settings are at the top of `storm_survivors.py`: number of bots, speeds,
damage, how well bots aim, how fast the storm shrinks, and the colors.
