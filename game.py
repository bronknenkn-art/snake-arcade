import pygame
import random
import sys
import math
import array

pygame.init()
try:
    pygame.mixer.init(frequency=22050, size=-16, channels=1)
    MIXER_READY = True
except pygame.error:
    MIXER_READY = False

WIDTH, HEIGHT = 800, 600
CELL = 20
FPS = 12

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Змейка: Локальный мультиплеер")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", 22, bold=True)
small_font = pygame.font.SysFont("Arial", 16, bold=True)
big_font = pygame.font.SysFont("Arial", 44, bold=True)

BLACK = (20, 20, 20)
GREEN = (0, 200, 80)
GREEN_D = (0, 130, 50)
BLUE = (50, 150, 255)
BLUE_D = (20, 90, 180)
RED = (230, 50, 50)
GOLD = (255, 200, 40)
PURPLE = (180, 60, 220)
WHITE = (240, 240, 240)
GRAY = (50, 50, 50)
WALL = (110, 80, 60)
WALL_D = (70, 50, 35)


class _SilentSound:
    def play(self):
        pass


def make_beep(freq=440, dur=0.08, vol=0.3):
    if not MIXER_READY:
        return _SilentSound()
    rate = 22050
    n = int(rate * dur)
    buf = array.array("h")
    for i in range(n):
        env = 1.0 - (i / n)
        buf.append(int(vol * 32767 * env * math.sin(2 * math.pi * freq * i / rate)))
    return pygame.mixer.Sound(buffer=buf.tobytes())

SOUND_EAT = make_beep(660, 0.06, 0.25)
SOUND_GOLD = make_beep(990, 0.10, 0.30)
SOUND_POISON = make_beep(180, 0.15, 0.30)
SOUND_DEATH = make_beep(120, 0.30, 0.35)
SOUND_WIN = make_beep(1200, 0.20, 0.30)

def get_maps():
    map_classic = {
        "name": "Карта 1: Классическая арена",
        "bg": (20, 20, 20),
        "walls": []
    }
    walls_corridor = []
    for x in range(160, 640, CELL):
        walls_corridor.append((x, 160))
        walls_corridor.append((x, 420))
    map_corridor = {
        "name": "Карта 2: Двойной барьер",
        "bg": (20, 28, 35),
        "walls": walls_corridor
    }
    walls_cross = []
    for x in range(260, 540, CELL):
        walls_cross.append((x, 300))
    for y in range(160, 440, CELL):
        walls_cross.append((400, y))
    map_cross = {
        "name": "Карта 3: Центральный крест",
        "bg": (32, 20, 28),
        "walls": walls_cross
    }
    return [map_classic, map_corridor, map_cross]

MAPS = get_maps()

def rand_cell():
    return (random.randrange(0, WIDTH, CELL), random.randrange(0, HEIGHT, CELL))

def spawn_food(snakes, walls, foods):
    occupied = set(walls)
    for s in snakes:
        occupied.update(s)
    occupied.update(pos for pos, _ in foods)
    for _ in range(2000):
        p = rand_cell()
        if p not in occupied:
            roll = random.random()
            if roll < 0.12:
                return (p, "gold")
            elif roll < 0.22:
                return (p, "poison")
            else:
                return (p, "normal")
    return (rand_cell(), "normal")

def draw_grid():
    for x in range(0, WIDTH, CELL):
        pygame.draw.line(screen, GRAY, (x, 0), (x, HEIGHT))
    for y in range(0, HEIGHT, CELL):
        pygame.draw.line(screen, GRAY, (0, y), (WIDTH, y))

def draw_snake(snake, color, dark, direction):
    for i, seg in enumerate(snake):
        c = color if i else tuple(min(255, v + 60) for v in color)
        pygame.draw.rect(screen, c, (seg[0], seg[1], CELL, CELL), border_radius=4)
        pygame.draw.rect(screen, dark, (seg[0], seg[1], CELL, CELL), 2, border_radius=4)
    hx, hy = snake[0]
    cx, cy = hx + CELL // 2, hy + CELL // 2
    ox, oy = direction[0] // 4, direction[1] // 4
    if direction[0] == 0:
        for sx in (-4, 4):
            pygame.draw.circle(screen, WHITE, (cx + sx, cy + oy), 3)
            pygame.draw.circle(screen, BLACK, (cx + sx + ox, cy + oy + (1 if oy > 0 else -1)), 1)
    else:
        for sy in (-4, 4):
            pygame.draw.circle(screen, WHITE, (cx + ox, cy + sy), 3)
            pygame.draw.circle(screen, BLACK, (cx + ox + (1 if ox > 0 else -1), cy + sy + oy), 1)

