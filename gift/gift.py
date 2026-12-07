import cv2
import numpy as np
import pygame
import math
import random
import os
import sys

# --- Settings ---
IMAGE_PATH = "couple.png"
SONG_PATH = "song.mp3"
SONG_START_SECOND = 0.0   # Agar song kisi khaas second (e.g. 35.0) se chalana ho to yahan likh dein

# Internal HD Canvas Size (Design hamesha crisp rahega)
W, H = 720, 900

if not os.path.exists(IMAGE_PATH):
    print(f"Error: '{IMAGE_PATH}' nahi mili! Image ko isi folder mein 'couple.png' ke naam se save karein.")
    sys.exit(1)

# --- 1. Load & Process Real Human Silhouette with OpenCV ---
raw = cv2.imread(IMAGE_PATH, cv2.IMREAD_GRAYSCALE)

target_h = 650
scale = target_h / raw.shape[0]
new_w = int(raw.shape[1] * scale)
if new_w > W - 80:
    scale = (W - 80) / raw.shape[1]
    new_w = int(raw.shape[1] * scale)
    target_h = int(raw.shape[0] * scale)

resized = cv2.resize(raw, (new_w, target_h), interpolation=cv2.INTER_AREA)

canvas_gray = np.zeros((H, W), dtype=np.uint8)
ox = (W - new_w) // 2
oy = 175
canvas_gray[oy:oy + target_h, ox:ox + new_w] = resized

_, binary = cv2.threshold(canvas_gray, 180, 255, cv2.THRESH_BINARY)

contours_raw, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
contours = []
for c in contours_raw:
    if len(c) > 25:
        pts = [(int(p[0][0]), int(p[0][1])) for p in c]
        pts.append(pts[0])
        contours.append(pts)

