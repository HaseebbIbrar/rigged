"""
core/juice.py
Lightweight "game feel" helpers shared by every scenario: screen shake,
floating score popups, and the squash/pop easing curves Draggable uses
for pickup/landing animation and idle wobble.
"""
import math
import random
import pygame


def pop_in(t, duration=0.25):
    """Scale multiplier that overshoots slightly then settles to 1.0 --
    used the instant an object is grabbed (classic back-ease-out)."""
    if t >= duration:
        return 1.0
    p = t / duration
    c1 = 1.70158
    c3 = c1 + 1
    eased = 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2
    return max(0.0, eased)


def squash_pulse(t, duration=0.22, depth=0.22):
    """Scale multiplier that dips then recovers to 1.0 -- a satisfying
    'thump' when an object lands in its target."""
    if t >= duration:
        return 1.0
    p = t / duration
    return 1.0 - depth * math.sin(p * math.pi)


class ScreenShake:
    """Trauma-based screen shake: trauma decays over time and the offset
    scales with trauma^2, so small bumps stay subtle and bigger misses
    feel punchier."""
    def __init__(self):
        self.trauma = 0.0

    def trigger(self, amount=0.4):
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt):
        if self.trauma > 0:
            self.trauma = max(0.0, self.trauma - dt * 2.4)

    def offset(self, max_px=10):
        if self.trauma <= 0:
            return (0, 0)
        power = self.trauma * self.trauma
        return (int(random.uniform(-1, 1) * max_px * power),
                int(random.uniform(-1, 1) * max_px * power))


class ScorePopup:
    def __init__(self, x, y, text, color=(255, 225, 120)):
        self.x, self.y = x, y
        self.text = text
        self.color = color
        self.max_life = 0.9
        self.life = self.max_life

    def update(self, dt):
        self.life -= dt
        self.y -= 42 * dt

    def alive(self):
        return self.life > 0

    def draw(self, screen, font):
        t = max(0.0, self.life / self.max_life)
        surf = font.render(self.text, True, self.color)
        surf.set_alpha(int(255 * t))
        screen.blit(surf, (self.x - surf.get_width() / 2, self.y))


class PopupManager:
    def __init__(self):
        self.popups = []

    def spawn(self, x, y, text, color=(255, 225, 120)):
        self.popups.append(ScorePopup(x, y, text, color))

    def update(self, dt):
        for p in self.popups:
            p.update(dt)
        self.popups = [p for p in self.popups if p.alive()]

    def draw(self, screen, font):
        for p in self.popups:
            p.draw(screen, font)


def draw_pulse_ring(screen, center, radius, color, alpha_lo=90, alpha_hi=210, period=900):
    """A slow pulsing ring used to flag something as suspicious/special --
    the game's "this one might be a trick" tell, inspired by trick-platform
    games that telegraph danger a beat before it hits."""
    t = pygame.time.get_ticks() % period
    phase = t / period
    alpha = int(alpha_lo + (alpha_hi - alpha_lo) * (0.5 + 0.5 * math.sin(phase * 2 * math.pi)))
    r = int(radius)
    surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    pygame.draw.circle(surf, (*color, alpha), (r, r), r, width=4)
    screen.blit(surf, (center[0] - r, center[1] - r))
