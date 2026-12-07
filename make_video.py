#!/usr/bin/env python3
"""ASTRAL AGE - pilot generator.
Renders a 60s vertical 80s New Age space-magic fantasy pilot entirely in code:
nebula skies, chrome geometry, glowing runes, a hooded traveller who opens
and closes the piece, and a synthesized synth-pad score. No borrowed assets.
Output: video.mp4 (H.264 + AAC) beside this file.
"""
import math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, DUR = 540, 960, 15, 60
HERE = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(1984)

def font(size, bold=True):
    paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
             else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
             "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

# ---------- sky ----------
def nebula(palette, seed):
    """Layered value-noise nebula over a vertical gradient, plus stars."""
    r = np.random.default_rng(seed)
    y = np.linspace(0, 1, H)[:, None]
    top, mid, bot = [np.array(c, float) for c in palette[:3]]
    img = np.where(y < .55, top + (mid - top) * (y / .55),
                   mid + (bot - mid) * ((y - .55) / .45))
    img = np.tile(img[:, None, :], (1, W, 1))
    for scale, amp, tint in [(6, .55, palette[3]), (12, .4, palette[4]),
                             (24, .28, palette[3]), (48, .16, (255, 255, 255))]:
        small = r.random((scale * 2, scale)).astype(np.float32)
        up = np.array(Image.fromarray((small * 255).astype(np.uint8))
                      .resize((W, H), Image.BICUBIC), float) / 255.0
        up = np.clip((up - .45) * 2.2, 0, 1) ** 1.6
        img += up[:, :, None] * amp * np.array(tint, float)[None, None, :]
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(out)
    for _ in range(420):
        x, yy = rng.uniform(0, W), rng.uniform(0, H * .92)
        s = rng.choice([1, 1, 1, 2, 2, 3])
        c = rng.choice([(255, 255, 255), (190, 225, 255), (255, 225, 190)])
        d.ellipse([x, yy, x + s, yy + s], fill=c)
        if s == 3:
            d.line([x - 5, yy + 1, x + 8, yy + 1], fill=(160, 190, 230))
            d.line([x + 1, yy - 5, x + 1, yy + 8], fill=(160, 190, 230))
    return out

PALETTES = [
    [(8, 4, 38), (44, 16, 92), (10, 30, 66), (120, 60, 200), (30, 170, 220)],
    [(4, 10, 44), (16, 60, 96), (40, 10, 70), (40, 200, 210), (140, 80, 230)],
    [(26, 4, 48), (92, 20, 96), (16, 8, 54), (230, 90, 180), (90, 120, 255)],
    [(6, 16, 52), (20, 84, 110), (52, 22, 84), (60, 220, 190), (200, 120, 255)],
    [(30, 6, 60), (110, 30, 110), (10, 40, 80), (255, 140, 90), (120, 90, 255)],
    [(4, 14, 40), (24, 52, 104), (64, 20, 80), (90, 180, 255), (255, 170, 110)],
    [(10, 4, 44), (60, 18, 110), (8, 44, 70), (170, 90, 255), (60, 230, 200)],
    [(20, 10, 56), (120, 44, 90), (24, 60, 96), (255, 180, 90), (150, 110, 255)],
]
SKIES = [nebula(p, 100 + i) for i, p in enumerate(PALETTES)]

def glow(base, draw_fn, blur=9):
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    return Image.fromarray(np.clip(
        np.array(base, float) + np.array(layer.filter(
            ImageFilter.GaussianBlur(blur)), float) * 1.15, 0, 255).astype(np.uint8))

