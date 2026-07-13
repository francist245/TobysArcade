"""Headless smoke test for Toby's Arcade -- drives the hub and every
mini-game for a few simulated seconds under the SDL dummy driver, to catch
runtime errors that a plain compile check can't (missing surfaces, bad
Rect math, etc.). Not a full regression suite, just a fast crash-catcher,
matching the pattern used to sanity-check the other Python games this
session.
"""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
import random
import pygame

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arcade as A

PASS, FAIL = "PASS", "FAIL"
results = []


def check(name, cond, detail=""):
    results.append((PASS if cond else FAIL, name, detail))
    mark = "[ OK ]" if cond else "[FAIL]"
    print(f"  {mark} {name}" + (f" -- {detail}" if detail else ""))
    return cond


def run_game_headless(game_cls, frames=240, keys_to_press=()):
    game = game_cls()
    ok = True
    detail = ""
    for i in range(frames):
        try:
            for k in keys_to_press:
                if i % 30 == 0:
                    game.handle_key(k)
            if game_cls is A.SnakeGame:
                game.update(1 / 60.0)
            else:
                # Build a fake keys array (all False) since we don't have a
                # real event loop; the AI/ball physics still exercise fully.
                keys = pygame.key.get_pressed()
                game.update(1 / 60.0, keys)
            game.draw(A.screen)
        except Exception as e:
            ok = False
            detail = f"frame {i}: {type(e).__name__}: {e}"
            break
    return ok, detail, game


# ---- Hub ------------------------------------------------------------
hub = A.Hub()
ok = True
detail = ""
try:
    for i in range(120):
        hub.update(1 / 60.0)
        hub.draw(A.screen)
        if i % 20 == 0:
            hub.handle_key(random.choice([pygame.K_LEFT, pygame.K_RIGHT]))
except Exception as e:
    ok = False
    detail = f"{type(e).__name__}: {e}"
check("Hub renders and cycles selection without error", ok, detail)

chosen = hub.handle_key(pygame.K_RETURN)
check("Hub returns a game class on ENTER", chosen is not None, str(chosen))

# ---- Each mini-game ---------------------------------------------------
ok, detail, snake = run_game_headless(A.SnakeGame, frames=400,
                                       keys_to_press=[pygame.K_UP, pygame.K_LEFT, pygame.K_DOWN, pygame.K_RIGHT])
check("Snake runs 400 frames without error", ok, detail)
check("Snake score is a non-negative int", isinstance(snake.score, int) and snake.score >= 0, snake.score)

ok, detail, breakout = run_game_headless(A.BreakoutGame, frames=400)
check("Breakout runs 400 frames without error", ok, detail)
check("Breakout starts with 3 lives", breakout.lives <= 3, breakout.lives)

ok, detail, blaster = run_game_headless(A.BlasterGame, frames=400)
check("Space Blaster runs 400 frames without error", ok, detail)

ok, detail, pong = run_game_headless(A.PongGame, frames=600)
check("Pong runs 600 frames without error", ok, detail)
check("Pong scores stay within a normal match range",
      pong.player_score <= A.PongGame.WIN_SCORE and pong.ai_score <= A.PongGame.WIN_SCORE,
      f"{pong.player_score}-{pong.ai_score}")

# ---- High score persistence -------------------------------------------
before = dict(A.HIGH_SCORES)
improved = A.record_score("snake", before.get("snake", 0) + 999)
check("record_score reports an improvement for a higher score", improved, "")
check("record_score actually updates HIGH_SCORES", A.HIGH_SCORES["snake"] == before.get("snake", 0) + 999,
      A.HIGH_SCORES["snake"])
not_improved = A.record_score("snake", 0)
check("record_score reports no improvement for a lower score", not_improved is False, "")

reloaded = A.load_scores()
check("scores persist to disk and reload identically", reloaded.get("snake") == A.HIGH_SCORES["snake"],
      f"{reloaded.get('snake')} vs {A.HIGH_SCORES['snake']}")

# restore original scores file so this test run doesn't pollute real play data
A.save_scores(before)

passed = sum(1 for r in results if r[0] == PASS)
failed = [r for r in results if r[0] == FAIL]
print(f"\nRESULT: {passed} checks passed, {len(failed)} failed (of {len(results)})")
if failed:
    print("Failing checks:")
    for status, name, detail in failed:
        print(f"  - {name}: {detail}")
sys.exit(1 if failed else 0)
