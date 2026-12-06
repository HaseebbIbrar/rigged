"""
game/play.py
The live gameplay loop for a single Rigged level. One call to
play_level() runs exactly one level to completion: it returns the moment
the player either reaches the goal ("cleared") or quits from the pause
menu ("quit"), along with how many times they died and how long it
took. Sequencing across levels, the between-level "Level Clear!" screen,
and the title/finale screens all live in main.py -- this module only
knows how to run one level.

Visual style: a flat, minimal look -- a single solid "room" color behind
everything, darker solid platforms, a plain silhouette player, a plain
light door, and chrome limited to two small top-left icon buttons
(pause / restart) plus a per-chapter row of progress dots. No header,
footer, or on-screen stat text, in keeping with that minimal style.
All of it (icons, dots, palette) is built from scratch here -- original
glyphs and colors, not traced from any reference or commercial game.

Shared with the rest of Rigged's toolkit: core/platformer.py (AABB
physics), core/juice.py (screen shake, popups, pop/squash easing,
pulse rings), core/particles.py (bursts).

Trick primitives this module understands (see game/levels.py for the
full list and what each one means): platforms, collapsing, spike_triggers,
reverse_zone, invisible_platforms, decoy_spikes, ceiling_drop, goal/
goal_alt, plus three added for the level-11-to-20 expansion:

  saws          - static circular hazards, lethal on touch, forever
  saw_patrols   - a saw that oscillates along one axis on a steady
                  back-and-forth timer (a triangle wave, not physics-
                  simulated, so its position is always exactly
                  predictable from elapsed time)
  blink_platforms - a platform that is only solid during its "on" phase
                     of an on/off timer, with a brief color warning
                     just before it turns off

Two more, added for the chapter-3 (levels 27-40) expansion:

  shuttle_platforms - a SOLID platform that rides back and forth (or up
                       and down) on the same triangle-wave timer as
                       saw_patrols -- walkable, not lethal. Its current
                       rect is computed purely from elapsed time (via
                       _shuttle_rect, same math as _patrol_rect) and fed
                       into _solids() every frame, so collision "just
                       works" through the existing AABB resolver -- no
                       new physics code needed, only a new entry in the
                       solids list. It is NOT a conveyor: standing still
                       on one does not carry you along with it (nothing
                       transfers the platform's own velocity to the
                       player), so every level built around one is
                       designed as a brief "land on it, then jump off"
                       crossing, not a "stand still and ride it" one --
                       verified, like every other timed hazard here, by
                       simulation against the real collision code rather
                       than assumed.
  wind_zones        - a rect that pushes the player sideways with a
                       constant extra px/s of horizontal velocity, but
                       ONLY while airborne (not while grounded) -- so it
                       never fights normal walking on solid ground, only
                       bends the arc of a jump passing through it. This
                       creates a new kind of timing puzzle layered on
                       top of the existing fixed-impulse jump: the same
                       jump that clears a gap in still air can fall
                       short against a headwind, or overshoot with a
                       tailwind, so the player has to account for the
                       zone's push before committing to the jump.

A level can also carry an optional "theme": (bg_color, floor_color)
pair used in place of the default palette, purely cosmetic.
"""
import math
import pygame
from core.platformer import move_and_collide, GRAVITY, MAX_FALL
from core.juice import ScreenShake, PopupManager, draw_pulse_ring
from core.particles import ParticleBurst
from core.transform import lerp_color
from core.hud import WIDTH, HEIGHT

MOVE_SPEED = 320.0
JUMP_VEL = -680.0
COYOTE_TIME = 0.1
PLAYER_W, PLAYER_H = 26, 42