def chrome_text(img, xy, text, size, anchor="mm", tracking=6):
    """80s chrome lettering: dark outline, silver-blue gradient face."""
    f = font(size)
    tmp = Image.new("L", (W, size * 2), 0)
    d = ImageDraw.Draw(tmp)
    widths = [d.textlength(ch, font=f) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = (W - total) / 2
    for ch, wch in zip(text, widths):
        d.text((x, size), ch, font=f, fill=255, anchor="lm")
        x += wch + tracking
    grad = np.zeros((size * 2, W, 3), float)
    stops = [(0, (240, 248, 255)), (.42, (150, 190, 235)), (.5, (40, 60, 110)),
             (.58, (190, 225, 255)), (1, (90, 130, 200))]
    for yy in range(size * 2):
        t = yy / (size * 2)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                grad[yy, :, :] = np.array(c0) + (np.array(c1) - np.array(c0)) * (t - t0) / (t1 - t0)
    mask = np.array(tmp) / 255.0
    out = np.array(img, float)
    y0 = int(xy[1] - size)
    sl = out[y0:y0 + size * 2]
    out[y0:y0 + size * 2] = sl * (1 - mask[:, :, None]) + grad * mask[:, :, None]
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    x = (W - total) / 2
    for ch, wch in zip(text, widths):
        d.text((x, xy[1]), ch, font=f, anchor="lm",
               stroke_width=2, stroke_fill=(10, 16, 48))
        x += wch + tracking
    return img

# ---------- the traveller ----------
def traveller(d, cx, ground, hgt, cloak=(16, 12, 44), rim=(120, 220, 255),
              staff=True, raise_arm=0.0, walk=0.0):
    """Hooded traveller silhouette with a glowing rim and crystal staff."""
    u = hgt / 100.0
    bob = math.sin(walk * 6.28) * 1.6 * u if walk else 0
    top = ground - hgt + bob
    sway = math.sin(walk * 6.28) * 3 * u if walk else 0
    # cloak: flowing bell shape
    pts = [(cx - 26 * u + sway, ground), (cx - 15 * u, top + 34 * u),
           (cx - 11 * u, top + 12 * u), (cx, top - 2 * u),
           (cx + 11 * u, top + 12 * u), (cx + 15 * u, top + 34 * u),
           (cx + 26 * u - sway, ground),
           (cx + 10 * u, ground - 4 * u), (cx, ground - 1 * u),
           (cx - 10 * u, ground - 4 * u)]
    d.polygon(pts, fill=cloak)
    d.line(pts[:7], fill=rim, width=max(2, int(2.2 * u)))
    # hood + shadowed face + two star eyes
    d.ellipse([cx - 13 * u, top, cx + 13 * u, top + 30 * u], fill=cloak,
              outline=rim, width=max(2, int(2 * u)))
    d.ellipse([cx - 8.5 * u, top + 6 * u, cx + 8.5 * u, top + 26 * u],
              fill=(4, 2, 14))
    for sgn in (-1, 1):
        ex = cx + sgn * 4 * u
        d.ellipse([ex - 1.6 * u, top + 15 * u, ex + 1.6 * u, top + 18 * u],
                  fill=(190, 240, 255))
    # sash + clasp
    d.line([cx - 12 * u, top + 40 * u, cx + 12 * u, top + 52 * u],
           fill=(200, 90, 220), width=max(2, int(3.4 * u)))
    d.ellipse([cx - 3 * u, top + 33 * u, cx + 3 * u, top + 39 * u],
              fill=(255, 210, 110), outline=(255, 255, 255))
    if staff:
        hx = cx + 20 * u
        hy = top + 46 * u - raise_arm * 30 * u
        d.line([hx, ground - 2 * u, hx + raise_arm * 8 * u, hy - 34 * u],
               fill=(70, 50, 30), width=max(2, int(3 * u)))
        gx, gy = hx + raise_arm * 8 * u, hy - 40 * u
        d.polygon([(gx, gy - 11 * u), (gx + 6 * u, gy), (gx, gy + 11 * u),
                   (gx - 6 * u, gy)], fill=(140, 240, 255),
                  outline=(255, 255, 255))
    return top

def rune_glyph(d, x, y, s, seed, color):
    """Hand-drawn angular rune: a stem with seeded branch strokes."""
    r = random.Random(seed)
    d.line([x, y - s, x, y + s], fill=color, width=3)
    for _ in range(2 + seed % 2):
        yy = y - s + r.uniform(0, 1.4) * s
        d.line([x, yy, x + r.choice([-1, 1]) * s * .75,
                yy + r.choice([-1, 1]) * s * .6], fill=color, width=3)

def rune_ring(d, cx, cy, r, t, color=(140, 235, 255), size=26, n=16, spin=1):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=2)
    d.ellipse([cx - r * .84, cy - r * .84, cx + r * .84, cy + r * .84],
              outline=color, width=1)
    for i in range(n):
        a = t * spin + i * 2 * math.pi / n
        x, y = cx + math.cos(a) * r * .92, cy + math.sin(a) * r * .92
        rune_glyph(d, x, y, size * .42, i * 7 + 3, color)

