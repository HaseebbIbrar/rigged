"""
main3d.py -- Rigged 3D: the real, playable entry point.

Launches a real Ursina window (not offscreen) and runs the full 40-level
sequence using the exact same proven pixel-space gameplay logic as the
2D game (see game3d/play3d.py for how that's wired up). This module only
adds presentation: a free-look chase camera, a minimal flat-UI HUD
(pause/restart icon buttons + a per-chapter progress-dot row -- the
same generic icon-button-plus-progress-dots convention every game in
this genre uses, built from scratch here, no copied art or code),
level-to-level progression, and input handling -- no gameplay math.

Controls:
  Left/Right or A/D       - move
  Space/W/Up              - jump
  R                       - restart the level instantly (always works,
                             even while paused -- dying costs nothing)
  Esc / pause icon        - pause
  Hold left mouse + drag  - orbit the camera around the player to see
                            the level in full 3D; release to ease back
                            to the tuned, fair gameplay framing (safe to
                            use any time -- movement/jump are keyboard
                            only, so this never steals a game input)
"""
import math
import sys
sys.path.insert(0, '.')

from ursina import (
    Ursina, Entity, Text, Button, camera, destroy, held_keys, mouse,
    time as ursina_time, window, color, Vec3, application, invoke,
)

from game.levels import LEVELS
from game3d.play3d import Level3D
from core3d.conv import world_x

app = Ursina(title="Rigged 3D", borderless=False, development_mode=False)
window.fps_counter.enabled = False
window.exit_button.visible = False

CHAPTER_SIZE = 5

# ---- the tuned default camera (the framing verified good across every
# mechanic type in the render sweep): elevated, pulled back, looking
# down slightly at the player. Free-look orbits around this and eases
# back to it so gameplay always stays fair.
# Pulled back further than the first pass (both dy/dz up ~40%, plus a
# wider FOV) so the player reads smaller on screen and more of each
# level -- gaps, ledges, what's coming up -- is visible at once, rather
# than feeling like a close-up on a single platform.
BASE_DY = 10.4
BASE_DZ = 22.0
BASE_DIST = math.hypot(BASE_DY, BASE_DZ)
BASE_PITCH = math.degrees(math.asin(BASE_DY / BASE_DIST))
BASE_YAW = 0.0
BASE_FOV = 68
PITCH_MIN, PITCH_MAX = 6.0, 82.0
ORBIT_SENSITIVITY = 160.0
RETURN_SPEED = 5.0  # how fast the camera eases back to the tuned framing

# ---- flat, minimal chrome palette: a constant dark panel color so
# icon buttons / dots / menus read clearly no matter which of the 40
# per-level palettes (game/levels.py "theme") is currently active.
PANEL_COLOR = color.rgba32(24, 18, 16, 235)
PANEL_HOVER = color.rgba32(46, 34, 30, 235)
ICON_COLOR = color.rgb32(238, 228, 214)
DOT_FILLED = color.rgb32(238, 228, 214)
DOT_EMPTY = color.rgba32(238, 228, 214, 55)

state = {
    "idx": 0, "lvl": None, "cam_x": 0.0, "restart_edge": True,
    "paused": False, "_esc_edge": True,
    "yaw": BASE_YAW, "yaw_target": BASE_YAW,
    "pitch": BASE_PITCH, "pitch_target": BASE_PITCH,
    "dist": BASE_DIST, "dist_target": BASE_DIST,
}


def _apply_camera():
    yaw_r = math.radians(state["yaw"])
    pitch_r = math.radians(state["pitch"])
    d = state["dist"]
    offset = Vec3(d * math.cos(pitch_r) * math.sin(yaw_r),
                  d * math.sin(pitch_r),
                  -d * math.cos(pitch_r) * math.cos(yaw_r))
    focus = Vec3(state["cam_x"], 1.6, 0)
    camera.position = focus + offset
    camera.look_at(focus)
    camera.fov = BASE_FOV


# ---------------- transient banner (hint at level start, "Level
# Clear!", the finale) -- the only text shown; everything else is icons
# and dots, in keeping with a flat, minimal interface. ----------------

banner_text = Text(parent=camera.ui, text="", position=(0, 0.1), origin=(0, 0),
                    scale=2.2, color=ICON_COLOR, background=True)
banner_text.enabled = False


def show_banner(msg, seconds=1.1, small=False):
    banner_text.text = msg
    banner_text.scale = 1.1 if small else 2.2
    banner_text.enabled = True
    invoke(setattr, banner_text, "enabled", False, delay=seconds)


# ---------------- pause / restart / quit ----------------

def toggle_pause():
    state["paused"] = not state["paused"]
    pause_panel.enabled = state["paused"]


def restart_level():
    build_level(state["idx"])


def quit_game():
    application.quit()


# ---------------- minimal flat HUD: icon buttons + progress dots ----------------

