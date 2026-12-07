#!/usr/bin/env python3
"""ASTRAL AGE - pilot episode generator (v2).

The four key paintings in assets/ (hero, gate, portal, finale) were made
for this entry with a generative image model from original prompts (the
hooded star-wizard, ringed planet, rune gate, vortex portal, chrome
spire city); everything else is this program: eight scenes composited
from those paintings with camera moves (push-in, pull-back, pan),
parallax starfields, rising light-dust, rune-ring transitions, chrome
title typography, film grain and vignette, plus a synthesized synth-pad
score. Output: video.mp4 (60s, 720x1280, H.264 + AAC) beside this file.
"""
import colorsys, math, os, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 720, 1280, 24, 60.0
SCENES, SEG = 8, DUR / 8
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FS = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

def asset(name):
    return Image.open(os.path.join(ROOT, "assets", name)).convert("RGB")

def crop_frac(img, box):
    w, h = img.size
    return img.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))

def grade(img, hue=0.0, sat=1.12, bright=1.03):
    if hue:
        hsv = img.convert("HSV")
        arr = np.asarray(hsv).astype(np.int16)
        arr[..., 0] = (arr[..., 0] + int(hue * 255)) % 256
        img = Image.fromarray(arr.astype(np.uint8), "HSV").convert("RGB")
    img = ImageEnhance.Color(img).enhance(sat)
    return ImageEnhance.Brightness(img).enhance(bright)

# ---------- chrome typography ----------
def chrome_text(base, center, text, size, tracking=8):
    f = ImageFont.truetype(FB, size)
    widths = [f.getlength(ch) + tracking for ch in text]
    tw = sum(widths) - tracking
    mask = Image.new("L", (int(tw) + 60, size * 2), 0)
    md = ImageDraw.Draw(mask)
    x = 30
    for ch, wch in zip(text, widths):
        md.text((x, size), ch, font=f, fill=255, anchor="lm")
        x += wch
    stops = [(0.0, (255, 255, 255)), (0.28, (170, 238, 255)), (0.46, (45, 95, 215)),
             (0.54, (14, 8, 58)), (0.66, (255, 92, 222)), (0.84, (255, 196, 128)),
             (1.0, (255, 255, 255))]
    grad = np.zeros((mask.height, mask.width, 3), np.uint8)
    for i in range(mask.height):
        t = i / mask.height
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                k = (t - t0) / max(t1 - t0, 1e-6)
                grad[i, :] = [c0[c] + (c1[c] - c0[c]) * k for c in range(3)]
                break
    txt = Image.fromarray(grad).convert("RGBA")
    txt.putalpha(mask)
    glow = Image.new("RGBA", txt.size, (0, 0, 0, 0))
    glow.paste((150, 70, 255, 255), (0, 0), mask)
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    px, py = int(center[0] - txt.width / 2), int(center[1] - txt.height / 2)
    base.alpha_composite(glow, (px, py))
    base.alpha_composite(glow, (px, py))
    shadow = Image.new("RGBA", txt.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 24, 230), (0, 0), mask)
    base.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4)), (px + 5, py + 9))
    base.alpha_composite(txt, (px, py))

