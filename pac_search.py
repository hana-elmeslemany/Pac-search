"""
PAC-SEARCH  (Python / pygame version)

Pac-Man where each ghost chases you with an AI search algorithm:
  Level 1: one ghost (Blinky) using Breadth-first search (BFS)
  Level 2: two ghosts - Blinky (BFS) and Pinky (Depth-first search, DFS)

Install:  pip install pygame
Run:      python pac_search.py

Controls: Arrow keys / WASD = move, P or Esc = pause, V = change search view.
There are also PAUSE and EXIT buttons under the board while you play.
"""
import math
import os
import random
import sys

import pygame

if sys.platform.startswith("win"):
    try:  # stop Windows from enlarging the window on high-DPI screens
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# --------------------------------------------------------------------------
# Map ("#" wall, "." pellet, "o" power pellet, "-" ghost door, " " ghost house,
# "P" Pac-Man start)
# --------------------------------------------------------------------------
MAP = [
    "###################",
    "#........#........#",
    "#o##.###.#.###.##o#",
    "#.................#",
    "#.##.#.#####.#.##.#",
    "#....#...#...#....#",
    "####.###.#.###.####",
    "####.#.......#.####",
    "####.####-####.####",
    "......#     #......",
    "####.#########.####",
    "####.#.......#.####",
    "####.###.#.###.####",
    "#........#........#",
    "#.##.###.#.###.##.#",
    "#........P........#",
    "#.##.#.#####.#.##.#",
    "#....#...#...#....#",
    "#.##.###.#.###.##.#",
    "#o...............o#",
    "###################",
]
COLS, ROWS, C = 19, 21, 32          # C = tile size in pixels
BW, BH = COLS * C, ROWS * C         # board size
HUD_H, BOT_H = 64, 64
WIN_W, WIN_H = BW, HUD_H + BH + BOT_H
DIRS = [(0, -1), (-1, 0), (0, 1), (1, 0)]

# name, algorithm, label, colour, start tile, release delay, starts inside house
GHOST_DEF = [
    dict(n="Blinky", a="bfs", L="Breadth-first search", c=(255, 64, 64), s=(9, 7), d=0, inside=False),
    dict(n="Pinky", a="dfs", L="Depth-first search", c=(255, 138, 216), s=(9, 9), d=3, inside=True),
]

BG = (4, 6, 26)
YELLOW = (255, 214, 10)
WHITE = (233, 236, 255)
CYAN = (56, 225, 255)
WALL = (61, 99, 255)
PANEL = (20, 25, 54)
MUTED = (151, 160, 207)

# ---------- difficulty tuning (the "easier" settings) ----------
START_LIVES = 5
PAC_SPEED = 6.2


def ghost_speed_normal(level):
    return min(4.8, 3.0 + 0.2 * (level - 1))


def scare_time(level):
    return max(6.0, 11.0 - (level - 1) * 0.5)


def wander_chance(level):
    return max(0.15, 0.40 - 0.03 * (level - 1))


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def key(x, y):
    return y * COLS + x


def tile(x, y):
    if 0 <= y < ROWS:
        return MAP[y][x % COLS]
    return "#"


class Ent:
    """Pac-Man or a ghost: moves tile to tile, with t = progress (0..1)."""

    def __init__(self, x, y, is_pac=False):
        self.pac = is_pac
        self.tx, self.ty, self.nx, self.ny = x, y, x, y
        self.t = 0.0
        self.moving = False
        self.dir = None
        self.want = None
        # ghost-only
        self.state = "normal"      # normal / scared / eaten
        self.sc = 0.0
        self.inside = False
        self.delay = 0.0
        self.prev = -1
        self.plan = None
        self.stat = "waiting to leave the house"
        self.info = None


def ok(x, y, e):
    c = tile(x, y)
    if c == "#":
        return False
    if c in "- ":
        if e.pac:
            return False
        return e.inside or e.state == "eaten"
    return True


def nbrs(x, y, e):
    out = []
    for dx, dy in DIRS:
        nx, ny = (x + dx) % COLS, y + dy
        if ok(nx, ny, e):
            out.append((nx, ny))
    return out


