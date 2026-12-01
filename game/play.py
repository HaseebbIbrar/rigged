"""
game/play.py
The live gameplay loop for a single Rigged level. One call to
play_level() runs exactly one level to completion: it returns the moment
the player either reaches the goal ("cleared") or backs out to the title
screen ("quit"), along with how many times they died and how long it
took. Sequencing across levels, the between-level "Level Clear!" screen,
and the title/finale screens all live in main.py -- this module only
knows how to run one level.

Shared with the rest of Rigged's toolkit: core/platformer.py (AABB
physics), core/juice.py (screen shake, popups, pop/squash easing,
pulse rings), core/particles.py (bursts), core/hud.py (header/footer/
overlay chrome).
"""
import pygame
from core.platformer import move_and_collide, GRAVITY, MAX_FALL
from core.juice import ScreenShake, PopupManager, draw_pulse_ring
from core.particles import ParticleBurst
from core.transform import lerp_color
from core.hud import draw_header, draw_footer, draw_overlay_panel, back_clicked, WIDTH, HEIGHT, HEADER_H

MOVE_SPEED = 320.0
JUMP_VEL = -680.0
COYOTE_TIME = 0.1
PLAYER_W, PLAYER_H = 26, 42

BG_COLOR = (248, 246, 240)
FLOOR_COLOR = (45, 45, 52)
FLOOR_WARN = (205, 70, 60)
SPIKE_COLOR = (205, 55, 50)
DECOY_SPIKE_COLOR = (150, 110, 108)
DOOR_COLOR = (70, 170, 110)
REVERSE_TINT = (150, 110, 220, 90)
PLAYER_COLOR = (25, 25, 30)
INVISIBLE_FILL_ALPHA = 34
CEILING_COLOR = (70, 75, 95)

COLLAPSE_DELAY = 0.7
SPIKE_RISE_DELAY = 0.4
CEILING_TOP_Y = HEADER_H + 6


class Player:
    def __init__(self, pos):
        self.rect = pygame.Rect(int(pos[0]), int(pos[1]), PLAYER_W, PLAYER_H)
        self.vx = 0.0
        self.vy = 0.0
        self.grounded = False
        self.coyote = 0.0
        self.facing = 1

    def reset(self, pos):
        self.rect.topleft = (int(pos[0]), int(pos[1]))
        self.vx = 0.0
        self.vy = 0.0
        self.grounded = False
        self.coyote = 0.0


def _make_level(data):
    has_fake_door = "goal_alt" in data
    ceiling_cfg = data.get("ceiling_drop")
    ceiling_state = None
    if ceiling_cfg:
        ceiling_state = {"state": "idle", "timer": 0.0}
    return {
        "data": data,
        "name": data["name"],
        "hint": data.get("hint", ""),
        "start": data["start"],
        "static": [pygame.Rect(r) for r in data.get("platforms", [])],
        "invisible": [pygame.Rect(r) for r in data.get("invisible_platforms", [])],
        "illusory": [pygame.Rect(r) for r in data.get("illusory_gaps", [])],
        "decoy_spikes": [pygame.Rect(r) for r in data.get("decoy_spikes", [])],
        "goal": pygame.Rect(data["goal"]),
        "goal_alt": pygame.Rect(data["goal_alt"]) if has_fake_door else None,
        "goal_revealed": not has_fake_door,
        "goal_trigger_dist": data.get("goal_trigger_dist", 90),
        "collapsing": [{"rect": pygame.Rect(c), "state": "idle", "timer": 0.0}
                        for c in data.get("collapsing", [])],
        "spike_triggers": [
            {"zone": pygame.Rect(t["zone"]), "spike": pygame.Rect(t["spike"]),
             "state": "idle", "timer": 0.0, "delay": t.get("delay", SPIKE_RISE_DELAY)}
            for t in data.get("spike_triggers", [])
        ],
        "reverse_zone": pygame.Rect(data["reverse_zone"]) if data.get("reverse_zone") else None,
        "ceiling_cfg": ceiling_cfg,
        "ceiling": ceiling_state,
        "deaths": 0,
    }


def _solids(level):
    solids = list(level["static"]) + list(level["invisible"]) + list(level["illusory"])
    for c in level["collapsing"]:
        if c["state"] != "gone":
            solids.append(c["rect"])
    return solids


def _current_goal(level):
    return level["goal"] if not level["goal_alt"] or level["goal_revealed"] else level["goal_alt"]


