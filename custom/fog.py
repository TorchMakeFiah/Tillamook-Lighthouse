"""Drifting fog banks. Goes in custom\\."""
import math
import random
from PIL import Image, ImageChops, ImageDraw, ImageFilter

BANKS = 4            # how many fog banks (1-8)
WIDTH = 300          # width of one bank in pixels (60-500)
THICKNESS = 45       # height of one bank (10-120)
DENSITY = 45         # how solid, % (5-90)
FADE_SECONDS = 8     # one full fade out and back
FADE = 60            # how far it fades, % (0 = never)
DRIFT = 6            # pixels per second (0 = still)
HEIGHT_Y = 30        # centre height above the water (negative = under)
SPREAD_X = 350       # how far left and right of centre it roams
FOG_COLOR = (200, 210, 220)
_B = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
_FRAMES, _STEPS = 6, 48


def _dots(soft):
    """Turn soft greys into solid dots (the game handles those safely)."""
    tile = Image.new("L", (4, 4))
    tile.putdata([v * 16 + 8 for v in _B])
    limit = Image.new("L", soft.size)
    for x in range(0, soft.width, 4):
        for y in range(0, soft.height, 4):
            limit.paste(tile, (x, y))
    return ImageChops.subtract(soft, limit).point(lambda v: 255 if v else 0)


def creatures(spot_key):
    rng = random.Random(spot_key + "fog")
    w, h = max(60, min(500, WIDTH)), max(10, min(120, THICKNESS))
    out = []
    for n in range(max(1, min(8, BANKS))):
        soft = Image.new("L", (w, h))
        d = ImageDraw.Draw(soft)
        for _ in range(w // 12):
            x, y, r = rng.randint(h // 2, w - h // 2), rng.randint(h // 3, h * 2 // 3), rng.randint(h // 6, h // 3 + 1)
            d.ellipse((x - r * 2, y - r, x + r * 2, y + r), fill=255)
        soft = soft.filter(ImageFilter.GaussianBlur(h / 7))
        frames = []
        for i in range(_FRAMES):
            level = DENSITY / 100 * (1 - FADE / 100 * i / (_FRAMES - 1))
            im = Image.new("RGBA", (w, h), (*FOG_COLOR, 0))
            im.putalpha(_dots(soft.point(lambda v: int(v * max(0, level)))))
            frames.append(im)
        span = max(1, SPREAD_X)
        seconds = 2 * span / DRIFT if DRIFT > 0 else max(1, FADE_SECONDS)
        cycles = max(1, round(seconds / max(1, FADE_SECONDS)))
        start = rng.random()
        steps = []
        for k in range(_STEPS):
            x = round(((start + k / _STEPS) % 1) * 2 * span - span) if DRIFT > 0 else round(start * 2 * span - span)
            wave = (1 - math.cos(math.tau * (cycles * k / _STEPS + n / max(1, BANKS)))) / 2
            steps.append((round(wave * (_FRAMES - 1)), x, HEIGHT_Y + rng.randint(-1, 1), int(seconds * 1000 / _STEPS)))
        out.append(dict(frames=frames, steps=steps, depth=20))
    return out
