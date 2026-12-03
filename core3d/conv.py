"""
core3d/conv.py
Pixel-space (Rigged's original 2D coordinate system) <-> 3D world-space
conversion. Every physics constant, every level's platform/hazard
coordinates, and the proven fairness math (jump arc, STEP_TOLERANCE,
blink timing, patrol timing) all stay in the original pygame pixel
units -- gameplay logic never changes. This module is ONLY used by the
renderer, to turn a pygame.Rect into a 3D box's world position/size.

Scaling every axis by the same constant preserves timing exactly: a
jump that took 0.4s and covered 190px still takes 0.4s and covers
190/SCALE world units, so nothing about fairness, already verified
level-by-level in the 2D sim, changes -- only the visual size does.
"""
from core.hud import WIDTH, HEIGHT

SCALE = 40.0

# World-space depth (Z) every gameplay object occupies. Z is purely
# cosmetic -- the player never moves in Z, so none of the 20 levels'
# X/Y layouts need to change to go 3D.
DEPTH = 1.6


def world_x(px):
    return px / SCALE


def world_y(py):
    """pygame y grows downward from 0 (top); world y grows upward from 0
    (ground-ish). Flip around the screen height so a bigger pygame y
    (lower on screen) becomes a smaller world y (closer to the ground)."""
    return (HEIGHT - py) / SCALE


def world_z(lane=0.0):
    return lane


def rect_to_box(rect, z=0.0, depth=DEPTH):
    """pygame.Rect (top-left x,y + width,height, y-down) -> a 3D box
    described by its CENTER position and full (w,h,d) size, in world
    units, suitable for Entity(position=..., scale=...)."""
    cx = world_x(rect.centerx)
    cy = world_y(rect.centery)
    w = rect.width / SCALE
    h = rect.height / SCALE
    return (cx, cy, z), (w, h, depth)


def circle_to_sphere(center, radius, z=0.0):
    cx = world_x(center[0])
    cy = world_y(center[1])
    r = radius / SCALE
    return (cx, cy, z), r