def chrome_poly(d, pts, light=(225, 240, 255), mid=(110, 150, 205),
                dark=(38, 56, 104)):
    """Faceted chrome solid: fan triangles shaded by angle."""
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        a = math.atan2((p[1] + q[1]) / 2 - cy, (p[0] + q[0]) / 2 - cx)
        s = .5 + .5 * math.cos(a + 2.2)
        c = tuple(int(dark[k] + (light[k] - dark[k]) * s) for k in range(3))
        d.polygon([(cx, cy), p, q], fill=c)
    d.line(pts + [pts[0]], fill=(240, 250, 255), width=2)

def planet(d, cx, cy, r, c1, c2, ring=True, t=0):
    yy, xx = np.mgrid[-r:r, -r:r].astype(float)
    dist = np.sqrt(xx ** 2 + yy ** 2) / r
    light = np.clip(.62 - xx / r * .55 - yy / r * .25, .06, 1.15)
    bands = .92 + .08 * np.sin(yy / r * 9 + 1.3)
    base = np.array(c2, float)[None, None, :] + \
        (np.array(c1, float) - np.array(c2, float))[None, None, :] * \
        np.clip(1 - dist, 0, 1)[:, :, None]
    sprite = np.clip(base * light[:, :, None] * bands[:, :, None], 0, 255)
    alpha = np.clip((1 - dist) * r, 0, 1)
    img = d._image
    x0, y0 = int(cx - r), int(cy - r)
    region = np.array(img.crop((x0, y0, x0 + 2 * r, y0 + 2 * r)), float)
    if region.shape[:2] == sprite.shape[:2]:
        img.paste(Image.fromarray(np.clip(
            region * (1 - alpha[:, :, None]) + sprite * alpha[:, :, None],
            0, 255).astype(np.uint8)), (x0, y0))
    if ring:
        for k, col in enumerate([(255, 220, 170), (190, 225, 255), (255, 170, 220)]):
            rr = r * (1.45 + k * .22)
            d.arc([cx - rr, cy - rr * .30, cx + rr, cy + rr * .30], 8, 172,
                  fill=col, width=5 - k)
            d.arc([cx - rr, cy - rr * .30, cx + rr, cy + rr * .30], 188, 352,
                  fill=col, width=5 - k)

def ridge(d, base_y, color, seed, amp=70):
    r = random.Random(seed)
    pts = [(x, base_y - abs(math.sin(x / 61 + seed)) * amp - r.uniform(0, 26))
           for x in range(-20, W + 40, 36)]
    d.polygon(pts + [(W + 20, H), (-20, H)], fill=color)
    d.line(pts, fill=(150, 220, 255), width=2)
    return pts

def subtitle(img, text, y=872, size=25, color=(225, 242, 255)):
    d = ImageDraw.Draw(img)
    d.text((W / 2, y), text, font=font(size), fill=color, anchor="mm",
           stroke_width=3, stroke_fill=(6, 4, 28))
    return img

def particles(d, t, n=46, color=(170, 235, 255)):
    for i in range(n):
        x = (i * 137.5 + t * (14 + i % 5 * 6)) % (W + 40) - 20
        y = (i * 89.3 - t * (22 + i % 7 * 5)) % (H + 40) - 20
        s = 1 + i % 3
        d.ellipse([x, y, x + s, y + s], fill=color)

