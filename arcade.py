"""
TOBY'S ARCADE - a retro arcade cabinet with FOUR classic mini-games!
Snake, Breakout, Space Blaster and Pong, all picked from one glowing
neon hub screen. High scores persist between sessions.

Controls (hub): LEFT/RIGHT to pick a cabinet, ENTER/SPACE to play, ESC to quit.
Controls (in-game): ESC always returns to the hub. Each game shows its own
controls on its start screen.
"""
import pygame, math, random, sys, struct, io, json, os

pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

WIDTH, HEIGHT = 900, 700
FPS = 60
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("TOBY'S ARCADE")
clock = pygame.time.Clock()

# ----------------------------------------------------------------------- #
# Colors
# ----------------------------------------------------------------------- #
BLACK     = (5, 5, 12)
WHITE     = (240, 240, 250)
RED       = (255, 60, 70)
GREEN     = (60, 255, 120)
BLUE      = (70, 140, 255)
YELLOW    = (255, 220, 60)
CYAN      = (60, 240, 255)
MAGENTA   = (255, 70, 220)
ORANGE    = (255, 160, 50)
PURPLE    = (170, 90, 240)
GREY      = (110, 110, 130)
DARK_GREY = (30, 30, 45)
PANEL     = (18, 18, 30)

CABINET_COLORS = [CYAN, MAGENTA, GREEN, ORANGE]

font_big    = pygame.font.SysFont("Arial", 54, bold=True)
font_title  = pygame.font.SysFont("Arial", 74, bold=True)
font_med    = pygame.font.SysFont("Arial", 30, bold=True)
font_small  = pygame.font.SysFont("Arial", 19)
font_tiny   = pygame.font.SysFont("Arial", 15)

SCORES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arcade_scores.json")