contours.sort(key=len, reverse=True)
ROSE_CENTER = (W // 2 + 10, oy + int(target_h * 0.30))

# --- 2. Initialize Flexible Pygame Window & Background Music ---
pygame.init()
pygame.mixer.init()

# Auto-detect screen size taake har laptop/monitor par fit khule
display_info = pygame.display.Info()
init_h = min(840, int(display_info.current_h * 0.85))
init_w = int(init_h * (W / H))

is_fullscreen = False
windowed_size = (init_w, init_h)
screen = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
pygame.display.set_caption("I Had No Words, So I Gave You A Rose 🌹")

# Virtual HD canvas jahan sab kuch draw ho kar smoothly scale hoga
canvas = pygame.Surface((W, H))
clock = pygame.time.Clock()

music_muted = False
has_song = os.path.exists(SONG_PATH)

def play_song(fade_ms=2000):
    if has_song:
        pygame.mixer.music.load(SONG_PATH)
        pygame.mixer.music.set_volume(0.0 if music_muted else 0.6)
        pygame.mixer.music.play(-1, start=SONG_START_SECOND, fade_ms=fade_ms)

if has_song:
    play_song(fade_ms=2000)
else:
    print("Tip: Background music ke liye apna MP3 song isi folder mein 'song.mp3' ke naam se rakhein.")


# --- Pre-render Cosmic Nebula Background ---
def create_background():
    bg = pygame.Surface((W, H))
    for y in range(H):
        t = y / H
        r = int(5 + 18 * (t ** 1.6))
        g = int(4 + 9 * (t ** 1.8))
        b = int(15 + 34 * math.sin(t * math.pi * 0.85))
        pygame.draw.line(bg, (r, g, b), (0, y), (W, y))

    nebula = pygame.Surface((W, H), pygame.SRCALPHA)
    for cx, cy, rad, col in [
        (W // 2, H // 2 + 30, 360, (145, 70, 220, 24)),
        (W // 2 - 130, H // 2 - 90, 250, (230, 85, 165, 18)),
        (W // 2 + 140, H // 2 + 130, 260, (70, 135, 230, 20)),
    ]:
        for r in range(rad, 0, -10):
            alpha = int(col[3] * (1 - r / rad))
            pygame.draw.circle(nebula, (col[0], col[1], col[2], alpha), (cx, cy), r)
    bg.blit(nebula, (0, 0))
    return bg


# --- Pre-render Smooth Gradient-Filled Human Silhouette ---
def create_filled_surfaces(bin_mask):
    smooth_alpha = cv2.GaussianBlur(bin_mask, (3, 3), 0)

    y_norm = np.linspace(0, 1, H)[:, None]
    x_norm = np.linspace(0, 1, W)[None, :]
    mix = np.clip(y_norm * 0.75 + x_norm * 0.25, 0, 1)

    r = np.where(mix < 0.5, 245 + (165 - 245) * (mix * 2), 165 + (100 - 165) * ((mix - 0.5) * 2))
    g = np.where(mix < 0.5, 145 + (118 - 145) * (mix * 2), 118 + (178 - 118) * ((mix - 0.5) * 2))
    b = np.where(mix < 0.5, 235 + (250 - 235) * (mix * 2), 250 + (240 - 250) * ((mix - 0.5) * 2))

    rgba = np.dstack([r, g, b, smooth_alpha]).astype(np.uint8)
    filled_surf = pygame.image.frombuffer(rgba.tobytes(), (W, H), "RGBA").convert_alpha()

    white_rgba = np.dstack([
        np.full((H, W), 255, dtype=np.uint8),
        np.full((H, W), 255, dtype=np.uint8),
        np.full((H, W), 255, dtype=np.uint8),
        smooth_alpha
    ])
    mask_surf = pygame.image.frombuffer(white_rgba.tobytes(), (W, H), "RGBA").convert_alpha()
    return filled_surf, mask_surf


# --- Particle Classes ---
class Star:
    def __init__(self):
        self.x = random.uniform(0, W)
        self.y = random.uniform(0, H)
        self.r = random.uniform(0.7, 2.2)
        self.phase = random.uniform(0, math.pi * 2)
        self.speed = random.uniform(1.2, 3.6)

    def draw(self, surf, t):
        alpha = int(65 + 190 * (0.5 + 0.5 * math.sin(t * self.speed + self.phase)))
        pygame.draw.circle(surf, (238, 222, 255, alpha), (int(self.x), int(self.y)), int(self.r))


class Petal:
    def __init__(self):
        self.reset(random_y=True)

    def reset(self, random_y=False):
        self.x = random.uniform(0, W)
        self.y = random.uniform(0, H) if random_y else random.uniform(-60, -10)
        self.vx = random.uniform(-0.35, 0.45)
        self.vy = random.uniform(0.55, 1.35)
        self.size = random.uniform(4, 7.5)
        self.angle = random.uniform(0, math.pi * 2)
        self.spin = random.uniform(-0.04, 0.04)
        self.alpha = random.randint(85, 175)

    def update_and_draw(self, surf):
        self.x += self.vx + math.sin(self.angle) * 0.4
        self.y += self.vy
        self.angle += self.spin
        if self.y > H + 20:
            self.reset()
        ps = pygame.Surface((20, 20), pygame.SRCALPHA)
        pygame.draw.ellipse(ps, (255, 125, 190, self.alpha), (4, 6, int(self.size * 1.5), int(self.size)))
        rot = pygame.transform.rotate(ps, math.degrees(self.angle))
        surf.blit(rot, (self.x - rot.get_width() // 2, self.y - rot.get_height() // 2))


class Spark:
    def __init__(self, x, y):
        self.x, self.y = x, y
        ang = random.uniform(0, math.pi * 2)
        spd = random.uniform(0.5, 2.3)
        self.vx = math.cos(ang) * spd
        self.vy = math.sin(ang) * spd
        self.life = 1.0

    def update_and_draw(self, surf):
        self.x += self.vx
        self.y += self.vy
        self.life -= 0.038
        if self.life > 0:
            a = int(255 * self.life)
            pygame.draw.circle(surf, (255, 225, 255, a), (int(self.x), int(self.y)), max(1, int(2.5 * self.life)))


def draw_glow_text(surf, text, font, y, alpha, color=(255, 245, 255), glow_col=(205, 130, 255)):
    if alpha <= 0:
        return
    txt = font.render(text, True, color)
    txt.set_alpha(int(alpha))
    glow = font.render(text, True, glow_col)
    glow.set_alpha(int(alpha * 0.35))
    x = W // 2 - txt.get_width() // 2
    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-3, -3), (3, 3)]:
        surf.blit(glow, (x + dx, y + dy))
    surf.blit(txt, (x, y))


# --- Setup Assets ---
bg_surf = create_background()
filled_sil, sil_mask = create_filled_surfaces(binary)
stars = [Star() for _ in range(130)]
petals = [Petal() for _ in range(26)]
sparks = []

font_main = pygame.font.SysFont("georgia", 42)
font_italic = pygame.font.SysFont("georgia", 44, italic=True)

start_ticks = pygame.time.get_ticks()

# --- Main Loop ---
while True:
    clock.tick(60)
    t = (pygame.time.get_ticks() - start_ticks) / 1000.0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.VIDEORESIZE and not is_fullscreen:
            windowed_size = (max(300, event.w), max(380, event.h))
            screen = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if is_fullscreen:
                    is_fullscreen = False
                    screen = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
                else:
                    pygame.quit()
                    sys.exit()
            elif event.key in (pygame.K_f, pygame.K_F11):  # F or F11: Fullscreen Toggle
                is_fullscreen = not is_fullscreen
                if is_fullscreen:
                    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                else:
                    screen = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
            elif event.key == pygame.K_r:  # R: Replay animation & song
                start_ticks = pygame.time.get_ticks()
                sparks.clear()
                play_song(fade_ms=1500)
            elif event.key == pygame.K_m:  # M: Mute / Unmute song
                music_muted = not music_muted
                if has_song:
                    pygame.mixer.music.set_volume(0.0 if music_muted else 0.6)

    # --- Draw Everything onto Internal HD Canvas ---
    canvas.blit(bg_surf, (0, 0))

    # Stars & Petals
    fx_layer = pygame.Surface((W, H), pygame.SRCALPHA)
    for s in stars:
        s.draw(fx_layer, t)
    for p in petals:
        p.update_and_draw(fx_layer)
    pygame.draw.line(fx_layer, (195, 165, 255, 55), (85, oy + target_h + 6), (W - 85, oy + target_h + 6), 2)
    canvas.blit(fx_layer, (0, 0))

    # Step 1: Progressive Realistic Outline Drawing (0.5s -> 5.8s)
    draw_progress = max(0.0, min(1.0, (t - 0.5) / 5.3))
    outline_alpha = 1.0 if t < 5.9 else max(0.22, 1.0 - (t - 5.9) * 0.45)

    # Step 2: Expanding Gradient Fill from Rose (5.7s -> 8.3s)
    if t > 5.7:
        rev_t = min(1.0, (t - 5.7) / 2.6)
        eased = 1 - (1 - rev_t) ** 3
        radius = int(eased * 680)
        if radius > 0:
            temp = filled_sil.copy()
            cmask = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.circle(cmask, (255, 255, 255, 255), ROSE_CENTER, radius)
            temp.blit(cmask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            canvas.blit(temp, (0, 0))

            if rev_t < 1.0:
                ring = pygame.Surface((W, H), pygame.SRCALPHA)
                pygame.draw.circle(ring, (255, 195, 255, int(150 * (1 - rev_t))), ROSE_CENTER, radius, 3)
                canvas.blit(ring, (0, 0))

    # Step 3: Light Shimmer Sweep (8.3s onwards, repeats every 5.5s)
    if t > 8.3:
        cycle = (t - 8.3) % 5.5
        if cycle < 1.8:
            sx = int(-200 + (W + 400) * (cycle / 1.8))
            shimmer = pygame.Surface((W, H), pygame.SRCALPHA)
            poly = [(sx, 0), (sx + 95, 0), (sx - 115, H), (sx - 210, H)]
            pygame.draw.polygon(shimmer, (255, 255, 255, 115), poly)
            shimmer.blit(sil_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            canvas.blit(shimmer, (0, 0))

    # Draw Glowing Outlines on Top
    if draw_progress > 0 and outline_alpha > 0:
        glow_layer = pygame.Surface((W, H), pygame.SRCALPHA)
        for pts in contours:
            count = max(2, int(len(pts) * draw_progress))
            sub = pts[:count]
            pygame.draw.lines(glow_layer, (210, 145, 255, int(90 * outline_alpha)), False, sub, 5)
            pygame.draw.lines(glow_layer, (255, 240, 255, int(245 * outline_alpha)), False, sub, 2)
            if 0.01 < draw_progress < 0.99:
                tip = sub[-1]
                pygame.draw.circle(glow_layer, (255, 255, 255, 255), tip, 4)
                if random.random() < 0.35:
                    sparks.append(Spark(tip[0], tip[1]))
        canvas.blit(glow_layer, (0, 0))

    # Update & Draw Sparks
    spark_layer = pygame.Surface((W, H), pygame.SRCALPHA)
    for sp in sparks[:]:
        sp.update_and_draw(spark_layer)
        if sp.life <= 0:
            sparks.remove(sp)
    canvas.blit(spark_layer, (0, 0))

    # Step 4: Quote Text Fade-In (8.4s onwards)
    a1 = max(0, min(255, (t - 8.4) * 160))
    a2 = max(0, min(255, (t - 9.6) * 160))
    y1 = 44 - int(min(1.0, max(0.0, (t - 8.4) / 1.2)) * 10)
    y2 = 100 - int(min(1.0, max(0.0, (t - 9.6) / 1.2)) * 10)

    draw_glow_text(canvas, "I Had No Words,", font_main, y1, a1)
    draw_glow_text(canvas, "So I Gave You A Rose.", font_italic, y2, a2, color=(255, 210, 240))

    # --- Scale Smoothly to Fit Any Window Size ---
    win_w, win_h = screen.get_size()
    scale_factor = min(win_w / W, win_h / H)
    draw_w = max(1, int(W * scale_factor))
    draw_h = max(1, int(H * scale_factor))

    screen.fill((5, 4, 15))  # Matching cosmic background color
    scaled = pygame.transform.smoothscale(canvas, (draw_w, draw_h))
    screen.blit(scaled, ((win_w - draw_w) // 2, (win_h - draw_h) // 2))

    pygame.display.flip()