# ---------- eight acts, one per still ----------
def act1(t, gt):  # opening: traveller, ringed planet, title
    img = SKIES[0].copy(); d = ImageDraw.Draw(img)
    planet(d, 392, 300, 128, (255, 190, 150), (150, 80, 190), t=gt)
    planet(d, 96, 168, 34, (170, 230, 255), (70, 110, 200), ring=False)
    img = glow(img, lambda dd: rune_ring(dd, 270, 470, 150, gt * .25,
                                         (120, 225, 255), 24))
    d = ImageDraw.Draw(img)
    rune_ring(d, 270, 470, 150, gt * .25, (190, 245, 255), 26)
    ridge(d, 800, (12, 10, 44), 3, 90); ridge(d, 880, (8, 6, 32), 7, 60)
    traveller(d, 270, 878, 300)
    particles(d, gt)
    if t > .18:
        img = chrome_text(img, (270, 120), "ASTRAL AGE", 64)
        subtitle(img, "A  N E W   A G E   O D Y S S E Y", 178, 21,
                 (255, 214, 150))
    return subtitle(img, "She crossed the violet dark alone.", 920, 24)

def act2(t, gt):  # chrome gate of runes
    img = SKIES[1].copy(); d = ImageDraw.Draw(img)
    for sgn in (-1, 1):
        x = 270 + sgn * 168
        chrome_poly(d, [(x - 34, 850), (x - 26, 300), (x, 238), (x + 26, 300),
                        (x + 34, 850)])
    d.rectangle([86, 226, 454, 268], fill=(70, 100, 160),
                outline=(235, 248, 255), width=2)
    img = glow(img, lambda dd: (rune_ring(dd, 270, 520, 138, -gt * .3,
                                          (110, 255, 225), 26),
                                dd.ellipse([252, 502, 288, 538],
                                           fill=(190, 255, 245))))
    d = ImageDraw.Draw(img)
    rune_ring(d, 270, 520, 138, -gt * .3, (180, 255, 238), 28)
    ridge(d, 900, (8, 14, 40), 11, 44)
    traveller(d, 270 - 120 + 240 * t, 918, 215, walk=gt * .5)
    particles(d, gt, 36, (140, 255, 230))
    return subtitle(img, "The Gate of Runes was waking.", 920, 24)

def act3(t, gt):  # close-up: hood, star eyes, halo ring
    img = SKIES[2].copy()
    img = glow(img, lambda dd: rune_ring(dd, 270, 420, 238, gt * .18,
                                         (255, 170, 235), 34, n=20))
    d = ImageDraw.Draw(img)
    rune_ring(d, 270, 420, 238, gt * .18, (255, 205, 248), 36, n=20)
    planet(d, 452, 140, 46, (255, 170, 200), (140, 70, 180), ring=False)
    traveller(d, 270, 1010, 640, cloak=(20, 10, 52), rim=(255, 190, 240))
    particles(d, gt, 60, (255, 200, 245))
    img = chrome_text(img, (270, 108), "THE STARWITCH", 44)
    return subtitle(img, "Her eyes held two small stars.", 920, 24)

def act4(t, gt):  # floating chrome pyramids, bridge of light
    img = SKIES[3].copy(); d = ImageDraw.Draw(img)
    spots = [(110, 250, 86), (420, 200, 64), (300, 380, 52), (120, 520, 44),
             (440, 470, 74)]
    for i, (x, y, s) in enumerate(spots):
        bob = math.sin(gt * 1.4 + i * 1.7) * 12
        chrome_poly(d, [(x, y - s + bob), (x + s * .8, y + s * .55 + bob),
                        (x - s * .8, y + s * .55 + bob)])
    img = glow(img, lambda dd: dd.line([40, 838, 500, 838],
                                       fill=(150, 240, 255), width=7))
    d = ImageDraw.Draw(img)
    for x in range(60, 500, 44):
        d.line([x, 838, x - 14, 900], fill=(90, 170, 220), width=2)
    traveller(d, 90 + 360 * t, 840, 190, walk=gt * .55)
    particles(d, gt)
    return subtitle(img, "She walked the bridge of light.", 920, 24)

