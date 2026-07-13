# Toby's Arcade

A retro arcade cabinet packed with **four classic mini-games**, all picked
from one glowing neon hub screen. Built with Python + pygame, procedural
sound effects (no external audio assets), and persistent high scores.

## The games

| Cabinet | Game | How to play |
|---|---|---|
| 🐍 | **Snake** | Arrow keys to steer. Eat the red dot to grow and score; don't hit a wall or yourself. Speeds up as you grow. |
| 🧱 | **Breakout** | LEFT/RIGHT to move the paddle. Smash every brick; 3 lives. Clearing the board serves up a fresh layout. |
| 🛸 | **Space Blaster** | LEFT/RIGHT (or A/D) to move, SPACE (or UP) to shoot. Dodge and blast the descending invaders; 3 lives, gets faster over time. |
| 🏓 | **Pong** | UP/DOWN (or W/S) to move your paddle. First to 7 points beats the AI. |

## Controls

- **Hub:** LEFT / RIGHT to pick a cabinet, ENTER or SPACE to play, ESC to quit.
- **In any game:** ESC always returns you to the hub. Press R after a game
  over to instantly retry that same game.

## Running it

```
python arcade.py
```

Requires `pygame` (`pip install pygame`).

## Tests

`test_arcade.py` is a headless smoke test (runs under the SDL dummy driver)
that drives the hub and all four mini-games for several hundred frames each,
catching crashes/exceptions, and verifies high-score persistence round-trips
through `arcade_scores.json`.

```
python test_arcade.py
```

## Design notes

- One self-contained file (`arcade.py`) — no external asset files. Every
  sound effect is synthesized on the fly (square/saw/sine/noise waveforms
  with a simple envelope), the same approach used by Egg Invaders.
- High scores persist per-game in `arcade_scores.json` next to the script
  (git-ignored — it's per-machine save data, not source).
- A shared scanline overlay + neon glow-text helper give every screen the
  same retro-cabinet look, whichever game is active.
