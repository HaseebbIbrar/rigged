"""
main3d.py -- Rigged 3D: the real, playable entry point.

Launches a real Ursina window (not offscreen) and runs the full 20-level
sequence using the exact same proven pixel-space gameplay logic as the
2D game (see game3d/play3d.py for how that's wired up). This module only
adds: a real app loop, a chase camera that follows the player, a small
HUD, level-to-level progression, and keyboard shortcuts (R to restart
the level instantly, Esc to quit) -- all pure presentation, no gameplay
math.

Controls: Left/Right or A/D to move, Space/W/Up to jump, R to restart,
Esc to quit.
"""
import sys
sys.path.insert(0, '.')

from ursina import Ursina, Entity, Text, camera, destroy, held_keys, time as ursina_time, window, color, Vec3, application

from game.levels import LEVELS
from game3d.play3d import Level3D
from core3d.conv import world_x, world_y

app = Ursina(title="Rigged 3D", borderless=False, development_mode=False)
window.fps_counter.enabled = False
window.exit_button.visible = False

state = {
    "idx": 0,
    "lvl": None,
    "cam_x": 0.0,
    "restart_edge": True,
    "msg": None,
}


def build_level(idx):
    if state["lvl"] is not None:
        state["lvl"].destroy()
    lvl = Level3D(LEVELS[idx], idx + 1, len(LEVELS))
    state["lvl"] = lvl
    state["idx"] = idx
    state["cam_x"] = world_x(lvl.data["start"][0])
    camera.position = (state["cam_x"] + 6, 9, -16)
    camera.look_at(Vec3(state["cam_x"] + 6, 1.6, 0))
    camera.fov = 60
    title_text.text = f"Level {idx + 1}/{len(LEVELS)} -- {lvl.data['name']}"
    hint_text.text = lvl.data.get("hint", "")
    deaths_text.text = ""


# ---- HUD (screen-space, parented to camera.ui so it doesn't move with the world) ----
title_text = Text(parent=camera.ui, text="", position=(-0.85, 0.46), scale=1.4,
                   color=color.rgb32(40, 40, 46), background=False)
hint_text = Text(parent=camera.ui, text="", position=(-0.85, 0.40), scale=0.9,
                  color=color.rgb32(90, 90, 98), background=False)
deaths_text = Text(parent=camera.ui, text="", position=(-0.85, 0.34), scale=0.9,
                    color=color.rgb32(150, 70, 60), background=False)
footer_text = Text(parent=camera.ui, text="R: restart level     Esc: quit",
                    position=(-0.85, -0.47), scale=0.7, color=color.rgb32(120, 120, 128), background=False)
banner_text = Text(parent=camera.ui, text="", position=(0, 0.1), origin=(0, 0), scale=2.2,
                    color=color.rgb32(70, 170, 110), background=True)
banner_text.enabled = False


def show_banner(msg, seconds=1.1):
    from ursina import invoke
    banner_text.text = msg
    banner_text.enabled = True
    invoke(setattr, banner_text, "enabled", False, delay=seconds)


build_level(0)


def update():
    lvl = state["lvl"]
    if lvl is None:
        return

    # R to restart the current level instantly (edge-triggered, same feel
    # as the 2D game's "R to restart -- dying costs nothing" philosophy).
    want_restart = held_keys['r']
    if want_restart and state["restart_edge"]:
        build_level(state["idx"])
        state["restart_edge"] = False
        return
    state["restart_edge"] = not want_restart

    if held_keys['escape']:
        application.quit()
        return

    deaths_before = lvl.total_deaths
    lvl.update(ursina_time.dt)
    if lvl.total_deaths != deaths_before:
        deaths_text.text = f"Deaths this level: {lvl.total_deaths}"

    # chase camera: follow the player's x smoothly, keep the tuned
    # framing (height/back-distance/fov) that was verified to read well
    # across every mechanic type.
    target_x = world_x(lvl.player.rect.centerx)
    state["cam_x"] += (target_x - state["cam_x"]) * min(1.0, ursina_time.dt * 4.0)
    cx = state["cam_x"] + 6
    camera.position = (cx, 9, -16)
    camera.look_at(Vec3(cx, 1.6, 0))

    if lvl.cleared:
        next_idx = state["idx"] + 1
        if next_idx < len(LEVELS):
            show_banner("Level Clear!")
            build_level(next_idx)
        else:
            show_banner("All 20 Levels Clear!", seconds=5.0)


app.run()