def caption(base, text, y, size=30, alpha=255, color=(235, 240, 255)):
    f = ImageFont.truetype(FS, size)
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.text((base.width // 2, y), text, font=f, fill=color + (alpha,),
           anchor="mm", stroke_width=2, stroke_fill=(10, 0, 40, alpha))
    glow = lay.filter(ImageFilter.GaussianBlur(6))
    base.alpha_composite(glow)
    base.alpha_composite(lay)

# ---------- animated overlays ----------
def make_stars(seed, count, max_r):
    r = np.random.default_rng(seed)
    return [(r.random() * W, r.random() * H, 0.6 + r.random() ** 2 * max_r,
             90 + r.random() * 165, r.random() * 6.28) for _ in range(count)]

STARS_FAR = make_stars(11, 260, 1.6)
STARS_NEAR = make_stars(23, 130, 2.8)
DUST = make_stars(37, 90, 3.4)

def draw_stars(d, stars, t, drift, twinkle=True):
    for x, y, rad, a, ph in stars:
        yy = (y + t * drift) % H
        aa = a * (0.65 + 0.35 * math.sin(t * 2.4 + ph)) if twinkle else a
        d.ellipse([x - rad, yy - rad, x + rad, yy + rad],
                  fill=(255, 255, 255, int(aa)))
        if rad > 2.0:
            L = rad * 4.5
            d.line([x - L, yy, x + L, yy], fill=(200, 230, 255, int(aa * 0.5)))
            d.line([x, yy - L, x, yy + L], fill=(200, 230, 255, int(aa * 0.5)))

def rune_ring(base, center, rad, t, color=(255, 205, 110), alpha=200, n=28):
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx, cy = center
    for ring_r, wd, al in ((rad, 3, alpha), (rad * 0.88, 2, alpha * 2 // 3)):
        d.ellipse([cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r],
                  outline=color + (al,), width=wd)
    for i in range(n):
        a = t * 0.35 + i * 2 * math.pi / n
        x, y = cx + math.cos(a) * rad * 0.94, cy + math.sin(a) * rad * 0.94
        s = rad * 0.045
        glyph = i % 4
        if glyph == 0:
            d.line([x, y - s, x, y + s], fill=color + (alpha,), width=3)
            d.line([x, y - s, x + s * 0.8, y], fill=color + (alpha,), width=3)
        elif glyph == 1:
            d.polygon([(x, y - s), (x + s * 0.8, y + s), (x - s * 0.8, y + s)],
                      outline=color + (alpha,), width=3)
        elif glyph == 2:
            d.ellipse([x - s * 0.6, y - s * 0.6, x + s * 0.6, y + s * 0.6],
                      outline=color + (alpha,), width=3)
        else:
            d.line([x - s * 0.7, y + s, x, y - s, x + s * 0.7, y + s],
                   fill=color + (alpha,), width=3)
    base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.2)))
    base.alpha_composite(lay)

def constellation_serpent(base, t):
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    pts = []
    for i in range(26):
        x = 40 + i * (W - 80) / 25
        y = 520 + math.sin(i * 0.55 + t * 0.7) * 210 + i * 8
        pts.append((x, y))
    d.line(pts, fill=(140, 240, 255, 210), width=5)
    for i, (x, y) in enumerate(pts):
        r = 11 if i % 5 == 0 else 6
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 235))
        d.ellipse([x - r * 2.4, y - r * 2.4, x + r * 2.4, y + r * 2.4],
                  outline=(140, 240, 255, 90), width=2)
    hx, hy = pts[-1]
    d.polygon([(hx, hy - 26), (hx + 40, hy), (hx, hy + 26), (hx - 14, hy)],
              outline=(255, 215, 130, 230), width=4)
    base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2)))
    base.alpha_composite(lay)

def chrome_grid(base, horizon=980):
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(15):
        y = horizon + (i / 14) ** 2.1 * (H - horizon)
        d.line([0, y, W, y], fill=(255, 80, 220, 130), width=2)
    for i in range(-10, 11):
        d.line([W / 2 + i * 34, horizon, W / 2 + i * 190, H],
               fill=(80, 220, 255, 110), width=2)
    base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.5)))

