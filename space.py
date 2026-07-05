import pygame
import random
import sys

pygame.init()

WIDTH, HEIGHT = 800, 600
FPS = 60
WHITE  = (255, 255, 255)
BLACK  = (0,   0,   0)
GREEN  = (0,   255, 0)
RED    = (255, 50,  50)
CYAN   = (0,   220, 255)
YELLOW = (255, 220, 0)
DARK_GREEN = (0, 180, 0)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Space fighting  Game By Harsha Vardhan reddy")
clock = pygame.time.Clock()

font_large = pygame.font.SysFont("monospace", 48, bold=True)
font_med   = pygame.font.SysFont("monospace", 28)
font_small = pygame.font.SysFont("monospace", 20)


# ── Drawing helpers ──────────────────────────────────────────────────────────

def draw_player(surface, x, y):
    pts = [
        (x, y-20),(x-6, y-8),(x-20, y+10),(x-14, y+10),
        (x-14, y+20),(x+14, y+20),(x+14, y+10),(x+20, y+10),(x+6, y-8),
    ]
    pygame.draw.polygon(surface, CYAN, pts)
    pygame.draw.polygon(surface, WHITE, pts, 1)
    pygame.draw.circle(surface, YELLOW, (x, y-4), 5)


def draw_invader(surface, x, y, kind):
    if kind == 0:
        body = [(x-14,y+8),(x-6,y-8),(x-2,y-14),(x+2,y-14),(x+6,y-8),
                (x+14,y+8),(x+10,y+14),(x+4,y+10),(x-4,y+10),(x-10,y+14)]
        col = (160, 80, 255)
    elif kind == 1:
        body = [(x-16,y),(x-10,y-10),(x-4,y-14),(x+4,y-14),(x+10,y-10),
                (x+16,y),(x+16,y+8),(x+6,y+14),(x-6,y+14),(x-16,y+8)]
        col = (80, 200, 80)
    else:
        body = [(x-10,y-14),(x+10,y-14),(x+16,y),(x+16,y+10),
                (x+8,y+14),(x+4,y+8),(x-4,y+8),(x-8,y+14),(x-16,y+10),(x-16,y)]
        col = (255, 100, 50)
    pygame.draw.polygon(surface, col, body)
    pygame.draw.polygon(surface, WHITE, body, 1)
    pygame.draw.circle(surface, WHITE, (x-5, y-3), 3)
    pygame.draw.circle(surface, WHITE, (x+5, y-3), 3)
    pygame.draw.circle(surface, BLACK, (x-5, y-3), 1)
    pygame.draw.circle(surface, BLACK, (x+5, y-3), 1)


def draw_barriers(surface, barriers):
    for (bx, by, alive) in barriers:
        if alive:
            pygame.draw.rect(surface, DARK_GREEN, (bx, by, 8, 8))


def draw_stars(surface, stars):
    for (sx, sy, br) in stars:
        pygame.draw.circle(surface, (br, br, br), (sx, sy), 1)


# ── Player ───────────────────────────────────────────────────────────────────

