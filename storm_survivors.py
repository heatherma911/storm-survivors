import math
import random
from array import array
import pygame

pygame.mixer.pre_init(22050, -16, 1, 512)  # small sound buffer, so sounds play right away
pygame.init()

# ---------- Settings (try changing these!) ----------

WIDTH, HEIGHT = 800, 600
TOP_BAR = 40                     # info bar at the top of the window
FPS = 60                         # frames per second

NUM_BOTS = 5                     # how many computer players
FIGHTER_RADIUS = 14              # size of every player
MAX_HEALTH = 100
PLAYER_SPEED = 3.2
BOT_SPEED = 2.2

BULLET_SPEED = 9
BULLET_DAMAGE = 10
PLAYER_SHOOT_DELAY = 15          # frames between your shots (15 = 4 shots a second)
BOT_SHOOT_DELAY = (40, 75)       # bots wait a random number of frames between shots
BOT_AIM_WOBBLE = 0.18            # how badly bots aim (0 = perfect aim)
BOT_SIGHT = 320                  # how far bots can see you, in pixels

WALLS_PER_ROUND = 10             # how many walls you can build each round
WALL_HEALTH = 50                 # a wall breaks after 5 hits (5 x BULLET_DAMAGE)
WALL_LENGTH, WALL_THICKNESS = 56, 12

ZONE_RADII = [520, 330, 210, 120, 60, 20, 0]  # safe zone size in each stage (ends at 0, so every round ends)
ZONE_WAIT_SECONDS = 8            # time before the storm moves in
ZONE_SHRINK_SECONDS = 6          # time it takes to shrink to the next size
STORM_DAMAGE = 12                # health lost per second while outside the safe zone

PICKUPS_AT_START = 5             # pickups lying on the field when the round starts
PICKUP_SPAWN_SECONDS = 8         # a new pickup appears this often
MAX_PICKUPS = 8                  # never more than this many on the field at once
HEALTH_PACK_HEAL = 30            # health you get from a health pack
WALL_CRATE_WALLS = 3             # walls you get from a wall crate
PICKUP_SIZE = 18                 # how big a pickup is, in pixels
BOT_HEAL_AT = 60                 # bots go looking for health packs below this health

SOUND_ON = True                  # set to False for a quiet game
SHAKE_FRAMES = 10                # how long the screen shakes when you get hit
SHAKE_STRENGTH = 5               # how far it shakes, in pixels
FLASH_FRAMES = 6                 # how long a fighter flashes white when hit
KILL_FEED_SECONDS = 4            # how long a kill feed message stays on screen
YOU_MARKER_SECONDS = 3           # at the start, an arrow points at you for this long

# Colors (red, green, blue)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (150, 150, 160)
RED = (239, 68, 68)
YELLOW = (255, 215, 0)
GREEN = (34, 197, 94)
BAR_COLOR = (12, 14, 26)
GRASS_LIGHT = (86, 150, 70)
GRASS_DARK = (64, 122, 54)
STORM_COLOR = (150, 50, 230, 140)   # purple, partly see-through
PLAYER_COLOR = (59, 130, 246)
BOT_COLORS = [(245, 158, 11), (239, 68, 68), (168, 85, 247), (236, 72, 153), (20, 184, 166)]
BOT_NAMES = ["Orange", "Red", "Purple", "Pink", "Teal"]   # shown in the kill feed
BULLET_COLOR = (255, 240, 120)
WOOD = (181, 130, 74)
WOOD_DARK = (110, 72, 36)

ARENA = pygame.Rect(0, TOP_BAR, WIDTH, HEIGHT - TOP_BAR)   # where the game happens

# All the walls in the current round. Each wall is {"rect": ..., "health": ...}
walls = []
# All the pickups lying on the field. Each pickup is {"kind": "health" or "walls", "x": ..., "y": ...}
pickups = []
# Little sparks flying out when a bullet hits something. Each is {"x", "y", "dx", "dy", "life", "color"}
particles = []
# Messages like "Orange eliminated Pink". Each is {"text": ..., "timer": ..., "you": True/False}
kill_feed = []
# Screen shake: how many frames it still has to shake
effects = {"shake": 0}

window = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Storm Survivors")
clock = pygame.time.Clock()

big_font = pygame.font.SysFont(None, 72)
font = pygame.font.SysFont(None, 32)
small_font = pygame.font.SysFont(None, 24)


# ---------- Sound effects ----------
# The sounds are made by the program itself (simple beeps and noise), so no sound files are needed.