# ---------- scenes ----------
# (image, camera: zoom0->zoom1, cx0->cx1, cy0->cy1, caption, overlay)
def build_scenes():
    hero, gate = asset("hero.jpg"), asset("gate.jpg")
    portal, finale = asset("portal.jpg"), asset("finale.jpg")
    face = crop_frac(hero, (0.02, 0.30, 0.98, 0.86))          # traveller close-up
    city = crop_frac(finale, (0.0, 0.0, 1.0, 0.52))           # spire city / sun
    planet = crop_frac(hero, (0.0, 0.0, 1.0, 0.42))           # ringed planet
    lake = Image.new("RGB", (planet.width, planet.height * 2))
    lake.paste(grade(planet, hue=0.05), (0, 0))
    refl = grade(planet.transpose(Image.FLIP_TOP_BOTTOM), hue=0.08, bright=0.72)
    lake.paste(refl.filter(ImageFilter.GaussianBlur(3)), (0, planet.height))
    sky = crop_frac(finale, (0.0, 0.0, 1.0, 0.46))
    serpent_bg = grade(sky, sat=0.82, bright=0.78)
    return [
        (hero,   (1.16, 1.02), (0.50, 0.50), (0.46, 0.50), "EPISODE ONE · THE STAR GATE", "title"),
        (gate,   (1.02, 1.18), (0.50, 0.50), (0.52, 0.46), "THE GATE REMEMBERS HIS NAME", "ring"),
        (face,   (1.20, 1.04), (0.50, 0.50), (0.44, 0.50), "EYES FULL OF CONSTELLATIONS", "none"),
        (city,   (1.04, 1.20), (0.42, 0.58), (0.50, 0.46), "THE CHROME CITY OF VEYRA", "grid"),
        (portal, (1.18, 1.03), (0.50, 0.50), (0.44, 0.50), "HE CALLS THE VORTEX DOWN", "ring"),
        (lake,   (1.03, 1.16), (0.58, 0.42), (0.50, 0.54), "THE RINGED WORLD, MIRRORED", "grid"),
        (serpent_bg, (1.15, 1.03), (0.50, 0.50), (0.40, 0.48), "THE SERPENT OF STARS AWAKENS", "serpent"),
        (finale, (1.20, 1.02), (0.50, 0.50), (0.46, 0.50), "TO BE CONTINUED", "finale"),
    ]

SCENES_DATA = None
VIGNETTE = None

def vignette():
    global VIGNETTE
    if VIGNETTE is None:
        yy, xx = np.mgrid[0:H, 0:W]
        d = ((xx / W - 0.5) ** 2 + (yy / H - 0.5) ** 2) * 2.4
        VIGNETTE = np.clip(1 - d ** 1.6 * 0.55, 0.45, 1).astype(np.float32)
    return VIGNETTE

def ease(p):
    return p * p * (3 - 2 * p)