# ---- flat, minimal default palette (levels 11-20 may override bg/floor
# via their own "theme") ----
BG_COLOR = (253, 142, 87)
FLOOR_COLOR = (217, 91, 43)
FLOOR_WARN = (205, 70, 60)
SPIKE_COLOR = (205, 55, 50)
DECOY_SPIKE_COLOR = (150, 110, 108)
DOOR_COLOR = (200, 200, 200)
REVERSE_TINT = (150, 110, 220, 90)
PLAYER_COLOR = (0, 0, 0)
INVISIBLE_FILL_ALPHA = 34
CEILING_COLOR = (70, 75, 95)
SAW_BODY_COLOR = (40, 40, 46)
SAW_RIM_COLOR = (205, 55, 50)
BLINK_WARN_COLOR = (205, 70, 60)
GOAL_RING_COLOR = (252, 249, 101)
WIND_TINT = (120, 200, 230, 80)
WIND_LABEL_COLOR = (255, 255, 255)

# ---- chrome: two small icon buttons (top-left) + a per-chapter
# progress-dot row (top-center). A constant dark maroon so they read
# clearly over any of the 40 per-level palettes. ----
CHAPTER_SIZE = 5
BUTTON_COLOR = (109, 17, 2)
BUTTON_SHADOW = (44, 7, 1)
ICON_CREAM = (252, 249, 101)
DOT_FILLED = (20, 14, 10)
DOT_EMPTY_BORDER = (20, 14, 10)

PAUSE_BAR_W, PAUSE_BAR_H, PAUSE_GAP = 16, 48, 10
PAUSE_X, PAUSE_Y = 20, 20
PAUSE_HIT_RECT = pygame.Rect(PAUSE_X - 6, PAUSE_Y - 6,
                              PAUSE_BAR_W * 2 + PAUSE_GAP + 12, PAUSE_BAR_H + 12)

RESTART_SIZE = 58
RESTART_X = PAUSE_X + PAUSE_BAR_W * 2 + PAUSE_GAP + 20
RESTART_Y = 14
RESTART_RECT = pygame.Rect(RESTART_X, RESTART_Y, RESTART_SIZE, RESTART_SIZE)

DOT_SIZE, DOT_GAP = 22, 8
_DOTS_W = CHAPTER_SIZE * DOT_SIZE + (CHAPTER_SIZE - 1) * DOT_GAP
DOTS_X = WIDTH // 2 - _DOTS_W // 2
DOTS_Y = 24