def make_sound(start_pitch, end_pitch, milliseconds, volume, noise=False):
    """A beep that slides from start_pitch to end_pitch and fades out. noise=True makes a 'kshh' sound."""
    mixer = pygame.mixer.get_init()
    if not mixer or mixer[1] != -16:
        return None  # no sound card, or a format we don't handle: play without sound
    rate, _, channels = mixer
    count = int(rate * milliseconds / 1000)
    samples = array("h")
    phase = 0.0
    for i in range(count):
        t = i / count  # goes from 0 to 1 during the sound
        phase += (start_pitch + (end_pitch - start_pitch) * t) / rate
        wave = random.uniform(-1, 1) if noise else (1 if phase % 1 < 0.5 else -1)
        value = int(wave * volume * (1 - t) * 32767)
        samples.extend([value] * channels)
    return pygame.mixer.Sound(buffer=samples.tobytes())


sounds = {}
try:
    sounds = {
        "shoot": make_sound(900, 300, 70, 0.25),
        "bot_shoot": make_sound(700, 250, 60, 0.08),
        "hit": make_sound(0, 0, 80, 0.3, noise=True),
        "wall": make_sound(0, 0, 60, 0.15, noise=True),
        "eliminated": make_sound(500, 80, 400, 0.3),
        "pickup": make_sound(500, 1200, 150, 0.25),
    }
except pygame.error:
    pass  # sound didn't work on this computer: play without it


def play_sound(name):
    if SOUND_ON and sounds.get(name) is not None:
        sounds[name].play()


# ---------- Effects: particles and kill feed ----------

def make_sparks(x, y, color, count=6):
    for _ in range(count):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(1, 3.5)
        particles.append({"x": x, "y": y, "dx": math.cos(angle) * speed, "dy": math.sin(angle) * speed,
                          "life": random.randint(12, 22), "color": color})


def update_particles():
    for s in particles[:]:
        s["x"] += s["dx"]
        s["y"] += s["dy"]
        s["dx"] *= 0.9  # slow down
        s["dy"] *= 0.9
        s["life"] -= 1
        if s["life"] <= 0:
            particles.remove(s)


def add_to_kill_feed(text, about_you):
    kill_feed.append({"text": text, "timer": KILL_FEED_SECONDS * FPS, "you": about_you})
    del kill_feed[:-4]  # keep only the 4 newest messages


def draw_kill_feed():
    y = TOP_BAR + 8
    for msg in kill_feed:
        msg["timer"] -= 1
        surface = small_font.render(msg["text"], True, YELLOW if msg["you"] else WHITE)
        box = surface.get_rect(topright=(WIDTH - 10, y)).inflate(12, 6)
        back = pygame.Surface(box.size, pygame.SRCALPHA)
        back.fill((0, 0, 0, 140))
        window.blit(back, box)
        window.blit(surface, surface.get_rect(center=box.center))
        y += box.height + 4
    kill_feed[:] = [msg for msg in kill_feed if msg["timer"] > 0]


# ---------- Drawing helpers ----------

def make_grass():
    """The ground: grass with darker patches. Made once, then reused.
    SRCALPHA makes every pixel solid (on Macs, text over it would show as boxes otherwise)."""
    grass = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    grass.fill(GRASS_LIGHT)
    rng = random.Random(7)  # same pattern every time
    for _ in range(140):
        x, y = rng.randrange(WIDTH), rng.randrange(HEIGHT)
        pygame.draw.circle(grass, GRASS_DARK, (x, y), rng.randint(3, 10))
    return grass


grass = make_grass()


def draw_text(text, text_font, color, y):
    """Draw text centered left-to-right, at height y."""
    surface = text_font.render(text, True, color)
    window.blit(surface, surface.get_rect(center=(WIDTH / 2, y)))


def draw_health_bar(x, y, width, health):
    pygame.draw.rect(window, (60, 20, 20), (x, y, width, 5))
    filled = width * max(0, health) / MAX_HEALTH
    color = GREEN if health > 50 else YELLOW if health > 25 else RED
    pygame.draw.rect(window, color, (x, y, filled, 5))