def act5(t, gt):  # vortex portal, staff raised
    img = SKIES[4].copy()
    def vortex(dd):
        for k in range(9):
            r = 40 + k * 30
            a0 = gt * (1.9 - k * .17) * 57 + k * 38
            dd.arc([270 - r, 400 - r, 270 + r, 400 + r], a0, a0 + 265,
                   fill=(255, 196 - k * 13, 110 + k * 17), width=11 - k // 2)
        for i in range(26):
            a = i * 2.4 + gt * .7
            rr = 70 + (i * 37) % 215
            x, y = 270 + math.cos(a) * rr, 400 + math.sin(a) * rr
            dd.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 232, 190))
        rune_ring(dd, 270, 400, 262, gt * .22, (255, 205, 140), 30, n=18)
    img = glow(img, vortex, 11)
    d = ImageDraw.Draw(img)
    rune_ring(d, 270, 400, 262, gt * .22, (255, 228, 175), 32, n=18)
    d.ellipse([238, 368, 302, 432], fill=(255, 244, 214))
    ridge(d, 892, (16, 8, 40), 21, 58)
    traveller(d, 270, 922, 290, raise_arm=min(1, t * 2.2))
    particles(d, gt, 70, (255, 215, 160))
    return subtitle(img, "\"Open,\" she told the sky.", 920, 24)

def act6(t, gt):  # mirror lake, twin moons
    img = SKIES[5].copy(); d = ImageDraw.Draw(img)
    planet(d, 130, 210, 62, (210, 235, 255), (90, 130, 210), ring=False)
    planet(d, 412, 150, 40, (255, 215, 180), (170, 110, 170), ring=False)
    chrome_poly(d, [(270, 300), (322, 372), (270, 444), (218, 372)])
    d.rectangle([0, 700, W, H], fill=(10, 26, 66))
    for i in range(30):
        y = 712 + i * 8.4
        x = (i * 173 + int(gt * 26 * (1 + i % 3))) % W
        d.line([x, y, x + 34 + i % 4 * 16, y],
               fill=(110, 190, 240) if i % 3 else (255, 200, 170), width=2)
    flip = img.crop((0, 430, W, 700)).transpose(Image.FLIP_TOP_BOTTOM)
    img.paste(Image.blend(flip, Image.new("RGB", flip.size, (10, 26, 66)), .45),
              (0, 700))
    d = ImageDraw.Draw(img)
    traveller(d, 270, 706, 238)
    particles(d, gt, 30)
    return subtitle(img, "The lake remembered her name.", 920, 24)

def act7(t, gt):  # constellation serpent
    img = SKIES[6].copy()
    def serpent(dd):
        pts = []
        for i in range(90):
            f = i / 89
            x = 30 + f * 480
            y = 330 + math.sin(f * 9.4 + gt * 1.8) * 118 - f * 90
            pts.append((x, y))
        for i, (x, y) in enumerate(pts):
            s = 4 + 21 * math.sin(i / 89 * math.pi)
            dd.ellipse([x - s, y - s, x + s, y + s],
                       fill=(70, 200, 185) if i % 2 else (140, 245, 220))
            if i % 5 == 0:
                dd.arc([x - s, y - s, x + s, y + s], 200, 340,
                       fill=(255, 236, 180), width=3)
            if i % 9 == 4:
                dd.polygon([(x, y - s), (x + 9, y - s - 26), (x + 18, y - s)],
                           fill=(255, 205, 130))
        hx, hy = pts[-1]
        dd.polygon([(hx, hy - 30), (hx + 44, hy), (hx, hy + 30), (hx - 16, hy)],
                   fill=(190, 255, 235))
        dd.ellipse([hx + 12, hy - 12, hx + 24, hy], fill=(10, 30, 60))
    img = glow(img, serpent, 7)
    d = ImageDraw.Draw(img)
    serpent(d)
    ridge(d, 884, (10, 8, 42), 31, 76)
    traveller(d, 180, 916, 262, raise_arm=.55)
    particles(d, gt, 56, (170, 255, 225))
    return subtitle(img, "The old serpent bowed to her.", 920, 24)

