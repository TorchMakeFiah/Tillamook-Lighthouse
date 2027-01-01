"""Pixel clouds. Goes in custom\\."""
import math
import random
from PIL import Image, ImageDraw

CLOUD_TYPE = 1       # 1 cumulus, 2 stratus, 3 cirrus, 4 storm
COUNT = 3            # how many (1-8)
SIZE = 160           # width in pixels (40-400)
HEIGHT_Y = 110       # height above the water
HEIGHT_SPREAD = 20   # random up/down
DRIFT = 4            # pixels per second (0 = still)
SPREAD_X = 400       # how far left and right they roam
FADE_SECONDS = 20    # one full fade out and back
FADE = 20            # how far they thin out, % (0 = never)
CLOUD_COLOR = (225, 230, 238)
SHADE_COLOR = (140, 150, 170)
_STEPS, _FRAMES = 48, 5


def _shape(kind, w, rng):
    h = max(6, int(w * {1: 0.4, 2: 0.14, 3: 0.2, 4: 0.5}[kind]))
    mask = Image.new("L", (w, h))
    d = ImageDraw.Draw(mask)
    if kind == 3:                                    # thin slanted wisps
        for _ in range(w // 7):
            x, y = rng.randint(0, w * 3 // 4), rng.randint(h // 3, h - 2)
            d.line((x, y, x + rng.randint(w // 10, w // 4), y - rng.randint(1, h // 3 + 1)), fill=255)
    else:                                            # puffs on a flat base
        for _ in range(w // 8):
            rx = rng.randint(w // 14 + 1, w // 7 + 2)
            x = rng.randint(rx, max(rx, w - rx))
            middle = 1 - abs(x - w / 2) / (w / 2)
            ry = max(2, int((h * 0.7) * (0.3 + 0.7 * middle) * rng.uniform(0.6, 1)))
            d.ellipse((x - rx, h - ry - 2, x + rx, h + ry // 3 - 2), fill=255)
    return mask


def creatures(spot_key):
    rng = random.Random(spot_key + "clouds")
    kind = max(1, min(4, CLOUD_TYPE))
    out = []
    for n in range(max(1, min(8, COUNT))):
        mask = _shape(kind, max(40, min(400, SIZE)), rng)
        top, base = (CLOUD_COLOR, SHADE_COLOR) if kind != 4 else (SHADE_COLOR, (60, 66, 84))
        colour = Image.new("RGB", mask.size, top)
        for y in range(mask.height):                 # dithered shading, darker lower down
            depth = (y / mask.height - 0.45) * 2.2
            for x in range(mask.width):
                if depth > (0.2, 0.6, 0.8, 0.4)[(y % 2) * 2 + x % 2]:
                    colour.putpixel((x, y), base)
        frames = []
        for i in range(_FRAMES):
            thin = FADE / 100 * i / (_FRAMES - 1)    # punch out more pixels as it fades
            holes = Image.new("L", mask.size)
            holes.putdata([255 if v and rng.random() >= thin else 0 for v in mask.getdata()])
            im = colour.convert("RGBA")
            im.putalpha(holes)
            frames.append(im)
        span = max(1, SPREAD_X)
        seconds = 2 * span / DRIFT if DRIFT > 0 else max(1, FADE_SECONDS)
        cycles = max(1, round(seconds / max(1, FADE_SECONDS)))
        start = (n + rng.random() / 2) / max(1, COUNT)
        y = HEIGHT_Y + rng.randint(-abs(HEIGHT_SPREAD), abs(HEIGHT_SPREAD))
        steps = []
        for k in range(_STEPS):
            place = (start + (k / _STEPS if DRIFT > 0 else 0)) % 1
            wave = (1 - math.cos(math.tau * cycles * k / _STEPS)) / 2
            steps.append((round(wave * (_FRAMES - 1)), round(place * 2 * span - span), y, int(seconds * 1000 / _STEPS)))
        out.append(dict(frames=frames, steps=steps, depth=50))
    return out