def draw_fighter(f):
    x, y = int(f["x"]), int(f["y"])
    # the gun, pointing where the fighter aims
    gx = x + math.cos(f["angle"]) * (FIGHTER_RADIUS + 8)
    gy = y + math.sin(f["angle"]) * (FIGHTER_RADIUS + 8)
    pygame.draw.line(window, (40, 40, 50), (x, y), (gx, gy), 6)
    # the body (white for a moment after being hit)
    pygame.draw.circle(window, WHITE if f["flash"] > 0 else f["color"], (x, y), FIGHTER_RADIUS)
    pygame.draw.circle(window, (30, 30, 40), (x, y), FIGHTER_RADIUS, 2)
    if f["player"]:
        pygame.draw.circle(window, WHITE, (x, y), FIGHTER_RADIUS + 3, 2)  # white ring = you
    draw_health_bar(x - 16, y - FIGHTER_RADIUS - 12, 32, f["health"])


def draw_you_marker(p, frame):
    """At the start of a round: a bouncing "YOU" arrow and a pulsing ring, so you can find yourself."""
    x, y = int(p["x"]), int(p["y"])
    pulse = math.sin(frame * 0.25)                   # goes up and down between -1 and 1
    pygame.draw.circle(window, YELLOW, (x, y), int(FIGHTER_RADIUS + 9 + pulse * 3), 3)
    tip_y = y - FIGHTER_RADIUS - 22 + int(pulse * 3)  # the arrow tip, just above the health bar
    if tip_y < ARENA.top + 40:                       # too close to the top: put it below you instead
        tip_y = y + FIGHTER_RADIUS + 14 - int(pulse * 4)
        arrow = [(x, tip_y), (x - 9, tip_y + 12), (x + 9, tip_y + 12)]
        label_y = tip_y + 24
    else:
        arrow = [(x, tip_y), (x - 9, tip_y - 12), (x + 9, tip_y - 12)]
        label_y = tip_y - 24
    pygame.draw.polygon(window, YELLOW, arrow)
    pygame.draw.polygon(window, BLACK, arrow, 2)
    label = font.render("YOU", True, YELLOW)
    outline = font.render("YOU", True, BLACK)
    rect = label.get_rect(center=(x, label_y))
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):  # black edge so it shows up on any color
        window.blit(outline, rect.move(ox, oy))
    window.blit(label, rect)


def draw_wall(w):
    """A wooden wall made of planks. It gets cracks as it is damaged."""
    r = w["rect"]
    pygame.draw.rect(window, WOOD_DARK, r)
    pygame.draw.rect(window, WOOD, r.inflate(-4, -4))
    if r.width > r.height:  # lying sideways: planks side by side
        for x in range(r.left + 14, r.right - 2, 14):
            pygame.draw.line(window, WOOD_DARK, (x, r.top + 2), (x, r.bottom - 3))
    else:                   # standing up: planks on top of each other
        for y in range(r.top + 14, r.bottom - 2, 14):
            pygame.draw.line(window, WOOD_DARK, (r.left + 2, y), (r.right - 3, y))
    damage = 1 - w["health"] / WALL_HEALTH
    if damage > 0.3:
        pygame.draw.line(window, (60, 35, 15), r.topleft, r.center, 2)
    if damage > 0.6:
        pygame.draw.line(window, (60, 35, 15), r.center, r.bottomright, 2)
        pygame.draw.line(window, (60, 35, 15), r.midbottom, r.midright, 2)


def draw_pickup(item):
    """A health pack (white box with a red cross) or a wall crate (wooden box)."""
    r = pygame.Rect(0, 0, PICKUP_SIZE, PICKUP_SIZE)
    r.center = (int(item["x"]), int(item["y"]))
    if item["kind"] == "health":
        pygame.draw.rect(window, WHITE, r, border_radius=3)
        pygame.draw.rect(window, (30, 30, 40), r, 2, border_radius=3)
        pygame.draw.rect(window, RED, (r.centerx - 2, r.top + 4, 4, r.height - 8))
        pygame.draw.rect(window, RED, (r.left + 4, r.centery - 2, r.width - 8, 4))
    else:
        pygame.draw.rect(window, WOOD, r)
        pygame.draw.rect(window, WOOD_DARK, r, 2)
        pygame.draw.line(window, WOOD_DARK, r.topleft, r.bottomright, 2)
        pygame.draw.line(window, WOOD_DARK, r.topright, r.bottomleft, 2)


def draw_storm(zone):
    """Purple storm everywhere except inside the safe circle."""
    storm = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    storm.fill(STORM_COLOR)
    center = (int(zone["x"]), int(zone["y"]))
    pygame.draw.circle(storm, (0, 0, 0, 0), center, int(zone["r"]))  # cut out the safe zone
    window.blit(storm, (0, 0))
    pygame.draw.circle(window, WHITE, center, int(zone["r"]), 2)
    # Thin ring: where the safe zone will go next
    if zone["next"] is not None and not zone["shrinking"]:
        nx, ny, nr = zone["next"]
        pygame.draw.circle(window, (230, 230, 255), (int(nx), int(ny)), int(nr), 1)