def draw_food(pos, kind):
    x, y = pos
    pulse = int(2 * math.sin(pygame.time.get_ticks() / 200))
    cx, cy = x + CELL // 2, y + CELL // 2
    if kind == "normal":
        pygame.draw.circle(screen, RED, (cx, cy), CELL // 2 - 2 + pulse // 2)
    elif kind == "gold":
        pygame.draw.circle(screen, GOLD, (cx, cy), CELL // 2 - 2 + pulse // 2)
    elif kind == "poison":
        pygame.draw.circle(screen, PURPLE, (cx, cy), CELL // 2 - 2 + pulse // 2)

def draw_walls(walls):
    for wx, wy in walls:
        pygame.draw.rect(screen, WALL, (wx, wy, CELL, CELL))
        pygame.draw.rect(screen, WALL_D, (wx, wy, CELL, CELL), 2)

def draw_progress_bar(x, y, w, h, ratio, color):
    pygame.draw.rect(screen, GRAY, (x, y, w, h), border_radius=3)
    fill_w = int(w * max(0.0, min(1.0, ratio)))
    if fill_w > 0:
        pygame.draw.rect(screen, color, (x, y, fill_w, h), border_radius=3)

def run_game(map_idx, records, match_score):
    current_map = MAPS[map_idx]
    bg_color = current_map["bg"]
    map_walls = list(current_map["walls"])
    dynamic_walls = []

    snake1 = [(160, 300), (140, 300), (120, 300)]
    dir1 = (CELL, 0)
    next_dir1 = dir1

    snake2 = [(640, 300), (660, 300), (680, 300)]
    dir2 = (-CELL, 0)
    next_dir2 = dir2

    # отдельный счёт каждого игрока
    score1 = 0
    score2 = 0

    foods = []
    for _ in range(3):
        foods.append(spawn_food([snake1, snake2], map_walls + dynamic_walls, foods))

    paused = False
    game_over = False
    winner_text = ""
    death_reason = ""

    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE and not game_over:
                    paused = not paused
                if game_over:
                    if e.key == pygame.K_r:
                        return map_idx, map_idx
                    if e.key == pygame.K_1:
                        return 0, map_idx
                    if e.key == pygame.K_2:
                        return 1, map_idx
                    if e.key == pygame.K_3:
                        return 2, map_idx
                if not paused and not game_over:
                    if e.key == pygame.K_UP and dir1 != (0, CELL):
                        next_dir1 = (0, -CELL)
                    elif e.key == pygame.K_DOWN and dir1 != (0, -CELL):
                        next_dir1 = (0, CELL)
                    elif e.key == pygame.K_LEFT and dir1 != (CELL, 0):
                        next_dir1 = (-CELL, 0)
                    elif e.key == pygame.K_RIGHT and dir1 != (-CELL, 0):
                        next_dir1 = (CELL, 0)

                    if e.key == pygame.K_w and dir2 != (0, CELL):
                        next_dir2 = (0, -CELL)
                    elif e.key == pygame.K_s and dir2 != (0, -CELL):
                        next_dir2 = (0, CELL)
                    elif e.key == pygame.K_a and dir2 != (CELL, 0):
                        next_dir2 = (-CELL, 0)
                    elif e.key == pygame.K_d and dir2 != (-CELL, 0):
                        next_dir2 = (CELL, 0)

        if not paused and not game_over:
            dir1 = next_dir1
            dir2 = next_dir2
            h1 = (snake1[0][0] + dir1[0], snake1[0][1] + dir1[1])
            h2 = (snake2[0][0] + dir2[0], snake2[0][1] + dir2[1])

            all_walls = set(map_walls + dynamic_walls)
            dead1 = (
                not (0 <= h1[0] < WIDTH and 0 <= h1[1] < HEIGHT)
                or h1 in all_walls
                or h1 in snake1
                or h1 in snake2
            )
            dead2 = (
                not (0 <= h2[0] < WIDTH and 0 <= h2[1] < HEIGHT)
                or h2 in all_walls
                or h2 in snake2
                or h2 in snake1
            )

            if h1 == h2 or (dead1 and dead2):
                game_over = True
                death_reason = "Оба игрока столкнулись!"
                if score1 > score2:
                    winner_text = "Победил Игрок 1!"
                    match_score[0] += 1
                elif score2 > score1:
                    winner_text = "Победил Игрок 2!"
                    match_score[1] += 1
                else:
                    winner_text = "Ничья!"
                SOUND_DEATH.play()
            elif dead1:
                game_over = True
                death_reason = "Игрок 1 врезался!"
                winner_text = "Победил Игрок 2!"
                match_score[1] += 1
                SOUND_WIN.play()
            elif dead2:
                game_over = True
                death_reason = "Игрок 2 врезался!"
                winner_text = "Победил Игрок 1!"
                match_score[0] += 1
                SOUND_WIN.play()
            else:
                snake1.insert(0, h1)
                ate1 = None
                for item in foods:
                    if item[0] == h1:
                        ate1 = item
                        break
                if ate1:
                    foods.remove(ate1)
                    if ate1[1] == "normal":
                        score1 += 10
                        SOUND_EAT.play()
                    elif ate1[1] == "gold":
                        score1 += 30
                        SOUND_GOLD.play()
                    elif ate1[1] == "poison":
                        score1 = max(0, score1 - 10)
                        if len(snake1) > 1:
                            snake1.pop()
                        SOUND_POISON.play()
                    foods.append(spawn_food([snake1, snake2], map_walls + dynamic_walls, foods))
                else:
                    snake1.pop()

                snake2.insert(0, h2)
                ate2 = None
                for item in foods:
                    if item[0] == h2:
                        ate2 = item
                        break
                if ate2:
                    foods.remove(ate2)
                    if ate2[1] == "normal":
                        score2 += 10
                        SOUND_EAT.play()
                    elif ate2[1] == "gold":
                        score2 += 30
                        SOUND_GOLD.play()
                    elif ate2[1] == "poison":
                        score2 = max(0, score2 - 10)
                        if len(snake2) > 1:
                            snake2.pop()
                        SOUND_POISON.play()
                    foods.append(spawn_food([snake1, snake2], map_walls + dynamic_walls, foods))
                else:
                    snake2.pop()

        screen.fill(bg_color)
        draw_grid()
        draw_walls(map_walls)
        draw_walls(dynamic_walls)
        
        for pos, kind in foods:
            draw_food(pos, kind)
            
        draw_snake(snake1, GREEN, GREEN_D, dir1)
        draw_snake(snake2, BLUE, BLUE_D, dir2)

        s1_label = font.render(f"P1: {score1}", True, GREEN)
        s2_label = font.render(f"P2: {score2}", True, BLUE)
        map_label = small_font.render(f"{current_map['name']} (1, 2, 3)", True, WHITE)
        
        screen.blit(s1_label, (20, 15))
        screen.blit(s2_label, (WIDTH - s2_label.get_width() - 20, 15))
        screen.blit(map_label, (WIDTH // 2 - map_label.get_width() // 2, HEIGHT - 26))

        draw_progress_bar(20, 48, 200, 8, len(snake1) / 30, GREEN)
        draw_progress_bar(WIDTH - 220, 48, 200, 8, len(snake2) / 30, BLUE)

        series_label = small_font.render(
            f"Серия: {match_score[0]} : {match_score[1]}  |  Рекорд: {records['best']}", True, WHITE
        )
        screen.blit(series_label, (WIDTH // 2 - series_label.get_width() // 2, 15))

        hint = small_font.render("SPACE - пауза", True, (140, 140, 140))
        screen.blit(hint, (20, HEIGHT - 26))

        if paused and not game_over:
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(150)
            overlay.fill(BLACK)
            screen.blit(overlay, (0, 0))
            p = big_font.render("ПАУЗА", True, WHITE)
            screen.blit(p, (WIDTH // 2 - p.get_width() // 2, HEIGHT // 2 - 20))

        if game_over:
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(200)
            overlay.fill(BLACK)
            screen.blit(overlay, (0, 0))

            win_surface = big_font.render(winner_text, True, WHITE)
            reason_surface = font.render(death_reason, True, (220, 180, 180))
            res_surface = font.render(
                f"Счёт - P1: {score1} | P2: {score2}   (Серия {match_score[0]}:{match_score[1]})",
                True, WHITE
            )
            restart_surface = font.render("R - рестарт | 1, 2, 3 - смена карты", True, WHITE)

            screen.blit(win_surface, (WIDTH // 2 - win_surface.get_width() // 2, HEIGHT // 2 - 100))
            screen.blit(reason_surface, (WIDTH // 2 - reason_surface.get_width() // 2, HEIGHT // 2 - 40))
            screen.blit(res_surface, (WIDTH // 2 - res_surface.get_width() // 2, HEIGHT // 2 + 10))
            screen.blit(restart_surface, (WIDTH // 2 - restart_surface.get_width() // 2, HEIGHT // 2 + 60))

            if records["best"] < max(score1, score2):
                records["best"] = max(score1, score2)

        pygame.display.flip()
        clock.tick(FPS)


def main():
    """Запуск основного игрового цикла серии матчей."""
    records = {"best": 0}
    match_score = [0, 0]
    current_map_idx = 0

    while True:
        current_map_idx, old_idx = run_game(current_map_idx, records, match_score)

        if match_score[0] >= 3 or match_score[1] >= 3:
            screen.fill(BLACK)
            if match_score[0] > match_score[1]:
                txt = big_font.render("СЕРИЯ ЗАВЕРШЕНА! Победил Игрок 1", True, GOLD)
            else:
                txt = big_font.render("СЕРИЯ ЗАВЕРШЕНА! Победил Игрок 2", True, GOLD)
            screen.blit(txt, (WIDTH // 2 - txt.get_width() // 2, HEIGHT // 2 - 20))
            sub = font.render("Нажмите любую клавишу для новой серии", True, WHITE)
            screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, HEIGHT // 2 + 40))
            pygame.display.flip()
            waiting = True
            while waiting:
                for e in pygame.event.get():
                    if e.type == pygame.QUIT:
                        pygame.quit()
                        sys.exit()
                    if e.type == pygame.KEYDOWN:
                        waiting = False
            match_score[0] = match_score[1] = 0
            current_map_idx = 0


if __name__ == "__main__":
    main()
