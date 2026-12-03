"""
Headless autopilot smoke test driven through the REAL 3D update loop
(Level3D.update), not a parallel simulation. This exercises exactly the
code path the actual 3D game will run every frame: held_keys input,
move_and_collide, hazard state machines, death/reset bookkeeping
(including the collapsing/blink/spike re-link-after-reset logic), and
the goal check -- for many consecutive frames and, when the bot dies,
across multiple resets.

Goal: integration confidence that Level3D's hand-ported update loop
behaves like the proven 2D loop over real play, not a re-derivation of
fairness (already proven in the 2D headless sim). A simple lookahead
bot (jump over gaps/hazards, otherwise walk right) is enough for this.
"""
import sys
sys.argv = [sys.argv[0]]
import pygame
from ursina import Ursina, held_keys

app = Ursina(window_type='offscreen', development_mode=False, show_ursina_splash=False)

sys.path.insert(0, '.')
from game.levels import LEVELS
from game3d.play3d import Level3D
from game.play import _solids, PLAYER_W

DT = 1 / 60
MAX_SECONDS = 45
LOOKAHEAD = 46  # px ahead of player's leading edge to probe for ground/hazard


def solid_at(level, elapsed, x, y):
    for r in _solids(level, elapsed):
        if r.collidepoint(x, y):
            return True
    return False


def hazard_ahead(level, player_rect, elapsed, window=70):
    probe = pygame.Rect(player_rect.right, player_rect.top - 10, window, player_rect.height + 20)
    for s in level["saws"]:
        if probe.colliderect(s["rect"]):
            return True
    for sp in level["saw_patrols"]:
        from game.play import _patrol_rect
        rect, _ = _patrol_rect(sp, elapsed)
        if probe.colliderect(rect):
            return True
    for t in level["spike_triggers"]:
        if t["state"] in ("rising", "risen") and probe.colliderect(t["spike"]):
            return True
    return False


def run_level(idx, verbose=False):
    lvl = Level3D(LEVELS[idx], idx + 1, len(LEVELS))
    held_keys.clear()
    held_keys['right arrow'] = 1
    t = 0.0
    deaths = 0
    jump_hold = 0.0
    while t < MAX_SECONDS:
        level, player = lvl.level, lvl.player
        # lookahead: is there ground under where we're about to step, or a
        # hazard in the next window? if so, jump (if grounded / coyote).
        want_jump = False
        foot_x = player.rect.centerx + LOOKAHEAD
        foot_y = player.rect.bottom + 6
        if player.grounded and not solid_at(level, lvl.elapsed, foot_x, foot_y):
            want_jump = True
        if player.grounded and hazard_ahead(level, player.rect, lvl.elapsed):
            want_jump = True

        held_keys['space'] = 1 if (want_jump or jump_hold > 0) else 0
        if want_jump:
            jump_hold = 0.08  # hold briefly so the edge-trigger in play3d reliably fires
        jump_hold = max(0.0, jump_hold - DT)

        lvl.update(DT)
        t += DT
        if lvl.cleared:
            if verbose:
                print(f"  cleared at t={t:.1f}s, deaths={lvl.total_deaths}")
            return True, lvl.total_deaths, t
        if lvl.total_deaths != deaths:
            deaths = lvl.total_deaths
            if deaths > 40:
                return False, deaths, t
    return False, deaths, t


results = []
for i in range(len(LEVELS)):
    ok, deaths, t = run_level(i)
    name = LEVELS[i]["name"]
    print(f"{i:2d} {name:<20} {'CLEARED' if ok else 'timeout/stuck':<15} deaths={deaths:<4} t={t:.1f}s")
    results.append((i, name, ok, deaths))

n_ok = sum(1 for *_, ok, _ in results if ok)
print(f"\n{n_ok}/{len(LEVELS)} cleared by lookahead autopilot (not all need to clear -- the 2D")
print("headless sim already proved fairness; this is an integration smoke test of the")
print("3D-driven update loop itself).")