def draw_top_bar(players_left, health, walls_left, zone):
    pygame.draw.rect(window, BAR_COLOR, (0, 0, WIDTH, TOP_BAR))
    window.blit(font.render(f"Players: {players_left}", True, WHITE), (12, 10))

    # Your health
    window.blit(font.render("Health", True, GRAY), (150, 10))
    pygame.draw.rect(window, (60, 20, 20), (230, 14, 120, 12))
    pygame.draw.rect(window, GREEN if health > 25 else RED, (230, 14, 120 * max(0, health) / MAX_HEALTH, 12))

    # Walls you can still build
    window.blit(font.render(f"Walls: {walls_left}", True, WOOD if walls_left else RED), (380, 10))

    # Storm timer on the right
    if zone["next"] is None:
        text, color = "Final circle!", RED
    elif zone["shrinking"]:
        text, color = "Storm moving in!", RED
    else:
        text, color = f"Storm in {math.ceil(zone['timer'] / FPS)}s", YELLOW
    surface = font.render(text, True, color)
    window.blit(surface, (WIDTH - surface.get_width() - 12, 10))


# ---------- The safe zone (storm) ----------

def new_zone():
    x, y = ARENA.center
    zone = {"x": x, "y": y, "r": ZONE_RADII[0], "stage": 0,
            "timer": ZONE_WAIT_SECONDS * FPS, "shrinking": False}
    plan_next_zone(zone)
    return zone


def plan_next_zone(zone):
    """Pick where the next, smaller safe zone will be. It is always inside the current one."""
    stage = zone["stage"] + 1
    if stage >= len(ZONE_RADII):
        zone["next"] = None  # this is the final circle
        return
    new_r = ZONE_RADII[stage]
    max_move = max(0, zone["r"] - new_r) * 0.6
    nx, ny = zone["x"], zone["y"]
    for _ in range(50):
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(0, max_move)
        tx, ty = zone["x"] + math.cos(angle) * dist, zone["y"] + math.sin(angle) * dist
        if ARENA.inflate(-60, -60).collidepoint(tx, ty):
            nx, ny = tx, ty
            break
    zone["start"] = (zone["x"], zone["y"], zone["r"])
    zone["next"] = (nx, ny, new_r)


def update_zone(zone):
    if zone["next"] is None:
        return
    zone["timer"] -= 1
    if not zone["shrinking"]:
        if zone["timer"] <= 0:
            zone["shrinking"] = True
            zone["timer"] = ZONE_SHRINK_SECONDS * FPS
    else:
        t = 1 - zone["timer"] / (ZONE_SHRINK_SECONDS * FPS)  # goes from 0 to 1 while shrinking
        sx, sy, sr = zone["start"]
        nx, ny, nr = zone["next"]
        zone["x"], zone["y"], zone["r"] = sx + (nx - sx) * t, sy + (ny - sy) * t, sr + (nr - sr) * t
        if zone["timer"] <= 0:
            zone["stage"] += 1
            zone["shrinking"] = False
            zone["timer"] = ZONE_WAIT_SECONDS * FPS
            plan_next_zone(zone)


def in_safe_zone(f, zone):
    return math.hypot(f["x"] - zone["x"], f["y"] - zone["y"]) <= zone["r"]


# ---------- Pickups ----------

def spawn_pickup(zone):
    """Drop a new pickup at a random free spot inside the safe zone."""
    kind = random.choice(["health", "health", "walls"])  # health packs are more common
    for _ in range(50):
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(0, zone["r"] * 0.85)
        x, y = zone["x"] + math.cos(angle) * dist, zone["y"] + math.sin(angle) * dist
        rect = pygame.Rect(0, 0, PICKUP_SIZE, PICKUP_SIZE)
        rect.center = (int(x), int(y))
        if ARENA.inflate(-40, -40).contains(rect) and not any(rect.colliderect(w["rect"]) for w in walls):
            pickups.append({"kind": kind, "x": x, "y": y})
            return


