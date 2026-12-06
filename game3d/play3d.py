"""
game3d/play3d.py
3D rendering + per-frame update for a single Rigged level, built on
Ursina. All gameplay logic (physics constants, collision, hazard
state machines, win/lose conditions) is the exact same pixel-space
math already proven fair in the 2D game and its headless simulation --
reused directly from game.play / core.platformer. This module only
adds: building a 3D Entity for every primitive, keeping those entities
in sync with the underlying pixel-space state every frame, and reading
3D-appropriate input.

Chapter-3 (levels 27-40) adds two new primitives, shuttle_platforms and
wind_zones (see game/play.py's module docstring for exactly what each
one does). shuttle_platforms are solid, so they're carried entirely by
the shared _solids()/move_and_collide() path already used for every
other platform -- this module only needs to build one box Entity per
shuttle and re-position it from _shuttle_rect() each frame. wind_zones
have no physical body (nothing to collide with), so this module
duplicates the same "push the player's vx while airborne" line that
game/play.py's play_level() runs, exactly like every other inline
movement rule here (reverse_zone, jump queuing, gravity) that isn't
wired through a shared function.
"""
import math
import pygame
from ursina import Entity, color, Vec3, time, held_keys, Text, camera, destroy, window, lerp
from ursina.models.procedural.cylinder import Cylinder
from ursina.models.procedural.cone import Cone

from core.platformer import move_and_collide, GRAVITY, MAX_FALL
from game.play import (
    _make_level, _solids, _patrol_rect, _blink_on, _blink_warn,
    _ceiling_rect, _current_goal, _triangle_offset, _shuttle_rect,
    MOVE_SPEED, JUMP_VEL, COYOTE_TIME, PLAYER_W, PLAYER_H,
    COLLAPSE_DELAY, SPIKE_RISE_DELAY, CEILING_TOP_Y,
)
from core3d.conv import world_x, world_y, world_z, rect_to_box, circle_to_sphere, SCALE, DEPTH

# ---- palette (defaults; a level's "theme" overrides bg/floor) ----
BG_COLOR = color.rgb32(248, 246, 240)
FLOOR_COLOR = color.rgb32(45, 45, 52)
FLOOR_WARN = color.rgb32(205, 70, 60)
SPIKE_COLOR = color.rgb32(205, 55, 50)
DECOY_SPIKE_COLOR = color.rgb32(150, 110, 108)
DOOR_COLOR = color.rgb32(70, 170, 110)
REVERSE_TINT = color.rgba32(150, 110, 220, 140)
PLAYER_COLOR = color.rgb32(28, 26, 32)
INVISIBLE_COLOR = color.rgba32(45, 45, 52, 90)
CEILING_COLOR = color.rgb32(70, 75, 95)
SAW_BODY_COLOR = color.rgb32(40, 40, 46)
SAW_RIM_COLOR = color.rgb32(205, 55, 50)
BLINK_WARN_COLOR = color.rgb32(205, 70, 60)
WIND_TINT = color.rgba32(120, 200, 230, 130)


def _pyg_color(c):
    if c is None:
        return None
    return color.rgb32(c[0], c[1], c[2])


# Cosmetic-only: the player model is drawn a bit smaller than its actual
# pixel-space hitbox (self.rect, still PLAYER_W x PLAYER_H -- the proven
# 2D physics/collision never changes), so the character reads as smaller
# on screen without touching jump distances or fairness at all. Height
# is handled separately in _sync so the (shrunk) feet still meet the
# floor exactly, rather than floating.
PLAYER_VISUAL_SCALE = 0.78