def search(alg, start, target, e, prev):
    """BFS or DFS. Returns {'path': [...], 'order': [...]} or None."""
    sk, tk = key(*start), key(*target)

    def run(block):
        par, seen, order = {}, set(), []
        if block is not None:
            seen.add(block)
        frontier = [(sk, -1, 0)]
        while frontier:
            if alg == "bfs":
                it = frontier.pop(0)      # BFS: take the oldest tile (queue)
            else:
                it = frontier.pop()       # DFS: take the newest tile (stack)
            node, parent, cost = it
            if node in seen:
                continue
            seen.add(node)
            par[node] = parent
            order.append(node)
            if node == tk:
                break
            x, y = node % COLS, node // COLS
            ns = []
            for dx, dy in DIRS:
                nx, ny = (x + dx) % COLS, y + dy
                if ok(nx, ny, e) and key(nx, ny) not in seen:
                    ns.append((key(nx, ny), node, cost + 1))
            if alg == "dfs":
                ns.reverse()
            frontier.extend(ns)
        if tk not in par:
            return None
        path, n = [], tk
        while n != -1:
            path.append(n)
            n = par[n]
        path.reverse()
        return {"path": path, "order": order}

    return run(prev) or run(None)


def reverse(e):
    e.tx, e.nx = e.nx, e.tx
    e.ty, e.ny = e.ny, e.ty
    e.t = 1 - e.t


def pos(e):
    dx, dy = e.nx - e.tx, e.ny - e.ty
    if dx > 1:
        dx = -1
    if dx < -1:
        dx = 1
    if e.moving:
        return e.tx + dx * e.t, e.ty + dy * e.t
    return float(e.tx), float(e.ty)