COLLAPSE_DELAY = 0.7
SPIKE_RISE_DELAY = 0.4
CEILING_TOP_Y = 20
BLINK_WARN_WINDOW = 0.35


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
    saws = []
    for s in data.get("saws", []):
        cx, cy = s["center"]
        r = s["radius"]
        saws.append({"center": (cx, cy), "radius": r,
                     "rect": pygame.Rect(int(cx - r), int(cy - r), int(r * 2), int(r * 2))})
    saw_patrols = [dict(sp) for sp in data.get("saw_patrols", [])]
    blink = [
        {"rect": pygame.Rect(b["rect"]), "on_duration": b.get("on_duration", 1.2),
         "off_duration": b.get("off_duration", 0.9), "phase": b.get("phase", 0.0)}
        for b in data.get("blink_platforms", [])
    ]
    shuttle = [
        {"rect": pygame.Rect(sh["rect"]), "axis": sh.get("axis", "x"),
         "range": sh["range"], "speed": sh["speed"], "phase": sh.get("phase", 0.0)}
        for sh in data.get("shuttle_platforms", [])
    ]
    wind_zones = [
        {"rect": pygame.Rect(w["rect"]), "force": w["force"]}
        for w in data.get("wind_zones", [])
    ]
    return {
        "data": data,
        "name": data["name"],
        "hint": data.get("hint", ""),
        "start": data["start"],
        "theme": data.get("theme"),
        "static": [pygame.Rect(r) for r in data.get("platforms", [])],
        "invisible": [pygame.Rect(r) for r in data.get("invisible_platforms", [])],
        "illusory": [pygame.Rect(r) for r in data.get("illusory_gaps", [])],
        "decoy_spikes": [pygame.Rect(r) for r in data.get("decoy_spikes", [])],
        "saws": saws,
        "saw_patrols": saw_patrols,
        "blink": blink,
        "shuttle": shuttle,
        "wind_zones": wind_zones,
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


def _triangle_offset(elapsed, amplitude, speed, phase=0.0):
    """Position along a symmetric back-and-forth path of total amplitude
    `amplitude` (i.e. swings between -amplitude and +amplitude around a
    center), moving at a constant `speed` px/s. Pure function of elapsed
    time, so a patrol hazard's position is always exactly predictable --
    there is no physics simulation to desync it."""
    if speed <= 0 or amplitude <= 0:
        return 0.0
    cycle = 4.0 * amplitude
    d = ((elapsed + phase) * speed) % cycle
    if d < amplitude:
        return d
    elif d < 2 * amplitude:
        return 2 * amplitude - d
    elif d < 3 * amplitude:
        return -(d - 2 * amplitude)
    else:
        return -(4 * amplitude - d)


def _patrol_rect(entry, elapsed):
    r = entry["radius"]
    cx, cy = entry["center"]
    offset = _triangle_offset(elapsed, entry["range"], entry["speed"], entry.get("phase", 0.0))
    if entry.get("axis", "x") == "x":
        cx += offset
    else:
        cy += offset
    return pygame.Rect(int(cx - r), int(cy - r), int(r * 2), int(r * 2)), (cx, cy)


def _shuttle_rect(entry, elapsed):
    """Current on-screen rect of a shuttle platform -- same triangle-wave
    math as _patrol_rect, just applied to a solid walkable rect instead
    of a lethal circle, and offsetting the rect's x or y rather than a
    circle's center. Pure function of elapsed time, so (like every other
    timed hazard here) its position at any instant is exactly predictable
    -- which is what the fairness simulation relies on."""
    base = entry["rect"]
    offset = _triangle_offset(elapsed, entry["range"], entry["speed"], entry.get("phase", 0.0))
    r = base.copy()
    if entry.get("axis", "x") == "x":
        r.x = base.x + int(round(offset))
    else:
        r.y = base.y + int(round(offset))
    return r


def _blink_phase_t(entry, elapsed):
    period = entry["on_duration"] + entry["off_duration"]
    return (elapsed + entry["phase"]) % period


def _blink_on(entry, elapsed):
    return _blink_phase_t(entry, elapsed) < entry["on_duration"]


def _blink_warn(entry, elapsed):
    t = _blink_phase_t(entry, elapsed)
    return entry["on_duration"] - BLINK_WARN_WINDOW <= t < entry["on_duration"]


def _solids(level, elapsed=0.0):
    # decoy_spikes are NOT solid -- like every other hazard here (saws,
    # risen spike_triggers), touching one kills instead of blocking, so
    # there's nothing to collide-resolve against. They're visually
    # identical to a fully-risen spike_trigger and always lethal from the
    # moment the level starts (no telegraph needed -- you can see them).
    solids = list(level["static"]) + list(level["invisible"]) + list(level["illusory"])
    for c in level["collapsing"]:
        if c["state"] != "gone":
            solids.append(c["rect"])
    for b in level["blink"]:
        if _blink_on(b, elapsed):
            solids.append(b["rect"])
    for sh in level["shuttle"]:
        solids.append(_shuttle_rect(sh, elapsed))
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


def _draw_saw(canvas, center, radius, elapsed):
    cx, cy = int(center[0]), int(center[1])
    pygame.draw.circle(canvas, SAW_BODY_COLOR, (cx, cy), radius)
    pygame.draw.circle(canvas, SAW_RIM_COLOR, (cx, cy), radius, width=4)
    spin = elapsed * 6.0
    for i in range(6):
        ang = spin + i * (math.pi / 3)
        x1 = cx + math.cos(ang) * (radius - 6)
        y1 = cy + math.sin(ang) * (radius - 6)
        x2 = cx + math.cos(ang) * (radius + 3)
        y2 = cy + math.sin(ang) * (radius + 3)
        pygame.draw.line(canvas, SAW_RIM_COLOR, (x1, y1), (x2, y2), 3)


# ---------------- flat minimal chrome: icon buttons + progress dots ----------------

def _draw_restart_icon(canvas, center, radius, color, width=4):
    """A clockwise refresh arrow: a ~290-degree ring with a small
    triangular arrowhead at its leading end."""
    cx, cy = center
    rect = pygame.Rect(cx - radius, cy - radius, radius * 2, radius * 2)
    start_deg, end_deg = -55, 235
    pygame.draw.arc(canvas, color, rect, math.radians(start_deg), math.radians(end_deg), width)
    tip_ang = math.radians(start_deg)
    tip = (cx + radius * math.cos(tip_ang), cy - radius * math.sin(tip_ang))
    a_ang = tip_ang - math.radians(34)
    b_ang = tip_ang + math.radians(28)
    a = (cx + (radius + 7) * math.cos(a_ang), cy - (radius + 7) * math.sin(a_ang))
    b = (cx + (radius - 7) * math.cos(b_ang), cy - (radius - 7) * math.sin(b_ang))
    pygame.draw.polygon(canvas, color, [tip, a, b])


def _draw_pause_icon(canvas, hover):
    for i in range(2):
        x = PAUSE_X + i * (PAUSE_BAR_W + PAUSE_GAP)
        bar = pygame.Rect(x, PAUSE_Y, PAUSE_BAR_W, PAUSE_BAR_H)
        shadow = pygame.Rect(x + 3, PAUSE_Y + 4, PAUSE_BAR_W, PAUSE_BAR_H)
        pygame.draw.rect(canvas, BUTTON_SHADOW, shadow, border_radius=4)
        color = (150, 40, 20) if hover else BUTTON_COLOR
        pygame.draw.rect(canvas, color, bar, border_radius=4)


def _draw_restart_button(canvas, hover):
    shadow = RESTART_RECT.move(3, 4)
    pygame.draw.rect(canvas, BUTTON_SHADOW, shadow, border_radius=12)
    color = (150, 40, 20) if hover else BUTTON_COLOR
    pygame.draw.rect(canvas, color, RESTART_RECT, border_radius=12)
    _draw_restart_icon(canvas, RESTART_RECT.center, RESTART_SIZE // 2 - 14, ICON_CREAM, width=4)


def _draw_dots(canvas, level_number):
    pos = (level_number - 1) % CHAPTER_SIZE
    for i in range(CHAPTER_SIZE):
        x = DOTS_X + i * (DOT_SIZE + DOT_GAP)
        r = pygame.Rect(x, DOTS_Y, DOT_SIZE, DOT_SIZE)
        if i <= pos:
            pygame.draw.rect(canvas, DOT_FILLED, r, border_radius=3)
        else:
            pygame.draw.rect(canvas, DOT_EMPTY_BORDER, r, width=3, border_radius=3)


def _draw_banner(canvas, font, text, alpha):
    if not text or alpha <= 0:
        return
    surf = font.render(text, True, (250, 245, 235))
    pad_x, pad_y = 18, 10
    panel = pygame.Surface((surf.get_width() + pad_x * 2, surf.get_height() + pad_y * 2), pygame.SRCALPHA)
    panel.fill((20, 14, 10, int(190 * alpha)))
    panel.blit(surf, (pad_x, pad_y))
    canvas.blit(panel, (WIDTH // 2 - panel.get_width() // 2, 100))


def _draw_pause_overlay(canvas, font_title, font, hovered):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((30, 16, 8, 195))
    canvas.blit(overlay, (0, 0))

    title_surf = font_title.render("Paused", True, (250, 245, 235))
    canvas.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, HEIGHT // 2 - 150))

    hint = font.render("Arrows/A-D move  |  Space/W/Up jump  |  R restart", True, (240, 222, 205))
    canvas.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT // 2 - 96))

    labels = ["Resume", "Restart Level", "Quit"]
    btn_w, btn_h, gap = 220, 54, 16
    by = HEIGHT // 2 - 40
    rects = []
    for label in labels:
        r = pygame.Rect(0, 0, btn_w, btn_h)
        r.center = (WIDTH // 2, by)
        is_hot = hovered == label
        shadow = r.move(3, 4)
        pygame.draw.rect(canvas, BUTTON_SHADOW, shadow, border_radius=10)
        pygame.draw.rect(canvas, (150, 40, 20) if is_hot else BUTTON_COLOR, r, border_radius=10)
        label_surf = font.render(label, True, (250, 245, 235))
        canvas.blit(label_surf, label_surf.get_rect(center=r.center))
        rects.append((label, r))
        by += btn_h + gap
    return rects


def play_level(screen, clock, level_data, level_number, total_levels):
    """Run one level until the player clears it or quits from the pause
    menu. Returns {"outcome": "cleared" | "quit", "deaths": int, "time": float}."""
    font_title = pygame.font.SysFont("arial", 30, bold=True)
    font = pygame.font.SysFont("arial", 18)
    font_banner = pygame.font.SysFont("arial", 17)

    shake = ScreenShake()
    popups = PopupManager()
    burst = ParticleBurst()
    canvas = pygame.Surface((WIDTH, HEIGHT))

    level = _make_level(level_data)
    player = Player(level["start"])
    elapsed = 0.0
    total_deaths = 0
    paused = False
    banner_text = ""
    banner_timer = 0.0
    banner_duration = 1.0
    hovered_btn = None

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

    def show_banner(text, seconds=3.0):
        nonlocal banner_text, banner_timer, banner_duration
        banner_text = text
        banner_timer = seconds
        banner_duration = seconds

    if level["hint"]:
        show_banner(level["hint"], 3.2)

    while True:
        dt = min(clock.tick(60) / 1000.0, 0.033)
        mouse_pos = pygame.mouse.get_pos()
        jump_queued = False
        want_restart = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                jump_queued = True
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                want_restart = True
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                paused = not paused
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if PAUSE_HIT_RECT.collidepoint(mouse_pos):
                    paused = not paused
                elif RESTART_RECT.collidepoint(mouse_pos):
                    want_restart = True
                elif paused and hovered_btn:
                    if hovered_btn == "Resume":
                        paused = False
                    elif hovered_btn == "Restart Level":
                        want_restart = True
                        paused = False
                    elif hovered_btn == "Quit":
                        return {"outcome": "quit", "deaths": level["deaths"], "time": elapsed}

        # R always restarts instantly, even while paused -- dying/restarting
        # costs nothing, by design.
        if want_restart:
            reset_level()
            paused = False

        if not paused:
            elapsed += dt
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
            # Wind only bends an airborne jump's arc -- it never fights
            # normal walking on solid ground, so it can't make a level
            # un-standable, only change how far a jump through it carries.
            if not player.grounded:
                for wz in level["wind_zones"]:
                    if wz["rect"].collidepoint(player.rect.center):
                        player.vx += wz["force"]

            if jump_queued and (player.grounded or player.coyote > 0):
                player.vy = JUMP_VEL
                player.grounded = False
                player.coyote = 0.0

            player.vy = min(player.vy + GRAVITY * dt, MAX_FALL)
            new_rect, grounded, _, _ = move_and_collide(player.rect, player.vx, player.vy, dt, _solids(level, elapsed))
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
            for r in level["decoy_spikes"]:
                if player.rect.colliderect(r):
                    died_this_frame = True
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

            for s in level["saws"]:
                if player.rect.colliderect(s["rect"]):
                    died_this_frame = True

            for sp in level["saw_patrols"]:
                rect, _ = _patrol_rect(sp, elapsed)
                if player.rect.colliderect(rect):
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
            if banner_timer > 0:
                banner_timer -= dt

        theme = level.get("theme")
        bg_color = theme[0] if theme else BG_COLOR
        floor_color = theme[1] if theme else FLOOR_COLOR

        canvas.fill(bg_color)

        for r in level["static"]:
            pygame.draw.rect(canvas, floor_color, r, border_radius=4)
        for c in level["collapsing"]:
            if c["state"] == "gone":
                continue
            color = floor_color if c["state"] == "idle" else lerp_color(floor_color, FLOOR_WARN, min(1.0, c["timer"] / COLLAPSE_DELAY))
            pygame.draw.rect(canvas, color, c["rect"], border_radius=4)

        for r in level["invisible"]:
            hint_surf = pygame.Surface(r.size, pygame.SRCALPHA)
            hint_surf.fill((*floor_color, INVISIBLE_FILL_ALPHA))
            canvas.blit(hint_surf, r.topleft)
            pygame.draw.rect(canvas, floor_color, r, width=1)

        for r in level["illusory"]:
            pygame.draw.rect(canvas, (200, 200, 195), r, width=1)
            for x in range(r.left + 6, r.right, 14):
                pygame.draw.line(canvas, (205, 205, 200), (x, r.top), (x + 6, r.top), 2)

        for b in level["blink"]:
            on = _blink_on(b, elapsed)
            if on:
                color = lerp_color(floor_color, BLINK_WARN_COLOR, 0.6) if _blink_warn(b, elapsed) else floor_color
                pygame.draw.rect(canvas, color, b["rect"], border_radius=4)
            else:
                outline = pygame.Surface(b["rect"].size, pygame.SRCALPHA)
                pygame.draw.rect(outline, (*floor_color, 70), outline.get_rect(), width=2, border_radius=4)
                canvas.blit(outline, b["rect"].topleft)

        # Shuttle platforms draw as a lighter tint of the floor color (a
        # fixed ground platform never changes color, so this is the one
        # visual cue that this one moves) at its current, time-computed
        # position.
        shuttle_color = lerp_color(floor_color, (255, 255, 255), 0.35)
        for sh in level["shuttle"]:
            pygame.draw.rect(canvas, shuttle_color, _shuttle_rect(sh, elapsed), border_radius=4)
            pygame.draw.rect(canvas, floor_color, _shuttle_rect(sh, elapsed), width=2, border_radius=4)

        for s in level["saws"]:
            _draw_saw(canvas, s["center"], s["radius"], elapsed)

        for sp in level["saw_patrols"]:
            _, center = _patrol_rect(sp, elapsed)
            _draw_saw(canvas, center, sp["radius"], elapsed)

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

        for wz in level["wind_zones"]:
            r = wz["rect"]
            overlay = pygame.Surface(r.size, pygame.SRCALPHA)
            overlay.fill(WIND_TINT)
            canvas.blit(overlay, r.topleft)
            arrow = ">>>" if wz["force"] > 0 else "<<<"
            label = font.render(f"WIND {arrow}", True, WIND_LABEL_COLOR)
            canvas.blit(label, label.get_rect(center=r.center))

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
                             GOAL_RING_COLOR)
        pygame.draw.rect(canvas, DOOR_COLOR, current_goal, border_radius=6)

        pygame.draw.rect(canvas, PLAYER_COLOR, player.rect, border_radius=8)
        pygame.draw.circle(canvas, PLAYER_COLOR, (player.rect.centerx, player.rect.top - 6), 10)

        burst.draw(canvas)
        popups.draw(canvas, font)

        pause_hover = PAUSE_HIT_RECT.collidepoint(mouse_pos) and not paused
        restart_hover = RESTART_RECT.collidepoint(mouse_pos) and not paused
        _draw_pause_icon(canvas, pause_hover)
        _draw_restart_button(canvas, restart_hover)
        _draw_dots(canvas, level_number)

        if not paused and banner_timer > 0:
            alpha = min(1.0, banner_timer / min(0.4, banner_duration))
            _draw_banner(canvas, font_banner, banner_text, alpha)

        hovered_btn = None
        if paused:
            btn_rects = _draw_pause_overlay(canvas, font_title, font, hovered_btn)
            for label, r in btn_rects:
                if r.collidepoint(mouse_pos):
                    hovered_btn = label
            if hovered_btn:
                _draw_pause_overlay(canvas, font_title, font, hovered_btn)

        screen.fill((0, 0, 0))
        screen.blit(canvas, shake.offset())
        pygame.display.flip()