class Player3D:
    def __init__(self, pos):
        self.rect = pygame.Rect(int(pos[0]), int(pos[1]), PLAYER_W, PLAYER_H)
        self.vx = 0.0
        self.vy = 0.0
        self.grounded = False
        self.coyote = 0.0
        self.facing = 1

        self._visual_h = (PLAYER_H / SCALE) * PLAYER_VISUAL_SCALE
        self.body = Entity(model='cube', color=PLAYER_COLOR,
                            scale=(PLAYER_W / SCALE * PLAYER_VISUAL_SCALE, self._visual_h,
                                   DEPTH * 0.9 * PLAYER_VISUAL_SCALE))
        self.head = Entity(parent=self.body, model='sphere', color=PLAYER_COLOR,
                            scale=(0.5, 0.42, 0.5), position=(0, 0.78, 0))
        self.eye = Entity(parent=self.head, model='sphere', color=color.white,
                           scale=0.18, position=(0.32, 0.08, -0.42))
        self._sync()

    def reset(self, pos):
        self.rect.topleft = (int(pos[0]), int(pos[1]))
        self.vx = 0.0
        self.vy = 0.0
        self.grounded = False
        self.coyote = 0.0
        self._sync()

    def _sync(self):
        cx = world_x(self.rect.centerx)
        # Keep the (visually shrunk) feet flush with the ground: anchor
        # from the real hitbox's bottom edge, not its center, so a
        # smaller model never floats above or sinks into the floor.
        bottom_y = world_y(self.rect.bottom)
        cy = bottom_y + self._visual_h / 2
        self.body.position = (cx, cy, 0)
        self.eye.x = 0.32 * (1 if self.facing >= 0 else -1)

    def destroy(self):
        destroy(self.body)


def _box_entity(rect, z, depth, c, **kwargs):
    pos, size = rect_to_box(rect, z=z, depth=depth)
    return Entity(model='cube', position=pos, scale=size, color=c, **kwargs)