def _ceiling_rect(level):
    """Current on-screen rect of the ceiling-drop hazard, or None if idle
    with zero height. `lethal` says whether touching it right now kills."""
    cfg, st = level["ceiling_cfg"], level["ceiling"]
    if not cfg or st["state"] == "idle":
        return None, False
    full_h = (610 - CEILING_TOP_Y)
    if st["state"] == "dropping":
        progress = min(1.0, st["timer"] / cfg["drop_duration"])
        h = full_h * progress
        lethal = progress >= cfg["lethal_from"]
    elif st["state"] == "held":
        progress = 1.0
        h = full_h
        lethal = True
    else:  # retracting
        progress = 1.0 - min(1.0, st["timer"] / cfg["retract_duration"])
        h = full_h * progress
        lethal = progress >= cfg["lethal_from"]
    if h <= 0:
        return None, False
    rect = pygame.Rect(cfg["block_x"], CEILING_TOP_Y, cfg["block_w"], int(h))
    return rect, lethal


def play_level(screen, clock, level_data, level_number, total_levels):
    """Run one level until the player clears it or backs out. Returns
    {"outcome": "cleared" | "quit", "deaths": int, "time": float}."""
    font_title = pygame.font.SysFont("arial", 26, bold=True)
    font = pygame.font.SysFont("arial", 18)
    font_small = pygame.font.SysFont("arial", 15)

    shake = ScreenShake()
    popups = PopupManager()
    burst = ParticleBurst()
    canvas = pygame.Surface((WIDTH, HEIGHT))
    restart_rect = pygame.Rect(WIDTH - 150, 14, 130, 36)

    level = _make_level(level_data)
    player = Player(level["start"])
    elapsed = 0.0
    total_deaths = 0

    def reset_level():
        nonlocal level, player
        deaths = level["deaths"]
        level = _make_level(level_data)
        level["deaths"] = deaths
        player.reset(level["start"])

    def die():
        nonlocal total_deaths
        level["deaths"] += 1
        total_deaths += 1
        shake.trigger(0.45)
        reset_level()

    while True:
        dt = min(clock.tick(60) / 1000.0, 0.033)
        elapsed += dt
        mouse_pos = pygame.mouse.get_pos()
        jump_queued = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                jump_queued = True
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                reset_level()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return {"outcome": "quit", "deaths": level["deaths"], "time": elapsed}
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_clicked(mouse_pos):
                    return {"outcome": "quit", "deaths": level["deaths"], "time": elapsed}
                if restart_rect.collidepoint(mouse_pos):
                    reset_level()

        keys = pygame.key.get_pressed()
        move_dir = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_dir -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_dir += 1
        if level["reverse_zone"] and level["reverse_zone"].collidepoint(player.rect.center):
            move_dir = -move_dir
        if move_dir != 0:
            player.facing = move_dir
        player.vx = move_dir * MOVE_SPEED

        if jump_queued and (player.grounded or player.coyote > 0):
            player.vy = JUMP_VEL
            player.grounded = False
            player.coyote = 0.0

        player.vy = min(player.vy + GRAVITY * dt, MAX_FALL)
        new_rect, grounded, _, _ = move_and_collide(player.rect, player.vx, player.vy, dt, _solids(level))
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

        died_this_frame = False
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
                        died_this_frame = True

        if level["ceiling_cfg"]:
            cfg, st = level["ceiling_cfg"], level["ceiling"]
            if st["state"] == "idle" and cfg["zone"] and pygame.Rect(cfg["zone"]).colliderect(player.rect):
                st["state"] = "dropping"
                st["timer"] = 0.0
            elif st["state"] == "dropping":
                st["timer"] += dt
                if st["timer"] >= cfg["drop_duration"]:
                    st["state"] = "held"
                    st["timer"] = 0.0
            elif st["state"] == "held":
                st["timer"] += dt
                if st["timer"] >= cfg["hold_duration"]:
                    st["state"] = "retracting"
                    st["timer"] = 0.0
            elif st["state"] == "retracting":
                st["timer"] += dt
                if st["timer"] >= cfg["retract_duration"]:
                    st["state"] = "idle"
                    st["timer"] = 0.0
            c_rect, c_lethal = _ceiling_rect(level)
            if c_lethal and c_rect and player.rect.colliderect(c_rect):
                died_this_frame = True

        if not level["goal_revealed"]:
            dist = ((player.rect.centerx - level["goal"].centerx) ** 2 +
                    (player.rect.centery - level["goal"].centery) ** 2) ** 0.5
            if dist <= level["goal_trigger_dist"]:
                level["goal_revealed"] = True
                shake.trigger(0.4)
                popups.spawn(level["goal"].centerx, level["goal"].centery - 20, "Not real!", (230, 100, 90))
                burst.spawn(level["goal"].centerx, level["goal"].centery, (230, 100, 90), count=24)

        if player.rect.top > HEIGHT:
            died_this_frame = True

        if died_this_frame:
            die()
        elif _current_goal(level).colliderect(player.rect):
            return {"outcome": "cleared", "deaths": level["deaths"], "time": elapsed}

        shake.update(dt)
        popups.update(dt)
        burst.update(dt)

        canvas.fill(BG_COLOR)
        draw_header(canvas, font_title, font_small,
                    f"Rigged — Level {level_number}/{total_levels}: {level['name']}", level["hint"])

        pygame.draw.rect(canvas, (90, 110, 170), restart_rect, border_radius=6)
        canvas.blit(font_small.render("Restart (R)", True, (255, 255, 255)),
                    font_small.render("Restart (R)", True, (255, 255, 255)).get_rect(center=restart_rect.center))

        info = f"Deaths this level: {level['deaths']}    Total deaths: {total_deaths}    Time: {elapsed:.0f}s"
        canvas.blit(font.render(info, True, (60, 60, 65)), (16, HEADER_H + 6))

        for r in level["static"]:
            pygame.draw.rect(canvas, FLOOR_COLOR, r, border_radius=4)
        for c in level["collapsing"]:
            if c["state"] == "gone":
                continue
            color = FLOOR_COLOR if c["state"] == "idle" else lerp_color(FLOOR_COLOR, FLOOR_WARN, min(1.0, c["timer"] / COLLAPSE_DELAY))
            pygame.draw.rect(canvas, color, c["rect"], border_radius=4)

        for r in level["invisible"]:
            hint_surf = pygame.Surface(r.size, pygame.SRCALPHA)
            hint_surf.fill((*FLOOR_COLOR, INVISIBLE_FILL_ALPHA))
            canvas.blit(hint_surf, r.topleft)
            pygame.draw.rect(canvas, (*FLOOR_COLOR[:3],), r, width=1)

        for r in level["illusory"]:
            pygame.draw.rect(canvas, (200, 200, 195), r, width=1)
            for x in range(r.left + 6, r.right, 14):
                pygame.draw.line(canvas, (205, 205, 200), (x, r.top), (x + 6, r.top), 2)

        for r in level["decoy_spikes"]:
            n = max(2, r.width // 30)
            seg_w = r.width / n
            for i in range(n):
                x0 = r.x + i * seg_w
                pts = [(x0, r.bottom), (x0 + seg_w / 2, r.top), (x0 + seg_w, r.bottom)]
                pygame.draw.polygon(canvas, DECOY_SPIKE_COLOR, pts)

        if level["reverse_zone"]:
            overlay = pygame.Surface(level["reverse_zone"].size, pygame.SRCALPHA)
            overlay.fill(REVERSE_TINT)
            canvas.blit(overlay, level["reverse_zone"].topleft)
            label = font.render("REVERSED", True, (255, 255, 255))
            canvas.blit(label, label.get_rect(center=level["reverse_zone"].center))

        for t in level["spike_triggers"]:
            if t["state"] in ("rising", "risen"):
                progress = min(1.0, t["timer"] / t["delay"])
                rise_h = max(2, int(t["spike"].height * progress))
                base = t["spike"]
                top_y = base.bottom - rise_h
                n = 3
                seg_w = base.width / n
                for i in range(n):
                    x0 = base.x + i * seg_w
                    pts = [(x0, base.bottom), (x0 + seg_w / 2, top_y), (x0 + seg_w, base.bottom)]
                    pygame.draw.polygon(canvas, SPIKE_COLOR, pts)

        c_rect, c_lethal = _ceiling_rect(level)
        if c_rect:
            color = FLOOR_WARN if c_lethal else CEILING_COLOR
            pygame.draw.rect(canvas, color, (c_rect.x, CEILING_TOP_Y, c_rect.width, c_rect.height))
            pygame.draw.rect(canvas, (20, 20, 25), (c_rect.x, CEILING_TOP_Y, c_rect.width, c_rect.height), width=2)

        current_goal = _current_goal(level)
        if level["goal_revealed"] or level["goal_alt"] is None:
            draw_pulse_ring(canvas, current_goal.center, max(current_goal.width, current_goal.height) * 0.75,
                             (100, 200, 140))
        pygame.draw.rect(canvas, DOOR_COLOR, current_goal, border_radius=6)
        pygame.draw.rect(canvas, (30, 90, 60), current_goal, width=3, border_radius=6)
        pygame.draw.circle(canvas, (255, 255, 255), (current_goal.right - 10, current_goal.centery), 3)

        pygame.draw.rect(canvas, PLAYER_COLOR, player.rect, border_radius=8)
        pygame.draw.circle(canvas, PLAYER_COLOR, (player.rect.centerx, player.rect.top - 6), 10)
        eye_x = player.rect.centerx + (4 if player.facing >= 0 else -4)
        pygame.draw.circle(canvas, (255, 255, 255), (eye_x, player.rect.top - 7), 2)

        burst.draw(canvas)
        popups.draw(canvas, font)
        draw_footer(canvas, font_small, "R to restart instantly -- dying costs nothing but a moment.")

        screen.fill((0, 0, 0))
        screen.blit(canvas, shake.offset())
        pygame.display.flip()
