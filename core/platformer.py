"""
core/platformer.py
Minimal AABB platformer physics shared by the "Rigged" trick-level
mode: axis-separated move + collision resolution against a list of solid
rects. Kept intentionally simple (no slopes, no tunnelling guard beyond
reasonable speeds) since every Rigged level is a single screen with
generous platform sizes.
"""
GRAVITY = 2200.0
MAX_FALL = 1400.0

# How many pixels a falling rect's bottom edge is allowed to have already
# dipped below a platform's top surface before arriving at it horizontally,
# and still be treated as "landing on it" rather than "hitting its side".
# Without this, crossing even a small flat gap between two same-height
# platforms reliably reads as slamming into a wall: gravity has already
# pulled the rect's bottom a few pixels past the target's top by the time
# it's travelled far enough sideways to reach it, since the X pass below
# runs before this frame's Y pass has a chance to catch the landing.
STEP_TOLERANCE = 18.0


def move_and_collide(rect, vx, vy, dt, solids):
    """Move `rect` by (vx, vy) over `dt`, resolving collisions against each
    rect in `solids` one axis at a time. Returns
    (new_rect, grounded, hit_ceiling, hit_wall)."""
    rect = rect.copy()
    grounded = False
    hit_ceiling = False
    hit_wall = False

    rect.x += int(round(vx * dt))
    for s in solids:
        if rect.colliderect(s):
            if vy > 0 and rect.top < s.top and 0 <= (rect.bottom - s.top) <= STEP_TOLERANCE:
                # Shallow top-graze while falling -- let the Y pass land it.
                continue
            if vx > 0:
                rect.right = s.left
                hit_wall = True
            elif vx < 0:
                rect.left = s.right
                hit_wall = True

    rect.y += int(round(vy * dt))
    for s in solids:
        if rect.colliderect(s):
            if vy > 0:
                rect.bottom = s.top
                grounded = True
            elif vy < 0:
                rect.top = s.bottom
                hit_ceiling = True

    return rect, grounded, hit_ceiling, hit_wall