def collect_pickups(f):
    """Pick up anything the fighter is standing on."""
    for item in pickups[:]:
        if math.hypot(item["x"] - f["x"], item["y"] - f["y"]) > FIGHTER_RADIUS + PICKUP_SIZE / 2:
            continue
        if item["kind"] == "health" and f["health"] < MAX_HEALTH:
            f["health"] = min(MAX_HEALTH, f["health"] + HEALTH_PACK_HEAL)
            pickups.remove(item)
            if f["player"]:
                play_sound("pickup")
        elif item["kind"] == "walls" and f["player"]:  # bots don't build walls, so they leave crates alone
            f["walls"] += WALL_CRATE_WALLS
            pickups.remove(item)
            play_sound("pickup")


def nearest_health_pack(f, zone):
    """The closest health pack inside the safe zone, or None."""
    packs = [item for item in pickups if item["kind"] == "health"
             and math.hypot(item["x"] - zone["x"], item["y"] - zone["y"]) < zone["r"] - 20]
    if not packs:
        return None
    return min(packs, key=lambda item: math.hypot(item["x"] - f["x"], item["y"] - f["y"]))


# ---------- Fighters (you and the bots) ----------

def make_fighter(x, y, color, name, is_player):
    return {"x": x, "y": y, "health": MAX_HEALTH, "color": color, "name": name, "player": is_player, "flash": 0,
            "angle": 0.0, "cooldown": 0, "goal": None, "strafe": 1, "eliminations": 0,
            "target": None, "walls": WALLS_PER_ROUND, "detour": 0, "detour_dir": (0, 0)}


def spawn_fighters():
    """You plus the bots, placed at random spots not too close to each other."""
    fighters = []
    colors = [PLAYER_COLOR] + BOT_COLORS
    names = ["You"] + BOT_NAMES
    for i in range(NUM_BOTS + 1):
        for _ in range(200):
            x = random.randint(ARENA.left + 60, ARENA.right - 60)
            y = random.randint(ARENA.top + 60, ARENA.bottom - 60)
            if all(math.hypot(x - f["x"], y - f["y"]) > 160 for f in fighters):
                break
        name = names[i] if i < len(names) else f"Bot {i}"
        fighters.append(make_fighter(x, y, colors[i % len(colors)], name, is_player=(i == 0)))
    return fighters


def keep_in_arena(f):
    f["x"] = max(ARENA.left + FIGHTER_RADIUS, min(ARENA.right - FIGHTER_RADIUS, f["x"]))
    f["y"] = max(ARENA.top + FIGHTER_RADIUS, min(ARENA.bottom - FIGHTER_RADIUS, f["y"]))


def touches_wall(x, y):
    """Would a fighter standing at (x, y) overlap a wall?"""
    for w in walls:
        r = w["rect"]
        closest_x = max(r.left, min(x, r.right))   # the point of the wall closest to (x, y)
        closest_y = max(r.top, min(y, r.bottom))
        if math.hypot(x - closest_x, y - closest_y) < FIGHTER_RADIUS:
            return True
    return False


def move_by(f, dx, dy):
    """Move a fighter, sliding along walls instead of going through them.
    Returns True if the fighter could move at all."""
    stuck_already = touches_wall(f["x"], f["y"])  # never trap someone already touching a wall
    moved = False
    if stuck_already or not touches_wall(f["x"] + dx, f["y"]):
        f["x"] += dx
        moved = moved or dx != 0
    if stuck_already or not touches_wall(f["x"], f["y"] + dy):
        f["y"] += dy
        moved = moved or dy != 0
    keep_in_arena(f)
    return moved


def move_toward(f, tx, ty, speed):
    """Walk toward (tx, ty), or away from it if speed is negative. Walks around walls."""
    dx, dy = tx - f["x"], ty - f["y"]
    dist = math.hypot(dx, dy)
    if dist <= 1:
        return
    sign = 1 if speed > 0 else -1
    mx, my = dx / dist * sign, dy / dist * sign   # the way we want to go
    step = abs(speed)

    if f["detour"] > 0 and not touches_wall(f["x"] + mx * step * 2, f["y"] + my * step * 2):
        f["detour"] = 0  # the way is clear again
    elif f["detour"] == 0 and touches_wall(f["x"] + mx * step, f["y"] + my * step):
        # A wall is in the way: walk sideways along it for up to 2 seconds
        f["detour"] = 2 * FPS
        f["detour_dir"] = (-my * f["strafe"], mx * f["strafe"])

    if f["detour"] > 0:
        f["detour"] -= 1
        sx, sy = f["detour_dir"]
        start_x, start_y = f["x"], f["y"]
        move_by(f, sx * step, sy * step)
        if math.hypot(f["x"] - start_x, f["y"] - start_y) < step * 0.5:
            f["detour_dir"] = (-sx, -sy)  # blocked this way too (edge of the field): turn around
            f["strafe"] *= -1
    else:
        move_by(f, mx * step, my * step)


