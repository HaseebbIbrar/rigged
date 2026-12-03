# RIGGED

A short, original trick-platformer in Python/Pygame, in the spirit of
*Level Devil*: run, jump, and reach the door across a sequence of
single-screen levels that look completely ordinary and are not.

This started as a bonus mode ("False Floor") inside the author's HCI &
Computer Graphics semester project, [Thrive](https://github.com/HaseebbIbrar),
and has been pulled out into its own standalone game here -- same core
toolkit, fully expanded with its own title screen, level sequence, and
five new trick mechanics.

**No assets, code, or levels were copied from Level Devil or any other
commercial game.** Everything here -- the physics, the level layouts,
the specific tricks, the visuals -- is original, built from the genre's
general conventions, not ported from any existing title.

## Why "Rigged"

Every trick is a deliberate, *telegraphed* violation of something the
player just learned to trust: a floor that's about to crumble still
visibly cracks first, a hidden spike rises over a fair warning window,
a reversed-controls zone is visually marked, and so on. The goal is for
every death to read as a fair, repeatable lesson rather than a cheap,
un-signalled gotcha -- the thing most trick platformers skip.

## Setup

```bash
# from inside this folder (Rigged/)
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
python main.py
```

(If `pip`/`pygame` has no pre-built wheel for your Python version yet,
`pip install pygame-ce` is a drop-in replacement that works the same way.)

## Controls

- **Arrow keys / A-D** -- move
- **Space / Up / W** -- jump
- **R** -- restart the current level instantly
- **Esc**, or the **"< Title"** button -- back to the title screen

Dying costs nothing but a moment: instant respawn at the level start, a
per-level and total death counter instead of a game-over screen. Your
best (fewest deaths, then fastest time) result per level and your best
full clear are saved to `stats.json`.

## 3D Mode

Per the instructor's recommendation, Rigged also ships as a full 3D
engine rewrite (not a cosmetic reskin): the same 20 levels, the same
physics, the same proven-fair hazard timing -- now rendered and played
in 3D with [Ursina](https://www.ursinaengine.org/) (built on Panda3D).

**Nothing about gameplay changed to get here.** `game3d/play3d.py`
imports `move_and_collide`, `GRAVITY`, every hazard helper, and all 20
level definitions directly from the original `core/` and `game/`
modules -- the exact pixel-space math already verified fair by the
headless simulation. The only new code is a presentation layer:
`core3d/conv.py` converts pixel coordinates to 3D world units with a
single uniform scale factor (which preserves every jump arc and timing
ratio exactly), and `game3d/play3d.py` builds and syncs a 3D Entity for
every platform, hazard, and the player, reusing the 2D update loop
line-for-line. Player movement stays locked to X/jump; depth (Z) is a
fixed cosmetic band, so it's "2.5D gameplay, full 3D rendering."

```bash
# from inside this folder (Rigged/)
pip install ursina
python main3d.py
```

**Controls:** same as the 2D game (arrows/A-D, Space/Up/W to jump, R to
restart, Esc to quit) with a camera that follows the player.

Project files:
  core3d/
    conv.py                pixel-space <-> 3D world-space conversion
  game3d/
    play3d.py                3D Entity construction + per-frame sync,
                              driving the original 2D gameplay loop
  main3d.py                   real windowed entry point (chase camera, HUD,
                               level-to-level progression)
  tools/bot_playthrough_3d.py   headless autopilot smoke test: drives the
                               real 3D update loop (not a separate
                               simulation) to confirm levels are reachable
                               and the integration (input, collision,
                               death/reset, goal) behaves correctly

## The 20 levels

| # | Level | The trick |
|---|---|---|
| 1 | First Steps | None -- learn the controls |
| 2 | Crumbling Floor | Platforms give way a beat after you land |
| 3 | Hidden Spikes | A safe-looking floor conceals a telegraphed rising hazard |
| 4 | Reverse Controls | A marked zone silently swaps left/right |
| 5 | The Fake Door | The visible goal is a decoy; the real one is revealed on approach |
| 6 | Invisible Platform | A "gap" that's too far to jump has a near-invisible bridge |
| 7 | Fake Spikes | Spikes that look lethal and aren't -- not every hazard is real either |
| 8 | Ceiling Drop | A corridor seals from above on a timer; sprint through, it always re-opens |
| 9 | Illusory Gap | A pit that isn't a pit at all -- the "missing" floor is solid |
| 10 | Final Gauntlet | Everything above, back to back, in one finale |
| 11 | Saw Line | Static spinning blades, lethal on touch -- jump them |
| 12 | Patrol | A blade sweeps back and forth on a fixed rhythm -- learn it, then run |
| 13 | Blackout | Floors blink on and off on a timer -- cross them, don't trust them |
| 14 | Crumbling Blades | The classic crumbling floor, now with a blade waiting on the far side |
| 15 | Reversed Blade | A reverse-controls zone with a blade past the exit -- don't let go too soon |
| 16 | Low Ceiling Sprint | Blades bracket a low corridor and a timed ceiling drop waits at the end |
| 17 | Double Patrol | Two patrolling blades on independent, offset rhythms |
| 18 | Vanishing Floor | Decoy spikes and blinking floors together -- nothing here is what it looks like |
| 19 | Mirror Door | A reverse zone, a blade, and a relocating real door, all at once |
| 20 | The Reckoning | Every trick in the game, back to back, with no second warning |

**New mechanics (levels 11-20):** circular saw hazards (static and
patrolling, on a deterministic triangle-wave sweep) and blink
platforms (on/off floors with a brief colour-shift warning before they
vanish), plus per-level colour theming. Like everything else in this
project, these are original implementations of generic trick-platformer
conventions -- no assets, code, or level layouts were copied from any
commercial game.

## Project structure

```
Rigged/
  main.py              title screen, level sequencing, transition/finale screens
  requirements.txt
  stats.json            created automatically on first run (gitignored)
  core/
    platformer.py         AABB move + collision resolution
    juice.py                screen shake, popups, pop/squash easing, pulse rings
    particles.py              small celebratory/impact particle bursts
    transform.py                lerp / lerp_color helper used for the crumbling-floor colour fade
    stats.py                     tiny JSON-backed best-per-level / best-full-clear table
    hud.py                        header/footer/back button, results overlay panel
  game/
    levels.py              all 20 level definitions, as plain data
    play.py                  the live gameplay loop: physics, every trick mechanic, rendering
```

## HCI & CG principles it demonstrates

- **Consistency & affordances (Nielsen).** Every trick works by first
  looking exactly like something safe or dangerous, then breaking that
  implied promise -- a playable study of what happens when an interface
  violates a user's learned expectations.
- **Visibility of system status.** No trick is a blind gotcha: hazards
  telegraph themselves (a rising spike, a cracking floor, a descending
  ceiling) well before they become lethal.
- **Moving-target acquisition.** The Fake Door level is a direct,
  playable demonstration of a studied HCI finding: a relocating target
  is reliably harder to acquire than a static one of the same size -- a
  real extension of Fitts's Law.
- **Real-time physics & continuous transformation (CG).** Axis-aligned
  collision resolution and a position recomputed every frame from
  velocity and gravity, the same "update coordinates every frame" idea
  behind classic 2D transformation work, just driven by physics instead
  of an eased animation curve.
