"""
core/transform.py
Reusable 2D/3D-style transformation helpers used across all three scenarios:
translation (handled by Draggable directly), rotation, and scaling.
"""
import math


def rotate_point(point, center, angle_degrees):
    """Rotate `point` around `center` by `angle_degrees`. Classic 2D rotation matrix:
       x' = x*cos(theta) - y*sin(theta)
       y' = x*sin(theta) + y*cos(theta)
    applied relative to the center of rotation."""
    px, py = point
    cx, cy = center
    theta = math.radians(angle_degrees)
    x, y = px - cx, py - cy
    x_new = x * math.cos(theta) - y * math.sin(theta)
    y_new = x * math.sin(theta) + y * math.cos(theta)
    return (x_new + cx, y_new + cy)


def rotate_polygon(points, center, angle_degrees):
    """Rotate every vertex of a polygon around `center`."""
    return [rotate_point(p, center, angle_degrees) for p in points]


def scale_rect(rect, factor, anchor="center"):
    """Return a new pygame.Rect scaled by `factor`, anchored at its center
    (or another anchor: 'topleft'). Demonstrates the scaling transformation
    x' = x * sx, y' = y * sy applied around a fixed anchor point."""
    new_w = max(1, int(rect.width * factor))
    new_h = max(1, int(rect.height * factor))
    if anchor == "center":
        cx, cy = rect.center
        new_rect = rect.copy()
        new_rect.width = new_w
        new_rect.height = new_h
        new_rect.center = (cx, cy)
        return new_rect
    new_rect = rect.copy()
    new_rect.width = new_w
    new_rect.height = new_h
    return new_rect


def scale_polygon(points, center, factor):
    """Scale every vertex of a polygon toward/away from `center` by `factor`."""
    cx, cy = center
    out = []
    for x, y in points:
        out.append((cx + (x - cx) * factor, cy + (y - cy) * factor))
    return out


def translate_point(point, dx, dy):
    """Translation: x' = x + dx, y' = y + dy."""
    return (point[0] + dx, point[1] + dy)


def lerp(a, b, t):
    """Linear interpolation, used to animate transformations and colour/lighting
    changes smoothly instead of snapping instantly (ties to the 'motion = updating
    coordinates every frame' idea from the labs)."""
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))