class Level3D:
    """Builds and drives one Rigged level in 3D. Call update(dt) every
    frame; read .outcome ('cleared' | 'dead_once' | None) after each
    update to react to events."""

    def __init__(self, level_data, level_number, total_levels):
        self.data = level_data
        self.level_number = level_number
        self.total_levels = total_levels
        self.level = _make_level(level_data)
        self.player = Player3D(self.level["start"])
        self.elapsed = 0.0
        self.total_deaths = 0
        self.died_this_frame = False
        self.cleared = False
        self.root = Entity()
        self._entities = {"collapsing": [], "blink": [], "saws": [], "patrols": [],
                           "spikes": [], "ceiling": None, "goal": None, "reverse": None,
                           "shuttle": [], "wind": []}
        self._build_scene()

    # ---------------- scene construction ----------------

    def _theme_colors(self):
        theme = self.level.get("theme")
        if theme:
            return _pyg_color(theme[0]), _pyg_color(theme[1])
        return BG_COLOR, FLOOR_COLOR

    def _build_scene(self):
        bg, floor = self._theme_colors()
        self._floor_color = floor
        self._bg_color = bg
        window.color = bg

        ground_w = world_x(1000) - world_x(0)
        self.backdrop = Entity(parent=self.root, model='quad', color=bg,
                                scale=(ground_w * 2.4, 40, 1),
                                position=(ground_w / 2, 4, DEPTH * 2.2),
                                double_sided=True)

        for r in self.level["static"]:
            self._entities.setdefault("static", []).append(
                _box_entity(r, 0.0, DEPTH, floor, parent=self.root))

        for c in self.level["collapsing"]:
            ent = _box_entity(c["rect"], 0.0, DEPTH, floor, parent=self.root)
            self._entities["collapsing"].append((c, ent))

        for r in self.level["invisible"]:
            ent = _box_entity(r, 0.0, DEPTH * 0.94, INVISIBLE_COLOR, parent=self.root)
            self._entities.setdefault("invisible", []).append(ent)

        for r in self.level["illusory"]:
            # Solid ground that LOOKS like a dark pit -- a sunken, dark
            # quad painted right on the walkable surface.
            pos, size = rect_to_box(r, z=-0.02, depth=0.02)
            Entity(parent=self.root, model='cube', position=(pos[0], pos[1] - size[1] * 0.35, pos[2]),
                   scale=(size[0], size[1] * 0.3, DEPTH), color=color.rgb32(35, 32, 40))
            _box_entity(r, 0.0, DEPTH, floor, parent=self.root)

        for r in self.level["decoy_spikes"]:
            # Same flush-with-the-floor authoring as spike_triggers (see
            # note there) -- pull forward so the solid floor cube doesn't
            # bury these. rect_to_box already returns pos[1] as the
            # rect's true vertical CENTER, matching the rect's full
            # world-space span -- a Cone (centered, apex at local +0.5,
            # base at -0.5) dropped at that same y lines its apex up
            # with the rect's top (the floor surface) and its base with
            # the rect's bottom. An extra "- size[1] / 2" here used to
            # shift the whole cone down by another half-height, burying
            # it a full spike-height below the surface -- which is what
            # made these look broken/half-submerged in 3D.
            pos, size = rect_to_box(r)
            n = max(2, r.width // 30)
            cone_z = -(DEPTH / 2 + 0.06)
            for i in range(int(n)):
                sx = world_x(r.left + (i + 0.5) * (r.width / n))
                Entity(parent=self.root, model=Cone(resolution=4), color=DECOY_SPIKE_COLOR,
                       position=(sx, pos[1], cone_z),
                       scale=(size[0] / n * 0.9, size[1], size[0] / n * 0.9))

        for s in self.level["saws"]:
            pos, r = circle_to_sphere(s["center"], s["radius"])
            body = Entity(parent=self.root, model=Cylinder(resolution=12), color=SAW_BODY_COLOR,
                           position=pos, scale=(r * 2, 0.18, r * 2))
            rim = Entity(parent=body, model=Cylinder(resolution=12), color=SAW_RIM_COLOR,
                          scale=(1.0, 1.4, 1.0), wireframe=False)
            self._entities["saws"].append((s, body, rim))

        for sp in self.level["saw_patrols"]:
            r = sp["radius"] / SCALE
            body = Entity(parent=self.root, model=Cylinder(resolution=12), color=SAW_BODY_COLOR,
                           scale=(r * 2, 0.18, r * 2))
            rim = Entity(parent=body, model=Cylinder(resolution=12), color=SAW_RIM_COLOR, scale=(1.0, 1.4, 1.0))
            self._entities["patrols"].append((sp, body, rim))

        for b in self.level["blink"]:
            ent = _box_entity(b["rect"], 0.0, DEPTH, floor, parent=self.root)
            self._entities["blink"].append((b, ent))

        shuttle_color = lerp(floor, color.white, 0.35)
        for sh in self.level["shuttle"]:
            ent = _box_entity(sh["rect"], 0.0, DEPTH, shuttle_color, parent=self.root)
            self._entities["shuttle"].append((sh, ent))

        for wz in self.level["wind_zones"]:
            pos, size = rect_to_box(wz["rect"], z=0.4, depth=0.05)
            ent = Entity(parent=self.root, model='cube', color=WIND_TINT, position=pos, scale=size)
            arrow = ">>>" if wz["force"] > 0 else "<<<"
            Text(parent=ent, text=f"WIND {arrow}", scale=30, origin=(0, 0),
                 position=(0, 0, -0.6), color=color.white, billboard=True)
            self._entities["wind"].append(ent)

        if self.level["reverse_zone"]:
            rz = self.level["reverse_zone"]
            pos, size = rect_to_box(rz, z=0.4, depth=0.05)
            ent = Entity(parent=self.root, model='cube', color=REVERSE_TINT,
                         position=pos, scale=size)
            label = Text(parent=ent, text="REVERSED", scale=40, origin=(0, 0),
                         position=(0, 0, -0.6), color=color.white, billboard=True)
            self._entities["reverse"] = ent

        for t in self.level["spike_triggers"]:
            pos, size = rect_to_box(t["spike"])
            # Spike rects are authored flush with (partly below) the floor
            # surface, matching the 2D paint-order trick where a hazard
            # just "shows through" the ground. A solid floor cube occludes
            # that in 3D, so the spike mesh is pulled just in front of the
            # floor's face (and thinned) -- same y growth, now visible.
            ent = Entity(parent=self.root, model='cube', color=SPIKE_COLOR,
                         position=(pos[0], pos[1] - size[1] / 2, -(DEPTH / 2 + 0.06)),
                         scale=(size[0], 0.02, DEPTH * 0.3),
                         visible=False)
            self._entities["spikes"].append((t, ent))

        if self.level["ceiling_cfg"]:
            cfg = self.level["ceiling_cfg"]
            full_h = (610 - CEILING_TOP_Y) / SCALE
            top_y = world_y(CEILING_TOP_Y)
            ent = Entity(parent=self.root, model='cube', color=CEILING_COLOR,
                         position=(world_x(cfg["block_x"] + cfg["block_w"] / 2), top_y, 0),
                         scale=(cfg["block_w"] / SCALE, 0.001, DEPTH), visible=False)
            self._entities["ceiling"] = (ent, top_y, full_h)

        for key in ("goal", "goal_alt"):
            r = self.level.get(key)
            if r is None:
                continue
            pos, size = rect_to_box(r)
            door = Entity(parent=self.root, model='cube', color=DOOR_COLOR,
                          position=pos, scale=size, visible=(key == "goal"))
            handle = Entity(parent=door, model='sphere', color=color.white, scale=0.12,
                            position=(0.35, 0, -0.55))
            self._entities[key] = door
        self._entities["goal_handle_synced"] = True

    # ---------------- per-frame update ----------------

    def update(self, dt):
        self.died_this_frame = False
        self.elapsed += dt
        level, player = self.level, self.player

        move_dir = 0
        if held_keys['left arrow'] or held_keys['a']:
            move_dir -= 1
        if held_keys['right arrow'] or held_keys['d']:
            move_dir += 1
        if level["reverse_zone"] and level["reverse_zone"].collidepoint(player.rect.center):
            move_dir = -move_dir
        if move_dir != 0:
            player.facing = move_dir
        player.vx = move_dir * MOVE_SPEED
        if not player.grounded:
            for wz in level["wind_zones"]:
                if wz["rect"].collidepoint(player.rect.center):
                    player.vx += wz["force"]

        jump_queued = held_keys['space'] or held_keys['w'] or held_keys['up arrow']
        if jump_queued and (player.grounded or player.coyote > 0) and getattr(self, '_jump_edge', True):
            player.vy = JUMP_VEL
            player.grounded = False
            player.coyote = 0.0
        self._jump_edge = not jump_queued

        player.vy = min(player.vy + GRAVITY * dt, MAX_FALL)
        new_rect, grounded, _, _ = move_and_collide(player.rect, player.vx, player.vy, dt, _solids(level, self.elapsed))
        player.rect = new_rect
        if grounded:
            player.vy = 0.0
            player.coyote = COYOTE_TIME
            player.grounded = True
        else:
            player.grounded = False
            player.coyote = max(0.0, player.coyote - dt)

        for c in level["collapsing"]:
            if c["state"] == "idle" and player.grounded and abs(player.rect.bottom - c["rect"].top) <= 2 \
                    and player.rect.right > c["rect"].left and player.rect.left < c["rect"].right:
                c["state"] = "crumbling"
                c["timer"] = 0.0
            elif c["state"] == "crumbling":
                c["timer"] += dt
                if c["timer"] >= COLLAPSE_DELAY:
                    c["state"] = "gone"

        for r in level["decoy_spikes"]:
            if player.rect.colliderect(r):
                self.died_this_frame = True

        for t in level["spike_triggers"]:
            if t["state"] == "idle" and t["zone"].colliderect(player.rect):
                t["state"] = "rising"
                t["timer"] = 0.0
            elif t["state"] in ("rising", "risen"):
                t["timer"] += dt
                progress = min(1.0, t["timer"] / t["delay"])
                if progress >= 1.0:
                    t["state"] = "risen"
                if progress >= 0.8:
                    rise_h = int(t["spike"].height * min(1.0, progress))
                    hazard = pygame.Rect(t["spike"].x, t["spike"].bottom - rise_h, t["spike"].width, rise_h)
                    if player.rect.colliderect(hazard):
                        self.died_this_frame = True

        if level["ceiling_cfg"]:
            cfg, st = level["ceiling_cfg"], level["ceiling"]
            if st["state"] == "idle" and cfg["zone"] and pygame.Rect(cfg["zone"]).colliderect(player.rect):
                st["state"] = "dropping"; st["timer"] = 0.0
            elif st["state"] == "dropping":
                st["timer"] += dt
                if st["timer"] >= cfg["drop_duration"]:
                    st["state"] = "held"; st["timer"] = 0.0
            elif st["state"] == "held":
                st["timer"] += dt
                if st["timer"] >= cfg["hold_duration"]:
                    st["state"] = "retracting"; st["timer"] = 0.0
            elif st["state"] == "retracting":
                st["timer"] += dt
                if st["timer"] >= cfg["retract_duration"]:
                    st["state"] = "idle"; st["timer"] = 0.0
            c_rect, c_lethal = _ceiling_rect(level)
            if c_lethal and c_rect and player.rect.colliderect(c_rect):
                self.died_this_frame = True

        for s in level["saws"]:
            if player.rect.colliderect(s["rect"]):
                self.died_this_frame = True
        for sp in level["saw_patrols"]:
            rect, _ = _patrol_rect(sp, self.elapsed)
            if player.rect.colliderect(rect):
                self.died_this_frame = True

        if not level["goal_revealed"]:
            dist = ((player.rect.centerx - level["goal"].centerx) ** 2 +
                    (player.rect.centery - level["goal"].centery) ** 2) ** 0.5
            if dist <= level["goal_trigger_dist"]:
                level["goal_revealed"] = True
                if self._entities.get("goal_alt") is not None:
                    self._entities["goal_alt"].visible = True
                if self._entities.get("goal") is not None:
                    self._entities["goal"].visible = False

        if player.rect.top > 700:
            self.died_this_frame = True

        if self.died_this_frame:
            level["deaths"] += 1
            self.total_deaths += 1
            self._die_and_reset()
        elif _current_goal(level).colliderect(player.rect):
            self.cleared = True

        player._sync()
        self._sync_entities()

    def _die_and_reset(self):
        deaths = self.level["deaths"]
        self.level = _make_level(self.data)
        self.level["deaths"] = deaths
        self.player.reset(self.level["start"])
        # collapsing/blink/spike entity *objects* are reused; only their
        # backing state dicts change identity, so re-link them 1:1.
        for i, (_, ent) in enumerate(self._entities["collapsing"]):
            self._entities["collapsing"][i] = (self.level["collapsing"][i], ent)
        for i, (_, ent) in enumerate(self._entities["blink"]):
            self._entities["blink"][i] = (self.level["blink"][i], ent)
        for i, (_, ent) in enumerate(self._entities["spikes"]):
            self._entities["spikes"][i] = (self.level["spike_triggers"][i], ent)
        for i, (_, ent) in enumerate(self._entities["shuttle"]):
            self._entities["shuttle"][i] = (self.level["shuttle"][i], ent)
        if self._entities["ceiling"]:
            ent, top_y, full_h = self._entities["ceiling"]
            self.level["ceiling"] = {"state": "idle", "timer": 0.0}
            ent.visible = False
        if self._entities.get("goal_alt") is not None:
            self._entities["goal_alt"].visible = False
        if self._entities.get("goal") is not None:
            self._entities["goal"].visible = True

    def _sync_entities(self):
        elapsed = self.elapsed
        floor = self._floor_color

        for c, ent in self._entities["collapsing"]:
            if c["state"] == "gone":
                ent.visible = False
            else:
                ent.visible = True
                t = min(1.0, c["timer"] / COLLAPSE_DELAY) if c["state"] == "crumbling" else 0.0
                ent.color = lerp(floor, FLOOR_WARN, t)

        for b, ent in self._entities["blink"]:
            on = _blink_on(b, elapsed)
            ent.visible = on
            if on:
                ent.color = lerp(floor, BLINK_WARN_COLOR, 0.6) if _blink_warn(b, elapsed) else floor

        spin = elapsed * 220  # degrees/sec, purely cosmetic
        for s, body, rim in self._entities["saws"]:
            body.rotation_y = spin

        for sp, body, rim in self._entities["patrols"]:
            rect, cen = _patrol_rect(sp, elapsed)
            body.position = (world_x(cen[0]), world_y(cen[1]), 0)
            body.rotation_y = spin

        for sh, ent in self._entities["shuttle"]:
            rect = _shuttle_rect(sh, elapsed)
            pos, _size = rect_to_box(rect, z=0.0, depth=DEPTH)
            ent.position = pos

        for t, ent in self._entities["spikes"]:
            if t["state"] in ("rising", "risen"):
                progress = min(1.0, t["timer"] / t["delay"])
                h = max(0.02, (t["spike"].height / SCALE) * progress)
                ent.scale_y = h
                ent.y = world_y(t["spike"].bottom) + h / 2
                ent.visible = True
            else:
                ent.visible = False

        if self._entities["ceiling"]:
            ent, top_y, full_h = self._entities["ceiling"]
            c_rect, c_lethal = _ceiling_rect(self.level)
            if c_rect:
                h = c_rect.height / SCALE
                ent.visible = True
                ent.scale_y = h
                ent.y = top_y - h / 2
                ent.color = FLOOR_WARN if c_lethal else CEILING_COLOR
            else:
                ent.visible = False

    def destroy(self):
        destroy(self.root)
        self.player.destroy()