def place_wall(p, fighters):
    """Build a wall in front of p, across the direction p's gun points."""
    if p["walls"] <= 0:
        return
    distance = FIGHTER_RADIUS + 20
    cx = p["x"] + math.cos(p["angle"]) * distance
    cy = p["y"] + math.sin(p["angle"]) * distance
    if abs(math.cos(p["angle"])) > abs(math.sin(p["angle"])):
        rect = pygame.Rect(0, 0, WALL_THICKNESS, WALL_LENGTH)   # aiming left/right: wall stands up
    else:
        rect = pygame.Rect(0, 0, WALL_LENGTH, WALL_THICKNESS)   # aiming up/down: wall lies sideways
    rect.center = (int(cx), int(cy))
    if not ARENA.contains(rect):
        return  # no room at the edge of the field
    if any(rect.colliderect(w["rect"]) for w in walls):
        return  # there is already a wall here
    for f in fighters:  # don't build on top of anyone
        closest_x = max(rect.left, min(f["x"], rect.right))
        closest_y = max(rect.top, min(f["y"], rect.bottom))
        if math.hypot(f["x"] - closest_x, f["y"] - closest_y) < FIGHTER_RADIUS:
            return
    walls.append({"rect": rect, "health": WALL_HEALTH})
    p["walls"] -= 1


def shoot(f, angle, bullets):
    # Bullets start at the shooter's center, so they still hit someone standing right on top of you
    bullets.append({"x": f["x"], "y": f["y"],
                    "dx": math.cos(angle) * BULLET_SPEED,
                    "dy": math.sin(angle) * BULLET_SPEED,
                    "owner": f})


def nearest_enemy(p, fighters):
    """The closest other fighter, or None if nobody is left."""
    enemies = [f for f in fighters if f is not p]
    if not enemies:
        return None
    return min(enemies, key=lambda f: math.hypot(f["x"] - p["x"], f["y"] - p["y"]))


def update_player(p, fighters, bullets):
    keys = pygame.key.get_pressed()
    dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
    dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
    if dx or dy:
        length = math.hypot(dx, dy)  # so moving diagonally isn't faster
        move_by(p, dx / length * PLAYER_SPEED, dy / length * PLAYER_SPEED)

    # Auto-aim: point the gun at the nearest enemy, or the way you walk if nobody is around
    p["target"] = nearest_enemy(p, fighters)
    if p["target"] is not None:
        p["angle"] = math.atan2(p["target"]["y"] - p["y"], p["target"]["x"] - p["x"])
    elif dx or dy:
        p["angle"] = math.atan2(dy, dx)

    # Press or hold SPACE to shoot
    if keys[pygame.K_SPACE] and p["cooldown"] <= 0:
        shoot(p, p["angle"], bullets)
        p["cooldown"] = PLAYER_SHOOT_DELAY
        play_sound("shoot")