def _icon_button(symbol, x, on_click):
    btn = Button(parent=camera.ui, text=symbol, color=PANEL_COLOR,
                 highlight_color=PANEL_HOVER, pressed_color=PANEL_HOVER,
                 text_color=ICON_COLOR, scale=(0.07, 0.07), position=(x, 0.45))
    btn.on_click = on_click
    return btn


pause_btn = _icon_button("| |", -0.86, toggle_pause)
restart_btn = _icon_button("R", -0.78, restart_level)

dots = []
for _i in range(CHAPTER_SIZE):
    _x = -0.105 + _i * 0.045
    dots.append(Entity(parent=camera.ui, model='quad', color=DOT_FILLED,
                        scale=0.034, position=(_x, 0.45, 0)))


def _update_dots(idx):
    pos = idx % CHAPTER_SIZE
    for i, d in enumerate(dots):
        d.color = DOT_FILLED if i <= pos else DOT_EMPTY


# ---------------- pause overlay ----------------

pause_panel = Entity(parent=camera.ui, enabled=False)
Entity(parent=pause_panel, model='quad', color=color.rgba32(10, 8, 8, 200),
       scale=(window.aspect_ratio * 1.05, 1.05), z=1)
Text(parent=pause_panel, text="Paused", origin=(0, 0), position=(0, 0.26),
     scale=2.4, color=ICON_COLOR)
Text(parent=pause_panel,
     text="Arrows/A-D move  ·  Space/W/Up jump  ·  R restart\nHold left mouse + drag (off the UI) to look around",
     origin=(0, 0), position=(0, 0.12), scale=0.9, color=color.rgba32(238, 228, 214, 210))


def _menu_button(label, y, on_click):
    btn = Button(parent=pause_panel, text=label, color=PANEL_COLOR,
                 highlight_color=PANEL_HOVER, pressed_color=PANEL_HOVER,
                 text_color=ICON_COLOR, scale=(0.3, 0.09), position=(0, y))
    btn.on_click = on_click
    return btn


_menu_button("Resume", -0.04, toggle_pause)
_menu_button("Restart Level", -0.16, lambda: (toggle_pause(), restart_level()))
_menu_button("Quit", -0.28, quit_game)


def build_level(idx):
    if state["lvl"] is not None:
        state["lvl"].destroy()
    lvl = Level3D(LEVELS[idx], idx + 1, len(LEVELS))
    state["lvl"] = lvl
    state["idx"] = idx
    state["cam_x"] = world_x(lvl.data["start"][0])
    state["yaw"] = state["yaw_target"] = BASE_YAW
    state["pitch"] = state["pitch_target"] = BASE_PITCH
    state["dist"] = state["dist_target"] = BASE_DIST
    _apply_camera()
    _update_dots(idx)
    if lvl.data.get("hint"):
        show_banner(lvl.data["hint"], seconds=3.2, small=True)


build_level(0)


def update():
    lvl = state["lvl"]
    if lvl is None:
        return

    # Esc toggles the pause menu (same as clicking the pause icon).
    if held_keys['escape'] and state["_esc_edge"]:
        toggle_pause()
    state["_esc_edge"] = not held_keys['escape']

    # R always restarts instantly -- dying/restarting costs nothing, by
    # design, so it isn't gated behind the pause menu.
    if not state["paused"]:
        want_restart = held_keys['r']
        if want_restart and state["restart_edge"]:
            restart_level()
            state["restart_edge"] = False
            return
        state["restart_edge"] = not want_restart

    # ---- free-look: hold left mouse button and drag to orbit the
    # camera around the player and see the level in full 3D; release
    # to ease back to the tuned, fair gameplay framing. This never
    # touches movement/jump (keyboard only), only the camera -- so it's
    # safe to use mid-run without it eating a game input.
    if mouse.left and not getattr(mouse, 'hovered_entity', None):
        state["yaw_target"] += mouse.velocity[0] * ORBIT_SENSITIVITY
        state["pitch_target"] -= mouse.velocity[1] * ORBIT_SENSITIVITY
        state["pitch_target"] = max(PITCH_MIN, min(PITCH_MAX, state["pitch_target"]))
    else:
        state["yaw_target"] = BASE_YAW
        state["pitch_target"] = BASE_PITCH
    k = min(1.0, ursina_time.dt * RETURN_SPEED)
    state["yaw"] += (state["yaw_target"] - state["yaw"]) * k
    state["pitch"] += (state["pitch_target"] - state["pitch"]) * k
    state["dist"] += (state["dist_target"] - state["dist"]) * k

    if state["paused"]:
        _apply_camera()
        return

    lvl.update(ursina_time.dt)

    target_x = world_x(lvl.player.rect.centerx)
    state["cam_x"] += (target_x - state["cam_x"]) * min(1.0, ursina_time.dt * 4.0)
    _apply_camera()

    if lvl.cleared:
        next_idx = state["idx"] + 1
        if next_idx < len(LEVELS):
            show_banner("Level Clear!")
            build_level(next_idx)
        else:
            show_banner(f"All {len(LEVELS)} Levels Clear!", seconds=5.0)


app.run()
