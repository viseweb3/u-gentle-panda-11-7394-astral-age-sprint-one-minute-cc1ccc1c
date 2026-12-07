#!/usr/bin/env python3
"""Astral Age Sprint — video generator (fresh, original, self-contained).

Renders a 60s vertical (720x1280, 24fps) 80s New Age space-magic fantasy
pilot entirely from code: procedural nebulae, chrome geometry, glowing
sigils, and one original hooded traveller who opens and closes the film.
No borrowed footage, art, music or characters. Audio is synthesized too
(Am9 synth pads + pentatonic plucks, generated with numpy).

Output: video.mp4 (H.264 + AAC) in this directory.
"""
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280
FPS = 24
DUR = 60.0
NFRAMES = int(DUR * FPS)
SCENE_LEN = 7.5
HERE = os.path.dirname(os.path.abspath(__file__))
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# 80s airbrush palette
INK = (8, 6, 26)
VIOLET = (150, 90, 255)
MAGENTA = (255, 80, 200)
PINK = (255, 120, 180)
CYAN = (80, 220, 255)
TEAL = (60, 255, 210)
GOLD = (255, 200, 90)
WHITE = (240, 244, 255)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgrad(w, h, top, bot):
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    t = np.linspace(0, 1, h)[:, None, None]
    top_a = np.array(top, dtype=np.float32)
    bot_a = np.array(bot, dtype=np.float32)
    arr[:] = (top_a + (bot_a - top_a) * t).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def glow_sprite(color, size=256):
    """Soft radial glow disc, RGBA."""
    s = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(s)
    for r in range(size // 2, 0, -2):
        a = int(255 * (1 - r / (size // 2)) ** 2)
        d.ellipse([size // 2 - r, size // 2 - r, size // 2 + r, size // 2 + r], fill=a)
    out = Image.new("RGBA", (size, size), color + (0,))
    out.putalpha(s)
    return out


GLOWS = {c: glow_sprite(c) for c in (MAGENTA, CYAN, GOLD, VIOLET, PINK, TEAL)}


def nebula(seed, top, bot, blobs):
    """Soft airbrushed nebula sky, rendered small then upscaled."""
    rng = random.Random(seed)
    sw, sh = 360, 640
    base = vgrad(sw, sh, top, bot)
    layer = Image.new("RGB", (sw, sh), (0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for _ in range(blobs):
        cx, cy = rng.uniform(0, sw), rng.uniform(0, sh)
        rx, ry = rng.uniform(40, 150), rng.uniform(25, 90)
        col = rng.choice([MAGENTA, VIOLET, CYAN, PINK, (90, 40, 160)])
        ld.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
    layer = layer.filter(ImageFilter.GaussianBlur(28))
    base = ImageChops.screen(base, layer)
    base = base.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1))
    return base.convert("RGB")


def make_stars(seed, n=170):
    rng = random.Random(seed)
    stars = []
    for _ in range(n):
        stars.append((
            rng.uniform(0, W), rng.uniform(0, H),
            rng.uniform(0.6, 2.4), rng.uniform(0.5, 4.0),
            rng.uniform(0, 6.28),
            rng.choice([WHITE, CYAN, GOLD, PINK]),
        ))
    return stars


def draw_stars(img, stars, t, alpha=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    for x, y, r, sp, ph, col in stars:
        b = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * sp + ph))
        a = int(235 * b * alpha)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))


def paste_glow(img, color, cx, cy, size, alpha=200):
    sprite = GLOWS.get(color)
    if sprite is None:
        sprite = GLOWS[color] = glow_sprite(color)
    g = sprite.resize((size, size), Image.BICUBIC)
    if alpha < 255:
        g = g.copy()
        g.putalpha(g.split()[3].point(lambda v: v * alpha // 255))
    img.alpha_composite(g, (int(cx - size / 2), int(cy - size / 2)))


def draw_sigil(d, cx, cy, r, ang, col, width=3):
    """Concentric glowing rings with radial ticks and rune dots."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col + (230,), width=width)
    d.ellipse([cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72],
              outline=col + (170,), width=2)
    for k in range(12):
        a = ang + k * math.pi / 6
        x1, y1 = cx + math.cos(a) * r * 0.86, cy + math.sin(a) * r * 0.86
        x2, y2 = cx + math.cos(a) * r, cy + math.sin(a) * r
        d.line([x1, y1, x2, y2], fill=col + (220,), width=3)
        if k % 3 == 0:
            x3, y3 = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55
            d.ellipse([x3 - 4, y3 - 4, x3 + 4, y3 + 4], fill=col + (230,))
    d.ellipse([cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16],
              outline=col + (255,), width=3)


def draw_hooded(d, img, x, ybase, s, rim=CYAN, staff=True, facing=1):
    """Original hooded traveller silhouette, rim-lit. ybase = feet."""
    bob = 0
    # cloak: flowing robe
    pts = [
        (x - 0.52 * s, ybase),
        (x - 0.42 * s, ybase - 1.55 * s),
        (x - 0.30 * s, ybase - 2.05 * s),
        (x - 0.16 * s, ybase - 2.28 * s),
        (x + 0.16 * s, ybase - 2.28 * s),
        (x + 0.30 * s, ybase - 2.05 * s),
        (x + 0.42 * s, ybase - 1.55 * s),
        (x + 0.52 * s, ybase),
    ]
    d.polygon(pts, fill=(10, 8, 28, 255))
    # hood
    d.ellipse([x - 0.34 * s, ybase - 2.62 * s, x + 0.34 * s, ybase - 1.98 * s],
              fill=(12, 9, 32, 255))
    # face void + faint star eyes
    d.ellipse([x - 0.20 * s, ybase - 2.50 * s, x + 0.20 * s, ybase - 2.12 * s],
              fill=(4, 3, 14, 255))
    d.ellipse([x - 0.09 * s, ybase - 2.38 * s, x - 0.03 * s, ybase - 2.32 * s],
              fill=CYAN + (255,))
    d.ellipse([x + 0.03 * s, ybase - 2.38 * s, x + 0.09 * s, ybase - 2.32 * s],
              fill=CYAN + (255,))
    # rim light on the lit side
    d.arc([x - 0.34 * s, ybase - 2.62 * s, x + 0.34 * s, ybase - 1.98 * s],
          -70, 60, fill=rim + (255,), width=4)
    d.line([x + 0.30 * s, ybase - 2.05 * s, x + 0.42 * s, ybase - 1.55 * s,
            x + 0.52 * s, ybase], fill=rim + (200,), width=3)
    if staff:
        sx = x + 0.62 * s * facing
        d.line([sx, ybase, sx + 0.10 * s * facing, ybase - 2.5 * s],
               fill=(40, 30, 70, 255), width=6)
        paste_glow(img, GOLD, sx + 0.10 * s * facing, ybase - 2.58 * s,
                   int(0.9 * s), alpha=220)
        d.ellipse([sx + 0.10 * s * facing - 0.11 * s, ybase - 2.69 * s,
                   sx + 0.10 * s * facing + 0.11 * s, ybase - 2.47 * s],
                  fill=GOLD + (255,))
    return bob


def ground(img, y, col_top, col_bot):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, y, W, H], fill=col_top + (255,))
    grad = vgrad(W, H - y, col_top, col_bot)
    img.paste(grad, (0, y))


# ---------------------------------------------------------------- scenes
SCENES = []


def scene(fn):
    SCENES.append(fn)
    return fn


@scene
def s0(img, t):
    """Opening grab: traveller before a giant ringed chrome planet."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS0, t * 2)
    # planet
    px, py, pr = W * 0.5, H * 0.30, 250
    paste_glow(img, MAGENTA, px, py, 800, alpha=210)
    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(150, 80, 195, 255))
    d.ellipse([px - pr, py - pr, px + pr, py + pr], outline=(255, 150, 220, 255), width=3)
    d.ellipse([px - pr * 0.55, py - pr * 0.75, px + pr * 0.45, py - pr * 0.15],
              fill=(215, 130, 235, 200))
    # rings
    for k, a in enumerate((110, 70, 40)):
        d.ellipse([px - pr * 1.7, py - 46 - k * 16, px + pr * 1.7, py + 46 + k * 16],
                  outline=(150, 230, 255, a + 90), width=5)
    ground(img, int(H * 0.72), (16, 8, 40), (6, 4, 18))
    paste_glow(img, CYAN, W * 0.5, H * 0.74, 420, alpha=120)
    draw_hooded(d, img, W * 0.5, H * 0.86, 150, rim=CYAN)
    return img


@scene
def s1(img, t):
    """Nebula drift + chrome comet streaking across."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS1, t * 2 + 3)
    paste_glow(img, PINK, W * 0.3 + t * 60, H * 0.30, 520, alpha=170)
    paste_glow(img, TEAL, W * 0.75 - t * 40, H * 0.62, 460, alpha=150)
    paste_glow(img, TEAL, W * 0.25, H * 0.55, 420, alpha=130)
    # comet
    cx = W * (0.12 + 0.76 * t)
    cy = H * (0.22 + 0.30 * t)
    for k in range(18):
        f = 1 - k / 18
        d.ellipse([cx - k * 16 - 11 * f, cy + k * 10 - 11 * f,
                   cx - k * 16 + 11 * f, cy + k * 10 + 11 * f],
                  fill=(180, 240, 255, int(190 * f)))
    paste_glow(img, CYAN, cx, cy, 220, alpha=230)
    d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(240, 250, 255, 255))
    ground(img, int(H * 0.80), (12, 6, 34), (5, 3, 16))
    paste_glow(img, PINK, W * 0.72, H * 0.66, 320, alpha=130)
    return img


@scene
def s2(img, t):
    """Chrome pyramid temple under a rotating sigil."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS2, t * 2 + 1)
    paste_glow(img, VIOLET, W * 0.5, H * 0.28, 500, alpha=160)
    draw_sigil(d, W * 0.5, H * 0.24, 92 + 10 * math.sin(t * 4), t * 0.9, GOLD)
    # pyramid: three chrome facets
    ax, ay = W * 0.5, H * 0.34
    bx, by = W * 0.12, H * 0.72
    cx, cy = W * 0.88, H * 0.72
    mx, my = W * 0.5, H * 0.72
    d.polygon([(ax, ay), (bx, by), (mx, my)], fill=(70, 80, 140, 255))
    d.polygon([(ax, ay), (mx, my), (cx, cy)], fill=(150, 170, 230, 255))
    d.polygon([(ax, ay), (bx, by), (cx, cy)], outline=(220, 240, 255, 255), width=3)
    d.line([ax, ay, mx, my], fill=(240, 250, 255, 255), width=4)
    d.line([ax - 26, ay + 60, ax + 26, ay + 60], fill=(255, 120, 200, 220), width=3)
    ground(img, int(H * 0.72), (20, 10, 46), (7, 4, 20))
    # reflection glow
    paste_glow(img, CYAN, W * 0.5, H * 0.76, 380, alpha=110)
    draw_hooded(d, img, W * 0.82, H * 0.90, 92, rim=MAGENTA, staff=False)
    return img


@scene
def s3(img, t):
    """Crystal cavern: glowing shards, shafts of light."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS3, t * 2 + 5)
    paste_glow(img, MAGENTA, W * 0.55, H * 0.30, 620, alpha=150)
    paste_glow(img, CYAN, W * 0.18, H * 0.22, 420, alpha=120)
    # light shafts
    for k, x0 in enumerate((0.15, 0.45, 0.75)):
        a = int(58 + 14 * math.sin(t * 3 + k))
        d.polygon([(W * x0, 0), (W * x0 + 70, 0), (W * (x0 + 0.28), H),
                   (W * (x0 + 0.10), H)], fill=(150, 220, 255, a))
    shards = [
        (0.10, 0.98, 0.30, CYAN, 300), (0.30, 1.00, 0.42, MAGENTA, 380),
        (0.52, 0.99, 0.34, TEAL, 330), (0.72, 1.00, 0.46, VIOLET, 400),
        (0.90, 0.98, 0.28, PINK, 280),
    ]
    for fx, fy, fw, col, gh in shards:
        bx = W * fx
        by = H * fy
        top = by - gh - 30 * math.sin(t * 2 + fx * 9)
        d.polygon([(bx - fw * W / 2, by), (bx, top), (bx + fw * W / 2, by)],
                  fill=col + (255,))
        d.polygon([(bx - fw * W / 2, by), (bx, top), (bx + fw * W * 0.18, by)],
                  fill=(255, 255, 255, 90))
        d.line([bx, top, bx, by], fill=(255, 255, 255, 200), width=3)
        paste_glow(img, col, bx, top + 40, 200, alpha=140)
    ground(img, int(H * 0.94), (14, 8, 36), (5, 3, 14))
    return img


@scene
def s4(img, t):
    """Sigil portal: the traveller reaches toward concentric rings."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS4, t * 2 + 2)
    cx, cy = W * 0.5, H * 0.42
    pulse = 1 + 0.06 * math.sin(t * 5)
    paste_glow(img, GOLD, cx, cy, int(560 * pulse), alpha=190)
    paste_glow(img, MAGENTA, cx, cy, int(320 * pulse), alpha=160)
    draw_sigil(d, cx, cy, int(190 * pulse), t * 1.2, GOLD, width=4)
    draw_sigil(d, cx, cy, int(120 / pulse), -t * 1.6, CYAN, width=3)
    d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=(255, 240, 200, 255))
    ground(img, int(H * 0.74), (18, 8, 42), (6, 4, 18))
    draw_hooded(d, img, W * 0.5, H * 0.88, 128, rim=GOLD)
    return img


@scene
def s5(img, t):
    """Star road: twin moons, traveller walking the chrome dunes."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS5, t * 2 + 4)
    # twin moons
    for mx, my, mr, col in ((0.24, 0.20, 62, (235, 220, 255)),
                            (0.74, 0.14, 44, (255, 210, 160))):
        paste_glow(img, col, W * mx, H * my, int(mr * 4), alpha=130)
        d.ellipse([W * mx - mr, H * my - mr, W * mx + mr, H * my + mr],
                  fill=col + (255,))
        d.ellipse([W * mx - mr * 0.55, H * my - mr * 0.3,
                   W * mx - mr * 0.1, H * my + mr * 0.15], fill=(200, 190, 230, 120))
    # dune ridges
    for k, (y0, col) in enumerate(((0.66, (38, 22, 80)), (0.76, (28, 14, 60)),
                                   (0.86, (18, 10, 44)))):
        pts = [(0, H * y0)]
        for x in range(0, W + 60, 60):
            pts.append((x, H * y0 - 26 * math.sin(x / 130 + k * 2 + t * 0.4)))
        pts += [(W, H), (0, H)]
        d.polygon(pts, fill=col + (255,))
    # glowing path
    d.polygon([(W * 0.46, H), (W * 0.49, H * 0.66), (W * 0.51, H * 0.66),
               (W * 0.54, H)], fill=(255, 190, 90, 32))
    tx = W * (0.42 + 0.16 * t)
    ty = H * (0.88 - 0.02 * math.sin(t * 12))
    draw_hooded(d, img, tx, ty, 120, rim=GOLD)
    return img


@scene
def s6(img, t):
    """Convergence: staff raised, sigils orbit, light bursts."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS6, t * 2 + 6)
    cx, cy = W * 0.5, H * 0.44
    burst = 0.5 + 0.5 * math.sin(t * math.pi)  # swells mid-scene
    paste_glow(img, WHITE, cx, cy, int(420 + 600 * burst), alpha=int(140 + 140 * burst))
    paste_glow(img, MAGENTA, cx, cy, int(480 * (1 + 0.2 * burst)), alpha=170)
    # orbiting sigil dots
    for k in range(10):
        a = t * 2.2 + k * math.pi / 5
        ox, oy = cx + math.cos(a) * 210, cy + math.sin(a) * 150
        paste_glow(img, GOLD if k % 2 else CYAN, ox, oy, 64, alpha=210)
        d.ellipse([ox - 8, oy - 8, ox + 8, oy + 8], fill=(255, 255, 255, 255))
    draw_sigil(d, cx, cy, 150, t * 0.7, VIOLET)
    ground(img, int(H * 0.74), (18, 8, 44), (6, 4, 18))
    draw_hooded(d, img, W * 0.5, H * 0.88, 140, rim=WHITE)
    return img


@scene
def s7(img, t):
    """Finale callback: the traveller again, under twin moons — title."""
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(img, STARS7, t * 2)
    for mx, my, mr, col in ((0.20, 0.16, 54, (235, 220, 255)),
                            (0.80, 0.12, 38, (255, 210, 160))):
        paste_glow(img, col, W * mx, H * my, int(mr * 4), alpha=120)
        d.ellipse([W * mx - mr, H * my - mr, W * mx + mr, H * my + mr],
                  fill=col + (255,))
    paste_glow(img, MAGENTA, W * 0.5, H * 0.42, 620, alpha=150)
    draw_sigil(d, W * 0.5, H * 0.40, 120 + 8 * math.sin(t * 3), t * 0.5, GOLD)
    ground(img, int(H * 0.70), (16, 8, 40), (6, 4, 18))
    draw_hooded(d, img, W * 0.5, H * 0.84, 158, rim=CYAN)
    # title, fading in during the first half of the scene
    a = min(1.0, t * 2.5)
    title = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    td = ImageDraw.Draw(title)
    f_big = ImageFont.truetype(SERIF_B, 92)
    f_small = ImageFont.truetype(SANS, 30)
    tw = td.textlength("ASTRAL AGE", font=f_big)
    td.text(((W - tw) / 2, 10), "ASTRAL AGE", font=f_big, fill=(255, 214, 120, 255))
    sub = "EPISODE I  ·  THE HOODED TRAVELLER"
    sw = td.textlength(sub, font=f_small)
    td.text(((W - sw) / 2, 150), sub, font=f_small, fill=(190, 235, 255, 255))
    glow = title.filter(ImageFilter.GaussianBlur(6))
    layer = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    layer.alpha_composite(glow)
    layer.alpha_composite(title)
    layer.putalpha(layer.split()[3].point(lambda v: int(v * a)))
    img.alpha_composite(layer, (0, int(H * 0.86) - 60))
    return img


# Precomputed per-scene skies and starfields
BG = [
    nebula(11, (10, 6, 30), (40, 12, 70), 7),
    nebula(22, (8, 6, 28), (48, 14, 74), 9),
    nebula(33, (12, 8, 36), (30, 10, 60), 6),
    nebula(44, (6, 5, 26), (36, 10, 58), 7),
    nebula(55, (10, 6, 32), (52, 16, 70), 8),
    nebula(66, (8, 6, 30), (44, 12, 64), 7),
    nebula(77, (12, 7, 34), (56, 14, 76), 8),
    nebula(88, (10, 6, 30), (46, 12, 68), 7),
]
STARS0 = make_stars(101, 190)
STARS1 = make_stars(102, 170)
STARS2 = make_stars(103, 150)
STARS3 = make_stars(104, 90)
STARS4 = make_stars(105, 180)
STARS5 = make_stars(106, 200)
STARS6 = make_stars(107, 190)
STARS7 = make_stars(108, 180)

# vignette
_vig = Image.new("L", (W, H), 0)
_vd = ImageDraw.Draw(_vig)
_vd.ellipse([-W * 0.25, -H * 0.20, W * 1.25, H * 1.20], fill=255)
_vig = _vig.filter(ImageFilter.GaussianBlur(90))
VIGNETTE = Image.merge("RGBA", (
    Image.new("L", (W, H), 0), Image.new("L", (W, H), 0),
    Image.new("L", (W, H), 0), _vig.point(lambda v: (255 - v) // 3)))


def render_frame(fi):
    t_global = fi / FPS
    si = min(7, int(t_global // SCENE_LEN))
    t = (t_global - si * SCENE_LEN) / SCENE_LEN
    img = BG[si].copy().convert("RGBA")
    # slow push-in: crop a slightly smaller window that drifts
    z = 1.0 + 0.03 * t
    cw, ch = int(W / z), int(H / z)
    ox = int((W - cw) * (0.5 + 0.1 * math.sin(fi / 240 + si)))
    oy = int((H - ch) * (0.5 + 0.1 * math.cos(fi / 300 + si)))
    img = img.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BICUBIC)
    img = SCENES[si](img, t)
    img.alpha_composite(VIGNETTE)
    return img.convert("RGB")


def make_audio(path):
    sr = 44100
    n = int(sr * DUR)
    t = np.arange(n) / sr
    # Am9 pad: A2 E3 G3 B3 C4, slow swell
    freqs = [110.0, 164.81, 196.0, 246.94, 261.63]
    pad = np.zeros(n)
    for k, f in enumerate(freqs):
        lfo = 0.75 + 0.25 * np.sin(2 * np.pi * (0.05 + 0.02 * k) * t + k)
        pad += lfo * np.sin(2 * np.pi * f * t + 0.3 * k)
        pad += 0.4 * lfo * np.sin(2 * np.pi * f * 2 * t)
    pad *= 0.10 * (0.6 + 0.4 * np.sin(2 * np.pi * t / DUR * 2 - 0.6) ** 2)
    # pentatonic plucks, one every 0.5 s, cycling A C D E G
    scale = [220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25]
    pluck = np.zeros(n)
    step = 0
    for start in np.arange(0.5, DUR - 0.5, 0.5):
        f = scale[step % len(scale)]
        step += 1 if step % 3 else 2
        i0 = int(start * sr)
        ln = int(0.9 * sr)
        tt = np.arange(ln) / sr
        env = np.exp(-tt * 4.5)
        pluck[i0:i0 + ln] += env * (np.sin(2 * np.pi * f * tt)
                                    + 0.3 * np.sin(2 * np.pi * f * 2 * tt))
    pluck *= 0.22
    # soft sub pulse, one per 2 s
    sub = np.zeros(n)
    for start in np.arange(0, DUR, 2.0):
        i0 = int(start * sr)
        ln = int(0.7 * sr)
        tt = np.arange(ln) / sr
        sub[i0:i0 + ln] += np.exp(-tt * 3) * np.sin(2 * np.pi * 55 * tt)
    sub *= 0.30
    mix = pad + pluck + sub
    mix /= np.max(np.abs(mix)) * 1.05
    # gentle fade in/out
    fade = np.minimum(1, np.arange(n) / (sr * 1.5))
    fade = np.minimum(fade, (n - np.arange(n)) / (sr * 2.0))
    mix *= np.clip(fade, 0, 1)
    stereo = np.stack([mix, mix], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def main():
    video_only = os.path.join(HERE, "video_only.mp4")
    audio_wav = os.path.join(HERE, "audio.wav")
    out_mp4 = os.path.join(HERE, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-crf", "22", "-preset", "medium", "-movflags", "+faststart",
           video_only]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(NFRAMES):
        proc.stdin.write(render_frame(fi).tobytes())
        if fi % 240 == 0:
            print(f"frame {fi}/{NFRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit("ffmpeg video encode failed")
    make_audio(audio_wav)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video_only, "-i", audio_wav,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                    "-shortest", out_mp4], check=True)
    os.remove(video_only)
    os.remove(audio_wav)
    print("WROTE", out_mp4, os.path.getsize(out_mp4), "bytes")


if __name__ == "__main__":
    main()
