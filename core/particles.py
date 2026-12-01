"""
core/particles.py
Small celebratory particle burst used as extra real-time feedback whenever
the player makes a correct placement -- a quick, honest "yes, that worked"
signal layered on top of the stat bars and tip banners.
"""
import random
import math
import pygame


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "radius")

    def __init__(self, x, y, color):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(60, 160)
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 40
        self.max_life = random.uniform(0.4, 0.8)
        self.life = self.max_life
        self.color = color
        self.radius = random.uniform(2, 4)

    def update(self, dt):
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 220 * dt  # gentle gravity

    def alive(self):
        return self.life > 0

    def draw(self, screen):
        if self.life <= 0:
            return
        t = max(0.0, self.life / self.max_life)
        r = max(1, int(self.radius * t + 1))
        alpha = int(255 * t)
        surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf, (*self.color, alpha), (r, r), r)
        screen.blit(surf, (self.x - r, self.y - r))


class ParticleBurst:
    def __init__(self):
        self.particles = []

    def spawn(self, x, y, color=(255, 215, 90), count=18):
        for _ in range(count):
            self.particles.append(Particle(x, y, color))

    def update(self, dt):
        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.alive()]

    def draw(self, screen):
        for p in self.particles:
            p.draw(screen)