def load_scores():
    try:
        with open(SCORES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_scores(scores):
    try:
        with open(SCORES_PATH, "w", encoding="utf-8") as f:
            json.dump(scores, f)
    except Exception:
        pass


HIGH_SCORES = load_scores()


def record_score(game_id, score):
    best = HIGH_SCORES.get(game_id, 0)
    if score > best:
        HIGH_SCORES[game_id] = score
        save_scores(HIGH_SCORES)
        return True
    return False


# ----------------------------------------------------------------------- #
# Sound engine -- tiny procedural synth, no external assets needed.
# ----------------------------------------------------------------------- #
SAMPLE_RATE = 44100


def make_wav_bytes(samples):
    raw = b""
    for s in samples:
        v = max(-1.0, min(1.0, s))
        raw += struct.pack("<h", int(v * 32000))
    buf = io.BytesIO()
    import wave
    w = wave.open(buf, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SAMPLE_RATE)
    w.writeframes(raw)
    w.close()
    buf.seek(0)
    return buf


def synth_tone(freq, dur, vol=0.3, wave_type="square", slide=0):
    n = int(SAMPLE_RATE * dur)
    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        f = freq + slide * (i / max(1, n))
        if wave_type == "square":
            v = vol if (math.sin(2 * math.pi * f * t) > 0) else -vol
        elif wave_type == "saw":
            v = vol * (2 * (f * t % 1) - 1)
        elif wave_type == "sine":
            v = vol * math.sin(2 * math.pi * f * t)
        elif wave_type == "noise":
            v = vol * random.uniform(-1, 1)
        else:
            v = vol * math.sin(2 * math.pi * f * t)
        env = min(1.0, i / max(1, n * 0.04)) * min(1.0, (n - i) / max(1, n * 0.12))
        samples.append(v * env)
    return samples


def make_sfx(name):
    if name == "move":
        s = synth_tone(440, 0.04, 0.18, "square")
    elif name == "select":
        s = synth_tone(660, 0.06, 0.25, "square") + synth_tone(880, 0.08, 0.22, "square")
    elif name == "eat":
        s = synth_tone(700, 0.05, 0.25, "square") + synth_tone(1000, 0.06, 0.22, "square")
    elif name == "bounce":
        s = synth_tone(300, 0.05, 0.22, "square")
    elif name == "brick":
        s = synth_tone(500, 0.05, 0.25, "square", slide=200)
    elif name == "shoot":
        s = synth_tone(800, 0.07, 0.2, "square", slide=-300)
    elif name == "explode":
        s = synth_tone(180, 0.18, 0.28, "noise")
    elif name == "die":
        s = synth_tone(220, 0.22, 0.28, "saw", slide=-140)
    elif name == "point":
        s = synth_tone(520, 0.08, 0.25, "sine") + synth_tone(780, 0.1, 0.22, "sine")
    elif name == "gameover":
        s = (synth_tone(300, 0.16, 0.25, "saw") + synth_tone(220, 0.16, 0.25, "saw")
             + synth_tone(140, 0.24, 0.25, "saw"))
    else:
        s = synth_tone(440, 0.06, 0.2, "sine")
    return pygame.mixer.Sound(make_wav_bytes(s))


SFX = {}
for _name in ("move", "select", "eat", "bounce", "brick", "shoot",
              "explode", "die", "point", "gameover"):
    try:
        SFX[_name] = make_sfx(_name)
    except Exception:
        SFX[_name] = None


def play(name):
    s = SFX.get(name)
    if s:
        try:
            s.play()
        except Exception:
            pass


# ----------------------------------------------------------------------- #
# Shared visual helpers -- neon glow text + retro scanline overlay.
# ----------------------------------------------------------------------- #
def draw_glow_text(surface, text, font, color, cx, cy, glow=10):
    base = font.render(text, True, color)
    glow_surf = pygame.Surface((base.get_width() + glow * 4, base.get_height() + glow * 4), pygame.SRCALPHA)
    for r in range(glow, 0, -2):
        a = max(0, 40 - r * 3)
        glow_col = (*color, a)
        gl = font.render(text, True, color)
        gl.set_alpha(a)
        glow_surf.blit(gl, (glow * 2 - r // 2, glow * 2 - r // 2))
    rect = base.get_rect(center=(cx, cy))
    surface.blit(glow_surf, glow_surf.get_rect(center=(cx, cy)))
    surface.blit(base, rect)


_scanlines = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
for _y in range(0, HEIGHT, 3):
    pygame.draw.line(_scanlines, (0, 0, 0, 28), (0, _y), (WIDTH, _y))


def draw_scanlines(surface):
    surface.blit(_scanlines, (0, 0))


def draw_starfield(surface, stars):
    for x, y, s in stars:
        pygame.draw.circle(surface, (200, 200, 220), (int(x), int(y)), s)


def make_starfield(n=90):
    return [(random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.choice([1, 1, 1, 2]))
            for _ in range(n)]


STARS = make_starfield()


def update_starfield(dt):
    global STARS
    new = []
    for x, y, s in STARS:
        y += 22 * dt * s
        if y > HEIGHT:
            y = 0
            x = random.uniform(0, WIDTH)
        new.append((x, y, s))
    STARS = new


# ----------------------------------------------------------------------- #
# Text input helper for a shared "quit confirm" style prompt.
# ----------------------------------------------------------------------- #
def draw_panel(surface, rect, color, alpha=210):
    panel = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
    panel.fill((*PANEL, alpha))
    pygame.draw.rect(panel, color, panel.get_rect(), 3, border_radius=10)
    surface.blit(panel, (rect[0], rect[1]))


# ========================================================================= #
# GAME 1: SNAKE
# ========================================================================= #
class SnakeGame:
    ID, NAME, ICON = "snake", "SNAKE", "\U0001F40D"
    CELL = 24
    MARGIN_TOP = 90

    def __init__(self):
        self.cols = WIDTH // self.CELL
        self.rows = (HEIGHT - self.MARGIN_TOP) // self.CELL
        self.reset()

    def reset(self):
        cx, cy = self.cols // 2, self.rows // 2
        self.snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.direction = (1, 0)
        self.pending_dir = (1, 0)
        self.food = self._spawn_food()
        self.score = 0
        self.move_timer = 0.0
        self.move_interval = 0.14
        self.alive = True
        self.won = False
        self.game_over_reported = False

    def _spawn_food(self):
        occupied = set(self.snake)
        if len(occupied) >= self.cols * self.rows:
            return None
        while True:
            p = (random.randrange(self.cols), random.randrange(self.rows))
            if p not in occupied:
                return p

    def handle_key(self, key):
        if key == pygame.K_UP and self.direction != (0, 1):
            self.pending_dir = (0, -1)
        elif key == pygame.K_DOWN and self.direction != (0, -1):
            self.pending_dir = (0, 1)
        elif key == pygame.K_LEFT and self.direction != (1, 0):
            self.pending_dir = (-1, 0)
        elif key == pygame.K_RIGHT and self.direction != (-1, 0):
            self.pending_dir = (1, 0)
        elif key == pygame.K_r and not self.alive:
            self.reset()

    def update(self, dt):
        if not self.alive:
            return
        self.move_timer += dt
        if self.move_timer < self.move_interval:
            return
        self.move_timer = 0.0
        self.direction = self.pending_dir
        hx, hy = self.snake[0]
        dx, dy = self.direction
        nx, ny = hx + dx, hy + dy
        next_cell = (nx, ny)
        grow = next_cell == self.food
        hits_self = next_cell in self.snake and (grow or next_cell != self.snake[-1])
        if not (0 <= nx < self.cols and 0 <= ny < self.rows) or hits_self:
            self.alive = False
            play("die")
            return
        self.snake.insert(0, next_cell)
        if grow:
            self.score += 10
            play("eat")
            self.food = self._spawn_food()
            if self.food is None:
                self.alive = False
                self.won = True
                return
            self.move_interval = max(0.06, self.move_interval - 0.003)
        else:
            self.snake.pop()

    def draw(self, surface):
        surface.fill(BLACK)
        draw_glow_text(surface, "SNAKE", font_med, GREEN, WIDTH // 2, 34)
        hs = HIGH_SCORES.get(self.ID, 0)
        txt = font_small.render(f"Score: {self.score}   Best: {hs}", True, WHITE)
        surface.blit(txt, (WIDTH // 2 - txt.get_width() // 2, 62))
        pygame.draw.rect(surface, DARK_GREY, (0, self.MARGIN_TOP, WIDTH, HEIGHT - self.MARGIN_TOP), 2)
        for i, (gx, gy) in enumerate(self.snake):
            px = gx * self.CELL
            py = self.MARGIN_TOP + gy * self.CELL
            col = GREEN if i > 0 else CYAN
            pygame.draw.rect(surface, col, (px + 1, py + 1, self.CELL - 2, self.CELL - 2), border_radius=5)
        if self.food is not None:
            fx, fy = self.food
            pygame.draw.circle(surface, RED, (fx * self.CELL + self.CELL // 2,
                                              self.MARGIN_TOP + fy * self.CELL + self.CELL // 2), self.CELL // 2 - 3)
        if not self.alive:
            if not self.game_over_reported:
                record_score(self.ID, self.score)
                play("select" if self.won else "gameover")
                self.game_over_reported = True
            draw_game_over_overlay(surface, self.score, HIGH_SCORES.get(self.ID, 0),
                                   label="YOU WIN!" if self.won else "GAME OVER",
                                   label_color=GREEN if self.won else RED)


# ========================================================================= #
# GAME 2: BREAKOUT
# ========================================================================= #
class BreakoutGame:
    ID, NAME, ICON = "breakout", "BREAKOUT", "\U0001F9F1"
    PADDLE_W, PADDLE_H = 110, 16
    BALL_R = 9
    BRICK_ROWS, BRICK_COLS = 6, 12
    BRICK_W, BRICK_H = WIDTH // BRICK_COLS, 22
    BRICK_TOP = 110

    ROW_COLORS = [RED, ORANGE, YELLOW, GREEN, CYAN, MAGENTA]

    def __init__(self):
        self.reset(full=True)

    def reset(self, full=False):
        self.paddle_x = WIDTH // 2 - self.PADDLE_W // 2
        self.ball = pygame.Vector2(WIDTH // 2, HEIGHT - 90)
        self.ball_vel = pygame.Vector2(220, -220)
        self.lives = 3
        self.score = 0 if full else self.score
        self.alive = True
        self.game_over_reported = False
        self.won_pulse = 0.0
        self._build_bricks()

    def _build_bricks(self):
        self.bricks = {}
        for r in range(self.BRICK_ROWS):
            for c in range(self.BRICK_COLS):
                self.bricks[(r, c)] = True

    def handle_key(self, key):
        if key == pygame.K_r and not self.alive:
            self.reset(full=True)

    def update(self, dt, keys):
        if not self.alive:
            return
        speed = 460
        if keys[pygame.K_LEFT]:
            self.paddle_x -= speed * dt
        if keys[pygame.K_RIGHT]:
            self.paddle_x += speed * dt
        self.paddle_x = max(0, min(WIDTH - self.PADDLE_W, self.paddle_x))

        self.ball += self.ball_vel * dt
        if self.ball.x <= self.BALL_R or self.ball.x >= WIDTH - self.BALL_R:
            self.ball.x = max(self.BALL_R, min(WIDTH - self.BALL_R, self.ball.x))
            self.ball_vel.x *= -1
            play("bounce")
        if self.ball.y <= self.BALL_R + 60:
            self.ball.y = self.BALL_R + 60
            self.ball_vel.y *= -1
            play("bounce")

        paddle_rect = pygame.Rect(self.paddle_x, HEIGHT - 40, self.PADDLE_W, self.PADDLE_H)
        ball_rect = pygame.Rect(self.ball.x - self.BALL_R, self.ball.y - self.BALL_R,
                                 self.BALL_R * 2, self.BALL_R * 2)
        if ball_rect.colliderect(paddle_rect) and self.ball_vel.y > 0:
            offset = (self.ball.x - (self.paddle_x + self.PADDLE_W / 2)) / (self.PADDLE_W / 2)
            self.ball_vel.x = offset * 300
            self.ball_vel.y = -abs(self.ball_vel.y) * 1.03
            self.ball.y = HEIGHT - 40 - self.BALL_R
            play("bounce")

        if self.ball.y > HEIGHT + 20:
            self.lives -= 1
            play("die")
            if self.lives <= 0:
                self.alive = False
            else:
                self.ball = pygame.Vector2(WIDTH // 2, HEIGHT - 90)
                self.ball_vel = pygame.Vector2(220 * random.choice([-1, 1]), -220)

        for (r, c), present in list(self.bricks.items()):
            if not present:
                continue
            brick_rect = pygame.Rect(c * self.BRICK_W, self.BRICK_TOP + r * self.BRICK_H,
                                      self.BRICK_W - 3, self.BRICK_H - 3)
            if ball_rect.colliderect(brick_rect):
                self.bricks[(r, c)] = False
                self.score += (self.BRICK_ROWS - r) * 5
                play("brick")
                overlap_x = min(ball_rect.right, brick_rect.right) - max(ball_rect.left, brick_rect.left)
                overlap_y = min(ball_rect.bottom, brick_rect.bottom) - max(ball_rect.top, brick_rect.top)
                if overlap_x < overlap_y:
                    self.ball_vel.x *= -1
                else:
                    self.ball_vel.y *= -1
                break

        if not any(self.bricks.values()):
            self.won_pulse += dt
            if self.won_pulse > 1.2:
                self._build_bricks()
                self.ball = pygame.Vector2(WIDTH // 2, HEIGHT - 90)
                self.ball_vel = pygame.Vector2(220 * random.choice([-1, 1]), -240)
                self.won_pulse = 0.0

    def draw(self, surface):
        surface.fill(BLACK)
        draw_glow_text(surface, "BREAKOUT", font_med, ORANGE, WIDTH // 2, 30)
        hs = HIGH_SCORES.get(self.ID, 0)
        txt = font_small.render(f"Score: {self.score}   Lives: {self.lives}   Best: {hs}", True, WHITE)
        surface.blit(txt, (WIDTH // 2 - txt.get_width() // 2, 58))
        for (r, c), present in self.bricks.items():
            if not present:
                continue
            rect = (c * self.BRICK_W, self.BRICK_TOP + r * self.BRICK_H, self.BRICK_W - 3, self.BRICK_H - 3)
            pygame.draw.rect(surface, self.ROW_COLORS[r % len(self.ROW_COLORS)], rect, border_radius=4)
        pygame.draw.rect(surface, CYAN, (self.paddle_x, HEIGHT - 40, self.PADDLE_W, self.PADDLE_H), border_radius=6)
        pygame.draw.circle(surface, WHITE, (int(self.ball.x), int(self.ball.y)), self.BALL_R)
        if not self.alive:
            if not self.game_over_reported:
                record_score(self.ID, self.score)
                play("gameover")
                self.game_over_reported = True
            draw_game_over_overlay(surface, self.score, HIGH_SCORES.get(self.ID, 0))


# ========================================================================= #
# GAME 3: SPACE BLASTER
# ========================================================================= #
class BlasterGame:
    ID, NAME, ICON = "blaster", "SPACE BLASTER", "\U0001F6F8"

    def __init__(self):
        self.reset()

    def reset(self):
        self.player = pygame.Vector2(WIDTH // 2, HEIGHT - 70)
        self.bullets = []
        self.enemies = []
        self.particles = []
        self.lives = 3
        self.score = 0
        self.alive = True
        self.game_over_reported = False
        self.spawn_timer = 0.0
        self.spawn_interval = 1.1
        self.difficulty_t = 0.0
        self.shoot_cd = 0.0

    def handle_key(self, key):
        if key == pygame.K_r and not self.alive:
            self.reset()

    def _spawn_enemy(self):
        x = random.uniform(30, WIDTH - 30)
        kind = random.choice(["straight", "straight", "zigzag"])
        speed = random.uniform(70, 120) + self.difficulty_t * 4
        self.enemies.append({"pos": pygame.Vector2(x, -20), "kind": kind,
                              "speed": speed, "phase": random.uniform(0, 6.28), "hp": 1})

    def update(self, dt, keys):
        if not self.alive:
            return
        self.difficulty_t += dt
        speed = 420
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.player.x -= speed * dt
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.player.x += speed * dt
        self.player.x = max(24, min(WIDTH - 24, self.player.x))

        self.shoot_cd -= dt
        if (keys[pygame.K_SPACE] or keys[pygame.K_UP]) and self.shoot_cd <= 0:
            self.bullets.append(pygame.Vector2(self.player.x, self.player.y - 20))
            self.shoot_cd = 0.22
            play("shoot")

        for b in self.bullets:
            b.y -= 520 * dt
        self.bullets = [b for b in self.bullets if b.y > -10]

        self.spawn_timer += dt
        interval = max(0.35, self.spawn_interval - self.difficulty_t * 0.01)
        if self.spawn_timer >= interval:
            self.spawn_timer = 0.0
            self._spawn_enemy()

        for e in self.enemies:
            e["pos"].y += e["speed"] * dt
            if e["kind"] == "zigzag":
                e["pos"].x += math.sin(self.difficulty_t * 3 + e["phase"]) * 90 * dt
                e["pos"].x = max(20, min(WIDTH - 20, e["pos"].x))

        for e in list(self.enemies):
            er = pygame.Rect(e["pos"].x - 16, e["pos"].y - 16, 32, 32)
            hit = False
            for b in list(self.bullets):
                if er.collidepoint(b.x, b.y):
                    self.bullets.remove(b)
                    hit = True
                    break
            if hit:
                self.enemies.remove(e)
                self.score += 15
                play("explode")
                self._spawn_particles(e["pos"])
                continue
            if e["pos"].y > HEIGHT + 20:
                self.enemies.remove(e)
                continue
            pr = pygame.Rect(self.player.x - 14, self.player.y - 14, 28, 28)
            if er.colliderect(pr):
                self.enemies.remove(e)
                self.lives -= 1
                play("die")
                self._spawn_particles(self.player)
                if self.lives <= 0:
                    self.alive = False

        for p in self.particles:
            p["pos"] += p["vel"] * dt
            p["life"] -= dt
        self.particles = [p for p in self.particles if p["life"] > 0]

    def _spawn_particles(self, pos):
        for _ in range(14):
            ang = random.uniform(0, 6.28)
            spd = random.uniform(60, 220)
            self.particles.append({"pos": pygame.Vector2(pos), "vel": pygame.Vector2(math.cos(ang), math.sin(ang)) * spd,
                                    "life": random.uniform(0.25, 0.5)})

    def draw(self, surface):
        surface.fill(BLACK)
        draw_starfield(surface, STARS)
        draw_glow_text(surface, "SPACE BLASTER", font_med, MAGENTA, WIDTH // 2, 30)
        hs = HIGH_SCORES.get(self.ID, 0)
        txt = font_small.render(f"Score: {self.score}   Lives: {self.lives}   Best: {hs}", True, WHITE)
        surface.blit(txt, (WIDTH // 2 - txt.get_width() // 2, 58))

        px, py = int(self.player.x), int(self.player.y)
        pygame.draw.polygon(surface, CYAN, [(px, py - 18), (px - 16, py + 14), (px + 16, py + 14)])
        pygame.draw.polygon(surface, WHITE, [(px, py - 10), (px - 7, py + 8), (px + 7, py + 8)])

        for b in self.bullets:
            pygame.draw.rect(surface, YELLOW, (b.x - 2, b.y - 8, 4, 14))
        for e in self.enemies:
            col = ORANGE if e["kind"] == "straight" else PURPLE
            pygame.draw.circle(surface, col, (int(e["pos"].x), int(e["pos"].y)), 15)
            pygame.draw.circle(surface, BLACK, (int(e["pos"].x), int(e["pos"].y)), 15, 2)
        for p in self.particles:
            a = max(0, min(255, int(255 * (p["life"] / 0.5))))
            pygame.draw.circle(surface, (*ORANGE[:3],), (int(p["pos"].x), int(p["pos"].y)), 3)

        if not self.alive:
            if not self.game_over_reported:
                record_score(self.ID, self.score)
                play("gameover")
                self.game_over_reported = True
            draw_game_over_overlay(surface, self.score, HIGH_SCORES.get(self.ID, 0))


# ========================================================================= #
# GAME 4: PONG
# ========================================================================= #
class PongGame:
    ID, NAME, ICON = "pong", "PONG", "\U0001F3D3"
    PADDLE_W, PADDLE_H = 16, 90
    BALL_R = 8
    WIN_SCORE = 7

    def __init__(self):
        self.reset()

    def reset(self):
        self.player_y = HEIGHT / 2 - self.PADDLE_H / 2
        self.ai_y = HEIGHT / 2 - self.PADDLE_H / 2
        self.player_score = 0
        self.ai_score = 0
        self.alive = True
        self.game_over_reported = False
        self._serve()

    def _serve(self):
        self.ball = pygame.Vector2(WIDTH // 2, HEIGHT // 2)
        ang = random.uniform(-0.5, 0.5)
        direction = random.choice([-1, 1])
        self.ball_vel = pygame.Vector2(math.cos(ang) * direction, math.sin(ang)) * 320

    def handle_key(self, key):
        if key == pygame.K_r and not self.alive:
            self.reset()

    def update(self, dt, keys):
        if not self.alive:
            return
        speed = 420
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            self.player_y -= speed * dt
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            self.player_y += speed * dt
        self.player_y = max(0, min(HEIGHT - self.PADDLE_H, self.player_y))

        ai_center = self.ai_y + self.PADDLE_H / 2
        target = self.ball.y
        ai_speed = 260
        if ai_center < target - 10:
            self.ai_y += ai_speed * dt
        elif ai_center > target + 10:
            self.ai_y -= ai_speed * dt
        self.ai_y = max(0, min(HEIGHT - self.PADDLE_H, self.ai_y))

        self.ball += self.ball_vel * dt
        if self.ball.y <= self.BALL_R or self.ball.y >= HEIGHT - self.BALL_R:
            self.ball.y = max(self.BALL_R, min(HEIGHT - self.BALL_R, self.ball.y))
            self.ball_vel.y *= -1
            play("bounce")

        player_rect = pygame.Rect(30, self.player_y, self.PADDLE_W, self.PADDLE_H)
        ai_rect = pygame.Rect(WIDTH - 30 - self.PADDLE_W, self.ai_y, self.PADDLE_W, self.PADDLE_H)
        ball_rect = pygame.Rect(self.ball.x - self.BALL_R, self.ball.y - self.BALL_R, self.BALL_R * 2, self.BALL_R * 2)

        if ball_rect.colliderect(player_rect) and self.ball_vel.x < 0:
            offset = (self.ball.y - (self.player_y + self.PADDLE_H / 2)) / (self.PADDLE_H / 2)
            speed_mag = self.ball_vel.length() * 1.06
            self.ball_vel = pygame.Vector2(1, offset * 1.3).normalize() * speed_mag
            self.ball.x = 30 + self.PADDLE_W + self.BALL_R
            play("bounce")
        elif ball_rect.colliderect(ai_rect) and self.ball_vel.x > 0:
            offset = (self.ball.y - (self.ai_y + self.PADDLE_H / 2)) / (self.PADDLE_H / 2)
            speed_mag = self.ball_vel.length() * 1.06
            self.ball_vel = pygame.Vector2(-1, offset * 1.3).normalize() * speed_mag
            self.ball.x = WIDTH - 30 - self.PADDLE_W - self.BALL_R
            play("bounce")

        if self.ball.x < -20:
            self.ai_score += 1
            play("point")
            self._serve()
        elif self.ball.x > WIDTH + 20:
            self.player_score += 1
            play("point")
            self._serve()

        if self.player_score >= self.WIN_SCORE or self.ai_score >= self.WIN_SCORE:
            self.alive = False

    def draw(self, surface):
        surface.fill(BLACK)
        for y in range(0, HEIGHT, 30):
            pygame.draw.rect(surface, DARK_GREY, (WIDTH // 2 - 2, y, 4, 16))
        draw_glow_text(surface, "PONG", font_med, GREEN, WIDTH // 2, 30)
        score_txt = font_big.render(f"{self.player_score}   {self.ai_score}", True, WHITE)
        surface.blit(score_txt, (WIDTH // 2 - score_txt.get_width() // 2, 55))
        pygame.draw.rect(surface, CYAN, (30, self.player_y, self.PADDLE_W, self.PADDLE_H), border_radius=6)
        pygame.draw.rect(surface, MAGENTA, (WIDTH - 30 - self.PADDLE_W, self.ai_y, self.PADDLE_W, self.PADDLE_H), border_radius=6)
        pygame.draw.circle(surface, WHITE, (int(self.ball.x), int(self.ball.y)), self.BALL_R)
        if not self.alive:
            if not self.game_over_reported:
                won = self.player_score > self.ai_score
                if won:
                    record_score(self.ID, HIGH_SCORES.get(self.ID, 0) + 1)
                play("gameover" if not won else "select")
                self.game_over_reported = True
                self.won = won
            label = "YOU WIN!" if getattr(self, "won", False) else "AI WINS"
            draw_pong_over_overlay(surface, label, self.player_score, self.ai_score)


# ========================================================================= #
# Shared game-over overlays
# ========================================================================= #
def draw_game_over_overlay(surface, score, best, label="GAME OVER", label_color=RED):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 170))
    surface.blit(overlay, (0, 0))
    draw_glow_text(surface, label, font_big, label_color, WIDTH // 2, HEIGHT // 2 - 60)
    is_best = score >= best and score > 0
    txt = font_med.render(f"Score: {score}" + ("  NEW BEST!" if is_best else f"   Best: {best}"), True,
                          YELLOW if is_best else WHITE)
    surface.blit(txt, (WIDTH // 2 - txt.get_width() // 2, HEIGHT // 2 + 10))
    hint = font_small.render("Press R to retry  *  ESC for the Arcade Hub", True, GREY)
    surface.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT // 2 + 60))


def draw_pong_over_overlay(surface, label, p_score, ai_score):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 170))
    surface.blit(overlay, (0, 0))
    color = GREEN if label == "YOU WIN!" else RED
    draw_glow_text(surface, label, font_big, color, WIDTH // 2, HEIGHT // 2 - 60)
    txt = font_med.render(f"Final Score: {p_score} - {ai_score}", True, WHITE)
    surface.blit(txt, (WIDTH // 2 - txt.get_width() // 2, HEIGHT // 2 + 10))
    hint = font_small.render("Press R for a rematch  *  ESC for the Arcade Hub", True, GREY)
    surface.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT // 2 + 60))


# ========================================================================= #
# HUB -- the arcade cabinet select screen
# ========================================================================= #
GAME_CLASSES = [SnakeGame, BreakoutGame, BlasterGame, PongGame]
CABINET_TAGLINES = {
    "snake": "Grow long, don't bite yourself!",
    "breakout": "Smash every brick on the board.",
    "blaster": "Blast the invaders from orbit.",
    "pong": "Out-volley the AI to 7 points.",
}


class Hub:
    def __init__(self):
        self.selected = 0
        self.t = 0.0
        self.bounce = [0.0] * len(GAME_CLASSES)

    def handle_key(self, key):
        if key == pygame.K_LEFT:
            self.selected = (self.selected - 1) % len(GAME_CLASSES)
            play("move")
        elif key == pygame.K_RIGHT:
            self.selected = (self.selected + 1) % len(GAME_CLASSES)
            play("move")
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            play("select")
            return GAME_CLASSES[self.selected]
        return None

    def update(self, dt):
        self.t += dt
        update_starfield(dt)

    def draw(self, surface):
        surface.fill(BLACK)
        draw_starfield(surface, STARS)
        hue = (self.t * 40) % 360
        title_color = pygame.Color(0)
        title_color.hsva = (hue, 70, 100, 100)
        draw_glow_text(surface, "TOBY'S ARCADE", font_title, title_color, WIDTH // 2, 90, glow=14)
        sub = font_small.render("LEFT / RIGHT to choose  *  ENTER to play  *  ESC to quit", True, GREY)
        surface.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 140))

        n = len(GAME_CLASSES)
        card_w, card_h = 170, 220
        gap = 40
        total_w = n * card_w + (n - 1) * gap
        start_x = WIDTH // 2 - total_w // 2
        cy = HEIGHT // 2 + 40

        for i, cls in enumerate(GAME_CLASSES):
            cx = start_x + i * (card_w + gap) + card_w // 2
            is_sel = (i == self.selected)
            bounce = math.sin(self.t * 4) * 6 if is_sel else 0
            rect = pygame.Rect(cx - card_w // 2, cy - card_h // 2 - bounce, card_w, card_h)
            color = CABINET_COLORS[i % len(CABINET_COLORS)]
            panel = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
            panel.fill((*PANEL, 235))
            pygame.draw.rect(panel, color, panel.get_rect(), 4 if is_sel else 2, border_radius=14)
            surface.blit(panel, rect.topleft)

            icon_font = pygame.font.SysFont("Segoe UI Emoji", 54)
            icon_surf = icon_font.render(cls.ICON, True, WHITE)
            surface.blit(icon_surf, (rect.centerx - icon_surf.get_width() // 2, rect.y + 18))

            name_surf = font_small.render(cls.NAME, True, color if is_sel else WHITE)
            surface.blit(name_surf, (rect.centerx - name_surf.get_width() // 2, rect.y + 92))

            best = HIGH_SCORES.get(cls.ID, 0)
            best_surf = font_tiny.render(f"Best: {best}", True, GREY)
            surface.blit(best_surf, (rect.centerx - best_surf.get_width() // 2, rect.y + 118))

            tag = CABINET_TAGLINES.get(cls.ID, "")
            tag_surf = font_tiny.render(tag, True, GREY)
            # Wrap tagline manually if too wide for the card.
            if tag_surf.get_width() > card_w - 16:
                words = tag.split(" ")
                mid = len(words) // 2
                line1 = " ".join(words[:mid])
                line2 = " ".join(words[mid:])
                l1 = font_tiny.render(line1, True, GREY)
                l2 = font_tiny.render(line2, True, GREY)
                surface.blit(l1, (rect.centerx - l1.get_width() // 2, rect.y + 150))
                surface.blit(l2, (rect.centerx - l2.get_width() // 2, rect.y + 168))
            else:
                surface.blit(tag_surf, (rect.centerx - tag_surf.get_width() // 2, rect.y + 155))

            if is_sel:
                pygame.draw.polygon(surface, color, [
                    (rect.centerx - 10, rect.y - 14 - bounce * 0),
                    (rect.centerx + 10, rect.y - 14 - bounce * 0),
                    (rect.centerx, rect.y - 2 - bounce * 0)])


# ========================================================================= #
# Main loop -- state machine between hub and mini-games
# ========================================================================= #
def main():
    hub = Hub()
    state = "hub"
    active_game = None

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if state == "hub":
                        running = False
                    else:
                        state = "hub"
                        active_game = None
                elif state == "hub":
                    chosen = hub.handle_key(event.key)
                    if chosen:
                        active_game = chosen()
                        state = chosen.ID
                else:
                    active_game.handle_key(event.key)

        keys = pygame.key.get_pressed()

        if state == "hub":
            hub.update(dt)
            hub.draw(screen)
        else:
            if state == "snake":
                active_game.update(dt)
            else:
                active_game.update(dt, keys)
            active_game.draw(screen)

        draw_scanlines(screen)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