def act8(t, gt):  # finale: chrome sun, spire, title card
    img = SKIES[7].copy()
    img = glow(img, lambda dd: (dd.ellipse([150, 190, 390, 430],
                                           fill=(255, 205, 130)),
                                rune_ring(dd, 270, 310, 196, -gt * .2,
                                          (255, 220, 160), 28, n=18)), 13)
    d = ImageDraw.Draw(img)
    rune_ring(d, 270, 310, 196, -gt * .2, (255, 238, 195), 30, n=18)
    chrome_poly(d, [(270, 560), (348, 960), (192, 960)])
    traveller(d, 270, 566, 215, raise_arm=1.0)
    particles(d, gt, 64, (255, 225, 175))
    img = chrome_text(img, (270, 96), "ASTRAL AGE", 60)
    subtitle(img, "E P I S O D E   I", 152, 22, (255, 220, 165))
    return subtitle(img, "The journey begins at dawn.", 920, 24)

ACTS = [act1, act2, act3, act4, act5, act6, act7, act8]

# ---------- synth-pad score ----------
def score(path):
    sr = 44100
    chords = [(110.0, 164.81, 261.63, 329.63),   # Am
              (87.31, 130.81, 220.0, 261.63),    # F
              (98.0, 146.83, 246.94, 293.66),    # G
              (110.0, 164.81, 261.63, 392.0)]    # Am add9
    total = int(sr * DUR)
    out = np.zeros(total)
    seg = DUR / 8
    for i in range(8):
        ch = chords[i % 4]
        n = int(sr * seg)
        tt = np.arange(n) / sr
        env = np.minimum(1, tt / 1.6) * np.minimum(1, (seg - tt) / 1.6)
        pad = sum(np.sin(2 * np.pi * f * tt + .6 * np.sin(2 * np.pi * .11 * tt))
                  + .45 * np.sin(2 * np.pi * f * 2 * tt) for f in ch)
        arp_notes = [ch[2] * 2, ch[3] * 2, ch[1] * 4, ch[2] * 4, ch[3] * 2]
        arp = np.zeros(n)
        for k in range(15):
            st = int(k * .5 * sr)
            ln = min(int(1.1 * sr), n - st)
            if ln <= 0:
                break
            f = arp_notes[k % len(arp_notes)]
            at = np.arange(ln) / sr
            arp[st:st + ln] += (np.sin(2 * np.pi * f * at)
                                + .3 * np.sin(2 * np.pi * f * 3 * at)) \
                               * np.exp(-at * 3.2) * .5
        bass = .8 * np.sin(2 * np.pi * ch[0] / 2 * tt)
        out[i * n:(i + 1) * n] += (pad * .16 + arp * .22 + bass * .2) * env
    out *= .82 / max(1e-6, np.abs(out).max())
    fade = int(sr * 1.2)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    stereo = np.stack([out, np.roll(out, 613)], axis=1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((stereo * 32767).astype(np.int16).tobytes())

# ---------- render ----------
def main():
    wav = os.path.join(HERE, "score.wav")
    score(wav)
    out_mp4 = os.path.join(HERE, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav,
           "-vf", "scale=720:1280:flags=lanczos,format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-c:a", "aac", "-b:a", "160k", "-shortest",
           "-movflags", "+faststart", out_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = FPS * DUR
    per = frames // 8
    for fr in range(frames):
        act = min(7, fr // per)
        local = (fr - act * per) / per
        img = ACTS[act](local, fr / FPS)
        # gentle crossfade into the next act
        if local > .93 and act < 7:
            nxt = ACTS[act + 1](0.0, fr / FPS)
            img = Image.blend(img, nxt, (local - .93) / .07 * .85)
        if fr < FPS // 2:
            img = Image.blend(Image.new("RGB", (W, H)), img, fr / (FPS // 2))
        proc.stdin.write(img.tobytes())
        if fr % 150 == 0:
            print(f"frame {fr}/{frames}", flush=True)
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    print(out_mp4)
    return 0

if __name__ == "__main__":
    sys.exit(main())