# --------------------------------------------------------------------------
# Game
# --------------------------------------------------------------------------
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Pac-Search")
        # Fit the window to the screen so it is never cut off; it can also be resized (F11 = fullscreen)
        info = pygame.display.Info()
        scale = min(1.0, (info.current_h - 120) / WIN_H, (info.current_w - 40) / WIN_W)
        scale = max(0.5, scale)
        pygame.display.set_mode((int(WIN_W * scale), int(WIN_H * scale)), pygame.RESIZABLE)
        self.screen = pygame.Surface((WIN_W, WIN_H))   # everything is drawn here, then scaled to the window
        self.clock = pygame.time.Clock()
        self.f_big = pygame.font.Font(None, 64)
        self.f_mid = pygame.font.Font(None, 34)
        self.f_sm = pygame.font.Font(None, 24)
        self.f_xs = pygame.font.Font(None, 20)

        self.best_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pacsearch_best.txt")
        self.best = self.load_best()

        self.mode = "menu"      # menu, help, ready, play, pause, dying, clear, over
        self.prev_mode = "ready"
        self.t = 0.0            # animation clock
        self.ready_t = 0.0
        self.dying_t = 0.0
        self.clear_t = 0.0
        self.score = 0
        self.lives = START_LIVES
        self.level = 1
        self.diff = 1
        self.chain = 0
        self.viz = 1            # 0 off, 1 path, 2 path + explored tiles
        self.pops = []
        self.buttons = []       # (rect, label, callback) for current screen

        self.maze = self.build_maze()
        self.new_pellets()
        self.reset_positions()
        self.set_menu()

    # ----- best score -----
    def load_best(self):
        try:
            with open(self.best_file) as f:
                return int(f.read().strip())
        except Exception:
            return 0

    def save_best(self):
        try:
            with open(self.best_file, "w") as f:
                f.write(str(self.best))
        except Exception:
            pass

    # ----- setup -----
    def new_pellets(self):
        self.pel = [[1 if c == "." else 2 if c == "o" else 0 for c in row] for row in MAP]
        # keep only pellets Pac-Man can actually reach
        dummy = Ent(9, 15, True)
        seen = {key(9, 15)}
        q = [(9, 15)]
        while q:
            x, y = q.pop(0)
            for n in nbrs(x, y, dummy):
                if key(*n) not in seen:
                    seen.add(key(*n))
                    q.append(n)
        self.left = 0
        for y in range(ROWS):
            for x in range(COLS):
                if key(x, y) not in seen:
                    self.pel[y][x] = 0
                if self.pel[y][x]:
                    self.left += 1

    def reset_positions(self):
        self.pac = Ent(9, 15, True)
        self.ghosts = []
        for i, d in enumerate(GHOST_DEF[: self.diff]):
            g = Ent(d["s"][0], d["s"][1])
            g.i, g.d = i, d
            g.inside = d["inside"]
            g.delay = d["d"] + 5          # extra head start for the player
            g.dir = (0, -1)
            self.ghosts.append(g)
        self.pops = []

    def start_game(self, n=None):
        if n:
            self.diff = n
        self.score, self.lives, self.level = 0, START_LIVES, 1
        self.new_level()

    def new_level(self):
        self.new_pellets()
        self.reset_positions()
        self.mode = "ready"
        self.ready_t = 2.0

    def add_score(self, n):
        self.score += n
        if self.score > self.best:
            self.best = self.score
            self.save_best()

    # ----- movement -----
    def pac_choose(self, p):
        def tr(d):
            nx, ny = (p.tx + d[0]) % COLS, p.ty + d[1]
            return (nx, ny) if ok(nx, ny, p) else None

        n = tr(p.want) if p.want else None
        if n:
            p.dir = p.want
        elif p.dir:
            n = tr(p.dir)
        if n:
            p.nx, p.ny = n
            p.moving = True
        else:
            p.moving = False

    def ghost_choose(self, gh):
        if gh.state == "eaten" and gh.tx == 9 and gh.ty == 9:
            gh.state = "normal"
            gh.inside = True
        if gh.inside and gh.ty <= 7:
            gh.inside = False
        ns = nbrs(gh.tx, gh.ty, gh)
        free = [n for n in ns if key(*n) != gh.prev] or ns
        nx = None
        wander = (gh.state == "normal" and not gh.inside and random.random() < wander_chance(self.level))
        if gh.state == "scared" or wander:
            nx = random.choice(free) if free else None
            gh.plan = None
        else:
            if gh.state == "eaten":
                target = (9, 9)
            elif gh.inside:
                target = (9, 7)
            else:
                target = (self.pac.tx, self.pac.ty)
            alg = "bfs" if gh.state == "eaten" else gh.d["a"]
            r = search(alg, (gh.tx, gh.ty), target, gh, gh.prev if gh.prev >= 0 else None)
            gh.plan = r
            if r and len(r["path"]) > 1:
                n = r["path"][1]
                nx = (n % COLS, n // COLS)
            else:
                nx = random.choice(free) if free else None
            if r:
                gh.stat = "%d tiles explored, path %d" % (len(r["order"]), len(r["path"]) - 1)
        if nx is None and ns:
            nx = random.choice(ns)
        if nx:
            dx = nx[0] - gh.tx
            if dx > 1:
                dx = -1
            if dx < -1:
                dx = 1
            gh.dir = (dx, nx[1] - gh.ty)
            gh.nx, gh.ny = nx
            gh.moving = True
        else:
            gh.moving = False

    def pac_arrive(self, p):
        v = self.pel[p.ty][p.tx]
        if v:
            self.pel[p.ty][p.tx] = 0
            self.left -= 1
            self.add_score(50 if v == 2 else 10)
            if v == 2:
                self.scare()
        self.pac_choose(p)
        if self.left <= 0:
            self.mode = "clear"
            self.clear_t = 2.0

    def scare(self):
        self.chain = 0
        dur = scare_time(self.level)
        for gh in self.ghosts:
            if gh.state != "eaten" and not gh.inside:
                if gh.state != "scared" and gh.moving:
                    reverse(gh)
                gh.state = "scared"
                gh.sc = dur

    def ghost_speed(self, gh):
        if gh.state == "eaten":
            return 11.0
        if gh.state == "scared":
            return 3.4
        return ghost_speed_normal(self.level)

    def move(self, e, dt, speed, arrive):
        if not e.moving:
            return
        e.t += speed * dt
        while e.t >= 1:
            e.t -= 1
            e.prev = key(e.tx, e.ty)
            e.tx, e.ty = e.nx, e.ny
            arrive(e)
            if not e.moving:
                e.t = 0
                break

    def step_play(self, dt):
        if not self.pac.moving:
            self.pac_choose(self.pac)
        self.move(self.pac, dt, PAC_SPEED, self.pac_arrive)
        if self.mode != "play":
            return
        for gh in self.ghosts:
            if gh.delay > 0:
                gh.delay -= dt
                continue
            if gh.state == "scared":
                gh.sc -= dt
                if gh.sc <= 0:
                    gh.state = "normal"
            if not gh.moving:
                self.ghost_choose(gh)
            self.move(gh, dt, self.ghost_speed(gh), self.ghost_choose)
        ax, ay = pos(self.pac)
        for gh in self.ghosts:
            bx, by = pos(gh)
            if math.hypot(ax - bx, ay - by) < 0.6:
                if gh.state == "scared":
                    self.chain += 1
                    pts = 200 * 2 ** (self.chain - 1)
                    self.add_score(pts)
                    gh.state = "eaten"
                    self.pops.append({"x": bx, "y": by, "txt": str(pts), "life": 1.0})
                elif gh.state == "normal":
                    self.lives -= 1
                    self.mode = "dying"
                    self.dying_t = 0.0
                    break

    def set_dir(self, d):
        p = self.pac
        if p.moving and p.dir and d[0] == -p.dir[0] and d[1] == -p.dir[1]:
            reverse(p)
            p.dir = d
        p.want = d

    # ----- update -----
    def update(self, dt):
        self.t += dt
        for p in self.pops:
            p["life"] -= dt
        self.pops = [p for p in self.pops if p["life"] > 0]
        if self.mode == "ready":
            self.ready_t -= dt
            if self.ready_t <= 0:
                self.mode = "play"
        elif self.mode == "play":
            self.step_play(dt)
        elif self.mode == "dying":
            self.dying_t += dt
            if self.dying_t > 1.6:
                if self.lives <= 0:
                    self.mode = "over"
                else:
                    self.reset_positions()
                    self.mode = "ready"
                    self.ready_t = 1.6
        elif self.mode == "clear":
            self.clear_t -= dt
            if self.clear_t <= 0:
                self.level += 1
                self.new_level()

    # ----- menus / buttons -----
    def set_menu(self):
        self.mode = "menu"
        self.new_pellets()
        self.reset_positions()

    def go_menu(self):
        self.set_menu()

    def pause(self):
        if self.mode in ("play", "ready"):
            self.prev_mode = self.mode
            self.mode = "pause"
        elif self.mode == "pause":
            self.mode = self.prev_mode

    def cycle_viz(self):
        self.viz = (self.viz + 1) % 3

    # ----- drawing -----
    def build_maze(self):
        s = pygame.Surface((BW, BH))
        s.fill(BG)

        def wl(x, y):
            return 0 <= x < COLS and 0 <= y < ROWS and MAP[y][x] == "#"

        for y in range(ROWS):
            for x in range(COLS):
                if MAP[y][x] != "#":
                    continue
                X, Y = x * C, y * C
                pygame.draw.rect(s, (12, 18, 60), (X, Y, C, C))
                if y > 0 and not wl(x, y - 1):
                    pygame.draw.line(s, WALL, (X, Y), (X + C, Y), 3)
                if y < ROWS - 1 and not wl(x, y + 1):
                    pygame.draw.line(s, WALL, (X, Y + C - 1), (X + C, Y + C - 1), 3)
                if x > 0 and not wl(x - 1, y):
                    pygame.draw.line(s, WALL, (X, Y), (X, Y + C), 3)
                if x < COLS - 1 and not wl(x + 1, y):
                    pygame.draw.line(s, WALL, (X + C - 1, Y), (X + C - 1, Y + C), 3)
        pygame.draw.line(s, (255, 155, 213), (9 * C, 8 * C + C // 2), (10 * C, 8 * C + C // 2), 3)
        return s

    def draw_pac(self, s):
        px, py = pos(self.pac)
        cx, cy, r = px * C + C / 2, py * C + C / 2, C * 0.43
        a = 0.06 + 0.26 * abs(math.sin(self.t * 14))
        if not self.pac.moving and self.mode != "dying":
            a = 0.12
        if self.mode == "dying":
            a = min(1.0, self.dying_t / 1.2)
        d = self.pac.dir or (1, 0)
        rot = math.atan2(d[1], d[0])
        if self.mode == "dying":
            rot = -math.pi / 2
        pts = [(cx, cy)]
        steps = 24
        start, end = a * math.pi, (2 - a) * math.pi
        for i in range(steps + 1):
            ang = rot + start + (end - start) * i / steps
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        pygame.draw.polygon(s, YELLOW, pts)

    def draw_ghost(self, s, gh):
        gx, gy = pos(gh)
        cx = gx * C + C / 2
        cy = gy * C + C / 2 + (math.sin(self.t * 6 + gh.i) * 3 if gh.delay > 0 else 0)
        r = C * 0.42
        scared = gh.state == "scared"
        flash = scared and gh.sc < 2 and int(self.t * 6) % 2 == 1
        if gh.state != "eaten":
            col = (255, 255, 255) if flash else (37, 54, 255) if scared else gh.d["c"]
            pygame.draw.circle(s, col, (int(cx), int(cy - 2)), int(r))
            sw = int(self.t * 8) % 2
            pts = [(cx - r, cy - 2), (cx + r, cy - 2)]
            for i in range(7):
                x = cx + r - i * (2 * r / 6)
                yy = cy + r - (5 if (i + sw) % 2 == 0 else 0)
                pts.append((x, yy))
            pygame.draw.polygon(s, col, pts)
            if scared:
                ec = (208, 32, 32) if flash else (255, 255, 255)
                pygame.draw.circle(s, ec, (int(cx - 5), int(cy - 5)), 3)
                pygame.draw.circle(s, ec, (int(cx + 5), int(cy - 5)), 3)
                zz = [(cx - 8 + i * 4, cy + 5 + (-3 if i % 2 else 0)) for i in range(5)]
                pygame.draw.lines(s, ec, False, zz, 2)
                return
        d = gh.dir or (0, 0)
        for sgn in (-1, 1):
            ex, ey = cx + sgn * 5.5, cy - 4
            pygame.draw.ellipse(s, (255, 255, 255), (ex - 4.2, ey - 5.2, 8.4, 10.4))
            pygame.draw.circle(s, (27, 44, 255), (int(ex + d[0] * 2), int(ey + d[1] * 2.5)), 2)

    def draw_viz(self, s):
        if not self.viz:
            return
        ov = pygame.Surface((BW, BH), pygame.SRCALPHA)
        for gh in self.ghosts:
            if not gh.plan or gh.state in ("scared", "eaten"):
                continue
            col = gh.d["c"]
            if self.viz > 1:
                for n in gh.plan["order"]:
                    pygame.draw.rect(ov, col + (28,), ((n % COLS) * C + 3, (n // COLS) * C + 3, C - 6, C - 6))
            prev = None
            for n in gh.plan["path"]:
                p = ((n % COLS) * C + C // 2, (n // COLS) * C + C // 2)
                if prev and abs(p[0] - prev[0]) < 2 * C:
                    pygame.draw.line(ov, col + (190,), prev, p, 2)
                prev = p
        s.blit(ov, (0, 0))

    def text(self, surf, font, s, color, center=None, topleft=None):
        img = font.render(s, True, color)
        r = img.get_rect()
        if center:
            r.center = center
        if topleft:
            r.topleft = topleft
        surf.blit(img, r)
        return r

    def heart(self, surf, x, y, s, color):
        pygame.draw.circle(surf, color, (int(x - s * 0.5), int(y)), int(s * 0.62))
        pygame.draw.circle(surf, color, (int(x + s * 0.5), int(y)), int(s * 0.62))
        pygame.draw.polygon(surf, color, [(x - s * 1.08, y + s * 0.25), (x + s * 1.08, y + s * 0.25),
                                          (x, y + s * 1.45)])

    def view_rect(self):
        w, h = pygame.display.get_surface().get_size()
        sc = min(w / WIN_W, h / WIN_H)
        vw, vh = int(WIN_W * sc), int(WIN_H * sc)
        return (w - vw) // 2, (h - vh) // 2, vw, vh, sc

    def mouse_pos(self, pos=None):
        pos = pos or pygame.mouse.get_pos()
        ox, oy, vw, vh, sc = self.view_rect()
        return ((pos[0] - ox) / sc, (pos[1] - oy) / sc)

    def button(self, rect, label, cb, style="main"):
        mx, my = self.mouse_pos()
        hover = rect.collidepoint((mx, my))
        if style == "main":
            bg, fg = ((255, 232, 90) if hover else YELLOW), (16, 18, 43)
        else:
            bg, fg = ((50, 60, 130) if hover else (35, 42, 99)), WHITE
        pygame.draw.rect(self.screen, bg, rect, border_radius=10)
        self.text(self.screen, self.f_sm, label, fg, center=rect.center)
        self.buttons.append((rect, cb))

    def draw_overlay_bg(self):
        s = pygame.Surface((BW, BH), pygame.SRCALPHA)
        s.fill((4, 6, 26, 215))
        self.screen.blit(s, (0, HUD_H))

    def draw(self):
        self.buttons = []
        scr = self.screen
        scr.fill((11, 14, 28))

        # ---- board ----
        board = self.maze.copy()
        for y in range(ROWS):
            for x in range(COLS):
                v = self.pel[y][x]
                if not v:
                    continue
                c = (x * C + C // 2, y * C + C // 2)
                if v == 1:
                    pygame.draw.circle(board, (255, 226, 176), c, 3)
                else:
                    pygame.draw.circle(board, (255, 226, 176), c, int(6 + math.sin(self.t * 8) * 1.5))
        if self.mode != "menu":
            self.draw_viz(board)
        for gh in self.ghosts:
            if self.mode != "dying" or self.dying_t < 0.5:
                self.draw_ghost(board, gh)
        if not (self.mode == "dying" and self.dying_t > 1.25):
            self.draw_pac(board)
        for p in self.pops:
            self.text(board, self.f_sm, p["txt"], CYAN,
                      center=(int(p["x"] * C + C / 2), int(p["y"] * C + C / 2 - (1 - p["life"]) * 20)))
        if self.mode == "ready":
            self.text(board, self.f_mid, "READY!", YELLOW, center=(BW // 2, int(11.5 * C)))
        if self.mode == "clear":
            self.text(board, self.f_mid, "LEVEL CLEAR", CYAN, center=(BW // 2, int(11.5 * C)))
        scr.blit(board, (0, HUD_H))

        # ---- HUD ----
        cols = [(20, "SCORE", str(self.score)), (190, "LIVES", None), (370, "LEVEL", str(self.level)),
                (500, "BEST", str(self.best))]
        for x, lab, val in cols:
            self.text(scr, self.f_xs, lab, MUTED, topleft=(x, 10))
            if val is not None:
                self.text(scr, self.f_mid, val, WHITE, topleft=(x, 30))
            else:
                for i in range(START_LIVES):
                    col = (255, 59, 107) if i < self.lives else (60, 66, 110)
                    self.heart(scr, x + 9 + i * 26, 44, 7, col)

        # ---- bottom buttons (while playing) ----
        if self.mode in ("ready", "play", "pause", "dying", "clear"):
            label = "RESUME" if self.mode == "pause" else "PAUSE"
            self.button(pygame.Rect(20, HUD_H + BH + 10, 200, 44), label, self.pause, "alt")
            self.button(pygame.Rect(240, HUD_H + BH + 10, 200, 44), "EXIT", self.go_menu, "alt")

        # ---- overlays ----
        if self.mode == "menu":
            self.draw_overlay_bg()
            self.text(scr, self.f_big, "PAC-SEARCH", YELLOW, center=(BW // 2, HUD_H + 120))
            self.text(scr, self.f_sm, "Choose your level.", WHITE, center=(BW // 2, HUD_H + 190))
            for i in range(2):
                self.button(pygame.Rect(BW // 2 - 130, HUD_H + 240 + i * 70, 260, 52), "LEVEL %d" % (i + 1),
                            lambda n=i + 1: self.start_game(n))
            self.button(pygame.Rect(BW // 2 - 130, HUD_H + 240 + 2 * 70, 260, 52), "CONTROLS",
                        lambda: setattr(self, "mode", "help"), "alt")
            self.text(scr, self.f_sm, "Best score: %d" % self.best, MUTED, center=(BW // 2, HUD_H + 520))
        elif self.mode == "help":
            self.draw_overlay_bg()
            self.text(scr, self.f_big, "CONTROLS", YELLOW, center=(BW // 2, HUD_H + 80))
            lines = ["Arrow keys or WASD to move.",
                     "Eat every pellet to clear the level.",
                     "Big pellets make ghosts edible for a few seconds;",
                     "each ghost in a row is worth double the last.",
                     "P or Esc pauses. V shows/hides the ghost search view.",
                     "F11 = fullscreen.",
                     "You have five hearts. Touching a ghost costs one.",
                     "PAUSE and EXIT buttons are under the board."]
            for i, l in enumerate(lines):
                self.text(scr, self.f_sm, l, WHITE, center=(BW // 2, HUD_H + 150 + i * 34))
            self.button(pygame.Rect(BW // 2 - 130, HUD_H + 440, 260, 48), "BACK",
                        lambda: setattr(self, "mode", "menu"), "alt")
        elif self.mode == "pause":
            self.draw_overlay_bg()
            self.text(scr, self.f_big, "PAUSED", YELLOW, center=(BW // 2, HUD_H + 200))
            self.button(pygame.Rect(BW // 2 - 130, HUD_H + 260, 260, 48), "RESUME", self.pause)
            self.button(pygame.Rect(BW // 2 - 130, HUD_H + 322, 260, 48), "QUIT TO MENU", self.go_menu, "alt")
        elif self.mode == "over":
            self.draw_overlay_bg()
            self.text(scr, self.f_big, "GAME OVER", YELLOW, center=(BW // 2, HUD_H + 150))
            self.text(scr, self.f_sm, "Score %d    Best %d" % (self.score, self.best), WHITE,
                      center=(BW // 2, HUD_H + 215))
            self.text(scr, self.f_sm, "Reached level %d" % self.level, WHITE, center=(BW // 2, HUD_H + 245))
            self.button(pygame.Rect(BW // 2 - 130, HUD_H + 300, 260, 48), "PLAY AGAIN", lambda: self.start_game())
            self.button(pygame.Rect(BW // 2 - 130, HUD_H + 362, 260, 48), "MENU", self.go_menu, "alt")

        win = pygame.display.get_surface()
        win.fill((0, 0, 0))
        ox, oy, vw, vh, sc = self.view_rect()
        if (vw, vh) == (WIN_W, WIN_H):
            win.blit(self.screen, (ox, oy))
        else:
            win.blit(pygame.transform.smoothscale(self.screen, (vw, vh)), (ox, oy))
        pygame.display.flip()

    # ----- input -----
    def handle_event(self, e):
        if e.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for rect, cb in self.buttons:
                if rect.collidepoint(self.mouse_pos(e.pos)):
                    cb()
                    break
        elif e.type == pygame.KEYDOWN:
            k = e.key
            keymap = {pygame.K_UP: (0, -1), pygame.K_w: (0, -1), pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0),
                      pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1), pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0)}
            if k in keymap:
                if self.mode in ("play", "ready"):
                    self.set_dir(keymap[k])
            elif k in (pygame.K_p, pygame.K_ESCAPE):
                self.pause()
            elif k == pygame.K_F11:
                pygame.display.toggle_fullscreen()
            elif k == pygame.K_v:
                self.cycle_viz()
            elif k in (pygame.K_RETURN, pygame.K_SPACE) and self.mode in ("menu", "over"):
                self.start_game()

    def run(self):
        while True:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            for e in pygame.event.get():
                self.handle_event(e)
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    Game().run()