def update_bot(bot, fighters, zone, bullets):
    # Find the closest other fighter the bot can see
    target, target_dist = None, BOT_SIGHT
    for other in fighters:
        if other is not bot:
            d = math.hypot(other["x"] - bot["x"], other["y"] - bot["y"])
            if d < target_dist:
                target, target_dist = other, d

    dist_to_center = math.hypot(bot["x"] - zone["x"], bot["y"] - zone["y"])
    if dist_to_center > zone["r"] - 25:
        # Near the storm: run to safety first
        move_toward(bot, zone["x"], zone["y"], BOT_SPEED)
    elif target is not None:
        # Fight: get closer, back off, or circle around the target
        if target_dist > 180:
            move_toward(bot, target["x"], target["y"], BOT_SPEED)
        elif target_dist < 110:
            move_toward(bot, target["x"], target["y"], -BOT_SPEED)
        else:
            if random.random() < 0.01:
                bot["strafe"] *= -1  # sometimes switch direction
            side_x = -(target["y"] - bot["y"]) / target_dist * bot["strafe"]
            side_y = (target["x"] - bot["x"]) / target_dist * bot["strafe"]
            if not move_by(bot, side_x * BOT_SPEED * 0.8, side_y * BOT_SPEED * 0.8):
                bot["strafe"] *= -1  # bumped into a wall: go the other way
    elif bot["health"] < BOT_HEAL_AT and nearest_health_pack(bot, zone) is not None:
        # Hurt and nobody around: go get a health pack
        pack = nearest_health_pack(bot, zone)
        move_toward(bot, pack["x"], pack["y"], BOT_SPEED)
        bot["angle"] = math.atan2(pack["y"] - bot["y"], pack["x"] - bot["x"])
    else:
        # Nobody around: wander to a random spot inside the safe zone
        goal = bot["goal"]
        if goal is None or math.hypot(goal[0] - bot["x"], goal[1] - bot["y"]) < 10 \
                or math.hypot(goal[0] - zone["x"], goal[1] - zone["y"]) > zone["r"] * 0.8:
            angle = random.uniform(0, 2 * math.pi)
            dist = random.uniform(0, zone["r"] * 0.7)
            bot["goal"] = goal = (zone["x"] + math.cos(angle) * dist, zone["y"] + math.sin(angle) * dist)
        move_toward(bot, goal[0], goal[1], BOT_SPEED * 0.7)
        bot["angle"] = math.atan2(goal[1] - bot["y"], goal[0] - bot["x"])
    keep_in_arena(bot)

    if target is not None:
        bot["angle"] = math.atan2(target["y"] - bot["y"], target["x"] - bot["x"])
        if bot["cooldown"] <= 0:
            shoot(bot, bot["angle"] + random.uniform(-BOT_AIM_WOBBLE, BOT_AIM_WOBBLE), bullets)
            bot["cooldown"] = random.randint(*BOT_SHOOT_DELAY)
            play_sound("bot_shoot")


def update_bullets(bullets, fighters):
    for b in bullets[:]:
        b["x"] += b["dx"]
        b["y"] += b["dy"]
        if not ARENA.collidepoint(b["x"], b["y"]):
            bullets.remove(b)
            continue
        hit_wall = None
        for w in walls:
            if w["rect"].collidepoint(b["x"], b["y"]):
                hit_wall = w
                break
        if hit_wall is not None:
            make_sparks(b["x"], b["y"], WOOD, 4)
            play_sound("wall")
            hit_wall["health"] -= BULLET_DAMAGE
            if hit_wall["health"] <= 0:
                walls.remove(hit_wall)
            bullets.remove(b)
            continue
        for f in fighters:
            if f is not b["owner"] and f["health"] > 0 \
                    and math.hypot(f["x"] - b["x"], f["y"] - b["y"]) < FIGHTER_RADIUS:
                f["health"] -= BULLET_DAMAGE
                f["flash"] = FLASH_FRAMES
                make_sparks(b["x"], b["y"], f["color"])
                play_sound("hit")
                if f["player"]:
                    effects["shake"] = SHAKE_FRAMES
                if f["health"] <= 0:
                    b["owner"]["eliminations"] += 1
                    eliminated(f, f"{b['owner']['name']} eliminated {victim_name(f)}",
                               f["player"] or b["owner"]["player"])
                bullets.remove(b)
                break


def victim_name(f):
    """'you' instead of 'You' at the end of a message, like "Orange eliminated you"."""
    return "you" if f["player"] else f["name"]


def eliminated(f, message, about_you):
    """Someone just ran out of health: a big burst of sparks, a sound, and a kill feed message."""
    make_sparks(f["x"], f["y"], f["color"], 20)
    play_sound("eliminated")
    add_to_kill_feed(message, about_you)


# ---------- Screens ----------

def wait_for_key():
    """Wait for a key. Returns True for SPACE (play), False for Q or closing the window (quit)."""
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    return True
                if event.key in (pygame.K_q, pygame.K_ESCAPE):
                    return False
        clock.tick(30)


def start_screen():
    window.blit(grass, (0, 0))
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((20, 10, 40, 180))
    window.blit(shade, (0, 0))
    draw_text("STORM SURVIVORS", big_font, (200, 160, 255), 110)
    draw_text("Move: arrow keys or WASD", font, WHITE, 210)
    draw_text("Shoot: SPACE (you aim at the nearest enemy)", font, WHITE, 245)
    draw_text(f"Build a wall: E  ({WALLS_PER_ROUND} walls each round)", font, WOOD, 280)
    draw_text("Stay inside the circle - the purple storm hurts!", font, WHITE, 315)
    draw_text(f"Walk over pickups: health packs heal {HEALTH_PACK_HEAL}, crates give +{WALL_CRATE_WALLS} walls",
              font, GREEN, 350)
    draw_text(f"Be the last one standing out of {NUM_BOTS + 1} players", font, YELLOW, 400)
    draw_text("Press SPACE to start    Q to quit", small_font, GRAY, 470)
    pygame.display.update()
    return wait_for_key()