def render_frame(t):
    global SCENES_DATA
    if SCENES_DATA is None:
        SCENES_DATA = build_scenes()
    idx = min(SCENES - 1, int(t // SEG))
    p = ease(min(1.0, (t - idx * SEG) / SEG))
    img, (z0, z1), (cx0, cx1), (cy0, cy1), cap, overlay = SCENES_DATA[idx]
    zoom = z0 + (z1 - z0) * p
    cx, cy = cx0 + (cx1 - cx0) * p, cy0 + (cy1 - cy0) * p
    iw, ih = img.size
    cw = iw / zoom
    ch = cw * H / W
    if ch > ih:
        ch, cw = ih, ih * W / H
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
    frame = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
    frame = frame.resize((W, H), Image.LANCZOS).convert("RGBA")

    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    draw_stars(d, STARS_FAR, t, drift=6)
    draw_stars(d, STARS_NEAR, t, drift=16)
    for x, y, rad, a, ph in DUST:      # rising light-dust
        yy = (y - t * 42) % H
        xx = x + math.sin(t * 0.9 + ph) * 22
        d.ellipse([xx - rad, yy - rad, xx + rad, yy + rad],
                  fill=(255, 220, 170, int(a * 0.55)))
    frame.alpha_composite(lay)

    if overlay == "ring":
        rune_ring(frame, (W // 2, 560), 300 + 14 * math.sin(t * 1.4), t)
    elif overlay == "serpent":
        constellation_serpent(frame, t)
    elif overlay == "grid":
        chrome_grid(frame)
    if overlay in ("title", "finale"):
        chrome_text(frame, (W // 2, 205), "ASTRAL", 118)
        chrome_text(frame, (W // 2, 330), "AGE", 118)
        caption(frame, "A  N E W   A G E   S P A C E   F A N T A S Y", 428, 25,
                color=(255, 215, 150))

    cap_a = int(255 * min(1.0, p * 5, (1 - p) * 5 + 0.25))
    caption(frame, cap, H - 92, 31, alpha=max(0, min(255, cap_a)))

    # transition: rune-flash at scene boundaries
    local = t - idx * SEG
    flash = 0.0
    if local < 0.45:
        flash = (1 - local / 0.45) ** 2
    if flash > 0.01:
        rune_ring(frame, (W // 2, H // 2), 120 + (1 - flash) * 520, t,
                  color=(190, 240, 255), alpha=int(230 * flash))
        white = Image.new("RGBA", (W, H), (235, 225, 255, int(120 * flash)))
        frame.alpha_composite(white)

    arr = np.asarray(frame.convert("RGB")).astype(np.float32)
    arr *= vignette()[..., None]
    grain = np.random.default_rng(int(t * FPS) + 7).normal(0, 3.0, (H, W, 1))
    arr = np.clip(arr + grain, 0, 255).astype(np.uint8)
    arr[..., 0] = np.roll(arr[..., 0], 2, axis=1)   # chromatic fringe
    arr[..., 2] = np.roll(arr[..., 2], -2, axis=1)
    return arr

# ---------- synthesized score ----------
def synth_audio(path):
    sr = 44100
    n = int(sr * DUR)
    t = np.arange(n) / sr
    out = np.zeros(n, np.float64)
    # Am - F - C - G pads, one chord per scene pair, detuned saw-ish stack
    chords = [[110.0, 220.0, 261.63, 329.63], [87.31, 174.61, 220.0, 261.63],
              [130.81, 196.0, 261.63, 329.63], [98.0, 196.0, 246.94, 293.66]]
    for ci, chord in enumerate(chords):
        seg = slice(int(ci * 15 * sr), int((ci + 1) * 15 * sr))
        tt = t[seg] - ci * 15
        env = np.minimum(1, tt / 2.5) * np.minimum(1, (15 - tt) / 2.5)
        for f in chord:
            for det in (-0.15, 0.0, 0.15):
                ph = 2 * np.pi * f * (1 + det / 100) * tt
                out[seg] += (np.sin(ph) + 0.35 * np.sin(2 * ph) +
                             0.15 * np.sin(3 * ph)) * env * 0.055
    # bell arpeggio
    scale = [440.0, 523.25, 659.25, 783.99, 880.0, 659.25, 523.25, 587.33]
    step = 0.75
    for i in range(int(DUR / step)):
        f = scale[i % len(scale)] * (2 if i % 16 >= 12 else 1)
        s0 = int(i * step * sr)
        ln = int(1.6 * sr)
        tt = np.arange(min(ln, n - s0)) / sr
        out[s0:s0 + len(tt)] += (np.sin(2 * np.pi * f * tt) +
                                 0.4 * np.sin(2 * np.pi * f * 2.76 * tt)) \
            * np.exp(-tt * 2.6) * 0.11
    # sub pulse heartbeat
    for i in range(int(DUR / 1.5)):
        s0 = int(i * 1.5 * sr)
        ln = int(0.5 * sr)
        tt = np.arange(min(ln, n - s0)) / sr
        out[s0:s0 + len(tt)] += np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 7) * 0.20
    # whoosh at each transition
    rngn = np.random.default_rng(5)
    noise = rngn.normal(0, 1, n)
    noise = np.convolve(noise, np.ones(240) / 240, mode="same")
    for i in range(1, SCENES):
        s0 = int((i * SEG - 0.4) * sr)
        ln = int(0.8 * sr)
        tt = np.arange(min(ln, n - s0)) / sr
        out[s0:s0 + len(tt)] += noise[s0:s0 + len(tt)] * np.sin(np.pi * tt / 0.8) ** 2 * 0.5
    fade = np.minimum(1, np.minimum(t / 1.5, (DUR - t) / 2.0))
    out = np.clip(out * fade, -0.92, 0.92)
    pcm = (out * 32767).astype(np.int16)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())

def main():
    wav = os.path.join(ROOT, "_score.wav")
    synth_audio(wav)
    out = os.path.join(ROOT, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "25",
           "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
           "-t", str(DUR), "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for i in range(total):
        proc.stdin.write(render_frame(i / FPS).tobytes())
        if i % 240 == 0:
            print(f"frame {i}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    print(out)

if __name__ == "__main__":
    main()
