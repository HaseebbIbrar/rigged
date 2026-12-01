"""
core/hud.py
Shared heads-up-display chrome used by the menu and all three scenarios:
header bar with title/objective, a live score/combo/timer bar, footer tip
strip, a back button, and the round-clear / round-failed / game-clear
results overlay (with a star rating) that gives Thrive real win/lose
game structure instead of an open-ended free-play scene.
"""
import math
import pygame

WIDTH, HEIGHT = 1000, 700
BG = (235, 240, 245)
HEADER_H = 64
BAR_H = 32
FOOTER_H = 40

BACK_RECT = pygame.Rect(16, 14, 90, 36)


def draw_header(screen, font_title, font_small, title, objective_text):
    pygame.draw.rect(screen, (40, 60, 90), (0, 0, WIDTH, HEADER_H))
    title_surf = font_title.render(title, True, (255, 255, 255))
    screen.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, 10))
    if objective_text:
        obj_surf = font_small.render(objective_text, True, (200, 215, 235))
        screen.blit(obj_surf, (WIDTH // 2 - obj_surf.get_width() // 2, 38))
    draw_back_button(screen, font_small)


def draw_back_button(screen, font_small):
    pygame.draw.rect(screen, (70, 95, 130), BACK_RECT, border_radius=6)
    label = font_small.render("< Title", True, (255, 255, 255))
    screen.blit(label, label.get_rect(center=BACK_RECT.center))


def back_clicked(pos):
    return BACK_RECT.collidepoint(pos)


def draw_footer(screen, font_small, tip_text):
    footer_rect = pygame.Rect(0, HEIGHT - FOOTER_H, WIDTH, FOOTER_H)
    pygame.draw.rect(screen, (225, 230, 238), footer_rect)
    pygame.draw.line(screen, (190, 195, 205), (0, footer_rect.top), (WIDTH, footer_rect.top), 1)
    if tip_text:
        surf = font_small.render(tip_text, True, (70, 80, 95))
        screen.blit(surf, (14, footer_rect.y + 11))


def content_area():
    """Rect of usable space below the header and above the footer."""
    return pygame.Rect(0, HEADER_H, WIDTH, HEIGHT - HEADER_H - FOOTER_H)


def draw_game_bar(screen, font, round_mgr):
    """Score / round / combo / countdown strip drawn just below the header."""
    bar = pygame.Rect(0, HEADER_H, WIDTH, BAR_H)
    pygame.draw.rect(screen, (250, 250, 248), bar)
    pygame.draw.line(screen, (210, 210, 210), (0, bar.bottom), (WIDTH, bar.bottom), 1)

    left = f"Round {round_mgr.round_number}/{round_mgr.total_rounds}    Score: {round_mgr.score}"
    left_surf = font.render(left, True, (50, 55, 70))
    screen.blit(left_surf, (16, bar.y + 6))

    if round_mgr.combo > 1:
        combo_surf = font.render(f"Combo x{round_mgr.combo}!", True, (210, 120, 40))
        screen.blit(combo_surf, (left_surf.get_width() + 34, bar.y + 6))

    if round_mgr.time_left is not None:
        urgent = round_mgr.time_left < 10
        color = (190, 60, 60) if urgent else (50, 55, 70)
        time_surf = font.render(f"Time: {max(0, round_mgr.time_left):.0f}s", True, color)
        screen.blit(time_surf, (WIDTH - time_surf.get_width() - 16, bar.y + 6))


def _star_points(cx, cy, r):
    pts = []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    return pts


def draw_stars(screen, center, count, size=26):
    for i in range(3):
        filled = i < count
        fill_color = (255, 205, 60) if filled else (220, 220, 220)
        edge_color = (150, 115, 30) if filled else (180, 180, 180)
        cx = center[0] + (i - 1) * (size + 14)
        cy = center[1]
        pts = _star_points(cx, cy, size // 2)
        pygame.draw.polygon(screen, fill_color, pts)
        pygame.draw.polygon(screen, edge_color, pts, width=2)


def draw_overlay_panel(screen, font_title, font, title, lines, buttons, stars=None):
    """Dimmed backdrop + centered results/pause panel. `buttons` is a list
    of label strings; returns [(label, rect), ...] so the caller can hit
    test clicks against them. `stars` (0-3 or None) draws a star row."""
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((10, 14, 22, 185))
    screen.blit(overlay, (0, 0))

    panel = pygame.Rect(0, 0, 540, 340)
    panel.center = (WIDTH // 2, HEIGHT // 2)
    pygame.draw.rect(screen, (250, 250, 248), panel, border_radius=16)
    pygame.draw.rect(screen, (60, 70, 90), panel, width=3, border_radius=16)

    title_surf = font_title.render(title, True, (40, 40, 50))
    screen.blit(title_surf, (panel.centerx - title_surf.get_width() // 2, panel.y + 22))

    y = panel.y + 70
    if stars is not None:
        draw_stars(screen, (panel.centerx, y + 10), stars)
        y += 46

    for line in lines:
        surf = font.render(line, True, (70, 75, 90))
        screen.blit(surf, (panel.centerx - surf.get_width() // 2, y))
        y += 26

    btn_w, btn_h, gap = 160, 46, 20
    total_w = len(buttons) * btn_w + (len(buttons) - 1) * gap
    bx = panel.centerx - total_w // 2
    by = panel.bottom - 70
    rects = []
    for label in buttons:
        r = pygame.Rect(bx, by, btn_w, btn_h)
        pygame.draw.rect(screen, (70, 110, 170), r, border_radius=8)
        pygame.draw.rect(screen, (40, 70, 110), r, width=2, border_radius=8)
        label_surf = font.render(label, True, (255, 255, 255))
        screen.blit(label_surf, label_surf.get_rect(center=r.center))
        rects.append((label, r))
        bx += btn_w + gap
    return rects