def end_screen(won, place, eliminations):
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 170))
    window.blit(shade, (0, 0))
    if won:
        draw_text("YOU SURVIVED!", big_font, YELLOW, 220)
        draw_text("You are the last one standing!", font, WHITE, 290)
    elif place == 1:
        draw_text("IT'S A TIE!", big_font, YELLOW, 220)
        draw_text("The last players went down at the same time", font, WHITE, 290)
    else:
        draw_text("ELIMINATED", big_font, RED, 220)
        draw_text(f"You placed #{place} of {NUM_BOTS + 1}", font, WHITE, 290)
    draw_text(f"Eliminations: {eliminations}", font, WHITE, 330)
    draw_text("Press SPACE to play again    Q to quit", small_font, GRAY, 420)
    pygame.display.update()
    return wait_for_key()


# ---------- The game ----------

def play_game():
    """Play one round. Returns (won, place, eliminations), or None if the window was closed."""
    fighters = spawn_fighters()
    player = fighters[0]
    bullets = []
    zone = new_zone()
    walls.clear()  # no walls left over from the last round
    pickups.clear()
    for _ in range(PICKUPS_AT_START):
        spawn_pickup(zone)
    pickup_timer = PICKUP_SPAWN_SECONDS * FPS
    particles.clear()
    kill_feed.clear()
    effects["shake"] = 0
    frame = 0  # counts up every frame of the round

    while True:
        clock.tick(FPS)
        frame += 1
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN and event.key == pygame.K_e:
                place_wall(player, fighters)

        update_zone(zone)
        pickup_timer -= 1
        if pickup_timer <= 0:
            pickup_timer = PICKUP_SPAWN_SECONDS * FPS
            if len(pickups) < MAX_PICKUPS:
                spawn_pickup(zone)
        for f in fighters:
            f["cooldown"] -= 1
            f["flash"] -= 1
            if f["player"]:
                update_player(f, fighters, bullets)
            else:
                update_bot(f, fighters, zone, bullets)
            collect_pickups(f)
            if not in_safe_zone(f, zone) and f["health"] > 0:
                f["health"] -= STORM_DAMAGE / FPS
                if f["health"] <= 0:
                    eliminated(f, f"The storm got {victim_name(f)}", f["player"])
        update_bullets(bullets, fighters)
        update_particles()

        # Remove anyone who is out of health
        fighters = [f for f in fighters if f["health"] > 0]

        # Draw everything
        window.blit(grass, (0, 0))
        for w in walls:
            draw_wall(w)
        for item in pickups:
            draw_pickup(item)
        draw_storm(zone)
        for b in bullets:
            pygame.draw.circle(window, BULLET_COLOR, (int(b["x"]), int(b["y"])), 3)
        for f in fighters:
            draw_fighter(f)
        for s in particles:
            pygame.draw.circle(window, s["color"], (int(s["x"]), int(s["y"])), 2)
        # Red ring around the enemy you are aiming at
        target = player["target"]
        if player["health"] > 0 and target is not None and target["health"] > 0:
            pygame.draw.circle(window, RED, (int(target["x"]), int(target["y"])), FIGHTER_RADIUS + 6, 3)
        if frame < YOU_MARKER_SECONDS * FPS and player["health"] > 0:
            draw_you_marker(player, frame)
        # Screen shake: draw the whole field again a few pixels to the side
        if effects["shake"] > 0:
            effects["shake"] -= 1
            picture = window.copy()
            window.fill(BLACK)
            window.blit(picture, (random.randint(-SHAKE_STRENGTH, SHAKE_STRENGTH),
                                  random.randint(-SHAKE_STRENGTH, SHAKE_STRENGTH)))
        draw_kill_feed()
        draw_top_bar(len(fighters), player["health"], player["walls"], zone)
        pygame.display.flip()

        # Did the round end?
        if player["health"] <= 0:
            return False, len(fighters) + 1, player["eliminations"]
        if len(fighters) == 1:
            return True, 1, player["eliminations"]


def main():
    if not start_screen():
        pygame.quit()
        return
    while True:
        result = play_game()
        if result is None:  # window was closed
            break
        if not end_screen(*result):
            break
    pygame.quit()


main()