class Player:
    def __init__(self):
        self.x = WIDTH // 2
        self.y = HEIGHT - 60
        self.speed = 5
        self.bullets = []       # [[x, y], ...]
        self.shoot_cd = 0
        self.lives = 3
        self.invincible = 0

    def update(self, keys):
        if (keys[pygame.K_LEFT] or keys[pygame.K_a]) and self.x > 24:
            self.x -= self.speed
        if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) and self.x < WIDTH - 24:
            self.x += self.speed
        if self.shoot_cd > 0:
            self.shoot_cd -= 1
        if (keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]) and self.shoot_cd == 0:
            self.bullets.append([self.x, self.y - 22])
            self.shoot_cd = 20
        if self.invincible > 0:
            self.invincible -= 1
        self.bullets = [[bx, by - 10] for bx, by in self.bullets if by > 0]

    def draw(self, surface):
        if self.invincible == 0 or (self.invincible // 6) % 2 == 0:
            draw_player(surface, self.x, self.y)
        for bx, by in self.bullets:
            pygame.draw.rect(surface, YELLOW, (bx-2, by, 4, 14))
            pygame.draw.rect(surface, WHITE,  (bx-1, by, 2, 6))

    def rect(self):
        return pygame.Rect(self.x-18, self.y-18, 36, 36)


# ── Alien grid ───────────────────────────────────────────────────────────────

class InvaderGrid:
    ROWS  = 5
    COLS  = 11
    H_GAP = 58
    V_GAP = 46
    STEP_X   = 8      # pixels moved per horizontal step
    STEP_DOWN = 12    # pixels dropped per edge bounce

    def __init__(self):
        self.reset(level=1)

    def reset(self, level):
        self.level = level
        # Step interval in milliseconds — how long between alien moves
        # Level 1: 600ms (slow), Level 2: 450ms, Level 3: 320ms
        self.base_interval = max(300, 600 - (level - 1) * 150)
        self.step_timer = 0          # ms accumulator
        self.dir = 1                 # 1=right, -1=left
        self.need_drop = False
        self.bullets = []
        self.shoot_timer = 0
        # Shoot every N ms
        self.shoot_interval = max(800, 1800 - (level - 1) * 400)

        self.aliens = []
        for r in range(self.ROWS):
            for c in range(self.COLS):
                kind = 0 if r == 0 else (1 if r < 3 else 2)
                self.aliens.append({
                    "x": 70 + c * self.H_GAP,
                    "y": 70 + r * self.V_GAP,
                    "kind": kind,
                    "alive": True,
                })

    def alive_aliens(self):
        return [a for a in self.aliens if a["alive"]]

    def current_interval(self):
        """Speed up as fewer aliens remain — but gently."""
        alive_count = len(self.alive_aliens())
        total = self.ROWS * self.COLS
        # At full grid: base_interval. At 1 alien: base_interval * 0.35
        ratio = alive_count / total          # 0..1
        factor = 0.35 + ratio * 0.65        # 0.35..1.0
        return int(self.base_interval * factor)

    def update(self, dt):
        alive = self.alive_aliens()
        if not alive:
            return

        # ── Horizontal / drop step (timer-based, NOT per-frame)
        self.step_timer += dt
        interval = self.current_interval()

        if self.step_timer >= interval:
            self.step_timer = 0

            if self.need_drop:
                for a in alive:
                    a["y"] += self.STEP_DOWN
                self.dir *= -1
                self.need_drop = False
            else:
                for a in alive:
                    a["x"] += self.STEP_X * self.dir
                # Check if any alien hit the wall
                xs = [a["x"] for a in alive]
                if max(xs) >= WIDTH - 28 or min(xs) <= 28:
                    self.need_drop = True

        # ── Alien shooting (timer-based)
        self.shoot_timer += dt
        if self.shoot_timer >= self.shoot_interval:
            self.shoot_timer = 0
            shooter = random.choice(alive)
            self.bullets.append([shooter["x"], shooter["y"] + 16])

        # Bullet movement (still per-frame but slow)
        self.bullets = [[bx, by + 4] for bx, by in self.bullets if by < HEIGHT]

    def draw(self, surface):
        for a in self.aliens:
            if a["alive"]:
                draw_invader(surface, a["x"], a["y"], a["kind"])
        for bx, by in self.bullets:
            pygame.draw.rect(surface, RED, (bx-2, by, 4, 12))

    def lowest_y(self):
        return max((a["y"] for a in self.alive_aliens()), default=0)


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_barriers():
    barriers = []
    for bx0 in [140, 290, 445, 595]:
        for row in range(5):
            for col in range(10):
                if row >= 3 and 3 <= col <= 6:
                    continue
                barriers.append([bx0 + col*8, HEIGHT-140 + row*8, True])
    return barriers


def make_stars():
    return [(random.randint(0,WIDTH), random.randint(0,HEIGHT),
             random.randint(60,200)) for _ in range(120)]


# ── Screens ──────────────────────────────────────────────────────────────────

def title_screen():
    stars = make_stars()
    t = 0
    while True:
        clock.tick(FPS)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE):
                return
        screen.fill(BLACK)
        draw_stars(screen, stars)
        title = font_large.render("SPACE INVADERS", True, CYAN)
        screen.blit(title, title.get_rect(center=(WIDTH//2, 170)))
        blink = font_med.render("PRESS SPACE TO PLAY", True,
                                YELLOW if (t//30)%2==0 else WHITE)
        screen.blit(blink, blink.get_rect(center=(WIDTH//2, 250)))
        for i, kind in enumerate([2,1,0]):
            draw_invader(screen, WIDTH//2 - 80 + i*80, 340, kind)
        ctrl = font_small.render("A/D or ←/→  Move     SPACE / W / ↑  Shoot", True, (150,150,150))
        screen.blit(ctrl, ctrl.get_rect(center=(WIDTH//2, HEIGHT-40)))
        pygame.display.flip()
        t += 1


def game_over_screen(score, won):
    stars = make_stars()
    t = 0
    while True:
        clock.tick(FPS)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                return
        screen.fill(BLACK)
        draw_stars(screen, stars)
        msg = "YOU WIN!" if won else "GAME OVER"
        col = GREEN if won else RED
        label = font_large.render(msg, True, col)
        screen.blit(label, label.get_rect(center=(WIDTH//2, 200)))
        sc = font_med.render(f"Score: {score}", True, WHITE)
        screen.blit(sc, sc.get_rect(center=(WIDTH//2, 280)))
        restart = font_small.render("Press R or SPACE to play again", True,
                                    YELLOW if (t//30)%2==0 else WHITE)
        screen.blit(restart, restart.get_rect(center=(WIDTH//2, 360)))
        pygame.display.flip()
        t += 1


# ── Main game loop ────────────────────────────────────────────────────────────

def run_game():
    player   = Player()
    grid     = InvaderGrid()
    barriers = make_barriers()
    stars    = make_stars()
    score    = 0
    level    = 1
    MAX_LEVELS = 3
    POINTS   = {0: 30, 1: 20, 2: 10}

    while True:
        dt = clock.tick(FPS)   # milliseconds since last frame

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                return

        keys = pygame.key.get_pressed()
        player.update(keys)
        grid.update(dt)

        # Player bullets vs aliens
        for bullet in player.bullets[:]:
            bx, by = bullet
            br = pygame.Rect(bx-2, by, 4, 14)
            for a in grid.alive_aliens():
                if br.colliderect(pygame.Rect(a["x"]-14, a["y"]-14, 28, 28)):
                    a["alive"] = False
                    score += POINTS[a["kind"]]
                    if bullet in player.bullets:
                        player.bullets.remove(bullet)
                    break

        # Player bullets vs barriers
        for bullet in player.bullets[:]:
            bx, by = bullet
            for blk in barriers:
                if blk[2] and pygame.Rect(bx-2,by,4,14).colliderect(pygame.Rect(blk[0],blk[1],8,8)):
                    blk[2] = False
                    if bullet in player.bullets:
                        player.bullets.remove(bullet)
                    break

        # Alien bullets vs barriers
        for bullet in grid.bullets[:]:
            bx, by = bullet
            for blk in barriers:
                if blk[2] and pygame.Rect(bx-2,by,4,12).colliderect(pygame.Rect(blk[0],blk[1],8,8)):
                    blk[2] = False
                    if bullet in grid.bullets:
                        grid.bullets.remove(bullet)
                    break

        # Alien bullets vs player
        if player.invincible == 0:
            prect = player.rect()
            for bullet in grid.bullets[:]:
                bx, by = bullet
                if prect.colliderect(pygame.Rect(bx-2, by, 4, 12)):
                    player.lives -= 1
                    player.invincible = 120
                    grid.bullets.remove(bullet)
                    break

        # Aliens reach bottom
        if grid.lowest_y() >= HEIGHT - 55:
            game_over_screen(score, won=False)
            return

        # Player out of lives
        if player.lives <= 0:
            game_over_screen(score, won=False)
            return

        # Level cleared
        if not grid.alive_aliens():
            level += 1
            if level > MAX_LEVELS:
                game_over_screen(score, won=True)
                return
            grid.reset(level)
            barriers = make_barriers()
            player.bullets.clear()

        # Draw
        screen.fill(BLACK)
        draw_stars(screen, stars)
        draw_barriers(screen, barriers)
        grid.draw(screen)
        player.draw(screen)

        # HUD
        screen.blit(font_small.render(f"Score: {score}", True, WHITE), (10, 10))
        lv = font_small.render(f"Level: {level}/{MAX_LEVELS}", True, WHITE)
        screen.blit(lv, (WIDTH//2 - lv.get_width()//2, 10))
        for i in range(player.lives):
            draw_player(screen, WIDTH - 40 - i*36, 22)
        pygame.draw.line(screen, GREEN, (0, HEIGHT-38), (WIDTH, HEIGHT-38), 2)
        pygame.display.flip()


def main():
    while True:
        title_screen()
        run_game()

if __name__ == "__main__":
    main()