"""
RIGGED - main.py
A short, original trick-platformer in the spirit of Level Devil: run,
jump, and reach the door across a sequence of single-screen levels that
look completely ordinary and are not. Every trick -- a crumbling floor,
a hidden spike, a reversed control scheme, an invisible platform, a
decoy hazard, a descending ceiling, an illusory gap, a fake door -- is a
deliberate, telegraphed violation of something the player just learned
to trust, so every death is meant to read as a fair lesson rather than
a cheap gotcha.

Run with:  python main.py   (after  pip install -r requirements.txt)
"""
import math
import pygame
from core import stats
from core.hud import draw_overlay_panel, WIDTH, HEIGHT
from game.levels import LEVELS
from game.play import play_level

TITLE_BG = (22, 24, 34)
ACCENT = (120, 180, 255)


def _slug(name):
    return name.lower().replace(" ", "_").replace("'", "")


def draw_title(screen, font_huge, font_mid, font_small, t, play_rect, quit_rect, hovered):
    screen.fill(TITLE_BG)
    bob = math.sin(t * 1.3) * 5
    title = font_huge.render("RIGGED", True, (255, 255, 255))
    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 150 + bob))
    sub = font_small.render("A trick-platformer. Trust nothing the first time.", True, (170, 185, 210))
    screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 220))

    best = stats.best_full_clear()
    if best:
        best_surf = font_small.render(
            f"Best full clear: {best['deaths']} deaths in {best['time']:.1f}s", True, (255, 220, 140))
        screen.blit(best_surf, (WIDTH // 2 - best_surf.get_width() // 2, 252))

    for rect, label, key in ((play_rect, "Play", "play"), (quit_rect, "Quit", "quit")):
        is_hot = hovered == key
        color = ACCENT if is_hot else (55, 60, 80)
        pygame.draw.rect(screen, color, rect, border_radius=10)
        pygame.draw.rect(screen, (200, 215, 240), rect, width=2, border_radius=10)
        label_surf = font_mid.render(label, True, (255, 255, 255) if is_hot else (210, 215, 225))
        screen.blit(label_surf, label_surf.get_rect(center=rect.center))

    levels_surf = font_small.render(f"{len(LEVELS)} levels", True, (140, 150, 170))
    screen.blit(levels_surf, (WIDTH // 2 - levels_surf.get_width() // 2, HEIGHT - 48))


def title_screen(screen, clock):
    font_huge = pygame.font.SysFont("arial", 72, bold=True)
    font_mid = pygame.font.SysFont("arial", 26, bold=True)
    font_small = pygame.font.SysFont("arial", 16)
    play_rect = pygame.Rect(WIDTH // 2 - 110, 320, 220, 56)
    quit_rect = pygame.Rect(WIDTH // 2 - 110, 392, 220, 56)
    t = 0.0
    while True:
        dt = clock.tick(60) / 1000.0
        t += dt
        mouse_pos = pygame.mouse.get_pos()
        hovered = None
        if play_rect.collidepoint(mouse_pos):
            hovered = "play"
        elif quit_rect.collidepoint(mouse_pos):
            hovered = "quit"

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if play_rect.collidepoint(mouse_pos):
                    return "play"
                if quit_rect.collidepoint(mouse_pos):
                    pygame.quit()
                    raise SystemExit

        draw_title(screen, font_huge, font_mid, font_small, t, play_rect, quit_rect, hovered)
        pygame.display.flip()


def transition_screen(screen, clock, title, lines, button_label):
    font_title = pygame.font.SysFont("arial", 26, bold=True)
    font = pygame.font.SysFont("arial", 18)
    canvas = pygame.Surface((WIDTH, HEIGHT))
    canvas.fill(TITLE_BG)
    buttons = []
    while True:
        dt = clock.tick(60) / 1000.0
        mouse_pos = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for label, rect in buttons:
                    if rect.collidepoint(mouse_pos):
                        return

        frame = canvas.copy()
        buttons = draw_overlay_panel(frame, font_title, font, title, lines, [button_label])
        screen.blit(frame, (0, 0))
        pygame.display.flip()


def main():
    pygame.init()
    pygame.display.set_caption("RIGGED")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    clock = pygame.time.Clock()

    while True:
        title_screen(screen, clock)

        total_deaths = 0
        total_time = 0.0
        quit_to_title = False

        for i, level_data in enumerate(LEVELS):
            result = play_level(screen, clock, level_data, i + 1, len(LEVELS))
            total_deaths += result["deaths"]
            total_time += result["time"]

            if result["outcome"] == "quit":
                quit_to_title = True
                break

            is_new, best = stats.record_level_clear(_slug(level_data["name"]), result["deaths"], result["time"])
            lines = [f"Deaths: {result['deaths']}    Time: {result['time']:.1f}s"]
            if is_new:
                lines.append("New best for this level!")
            if i + 1 < len(LEVELS):
                transition_screen(screen, clock, f"{level_data['name']} — Clear!", lines, "Next Level")
            else:
                is_new_full, best_full = stats.record_full_clear(total_deaths, total_time)
                finale_lines = [f"Total deaths: {total_deaths}", f"Total time: {total_time:.1f}s"]
                if is_new_full:
                    finale_lines.append("New best full clear!")
                finale_lines.append("Every floor lied to you at least once.")
                transition_screen(screen, clock, "RIGGED — Beaten!", finale_lines, "Back to Title")

        pygame.display.set_caption("RIGGED")


if __name__ == "__main__":
    main()
