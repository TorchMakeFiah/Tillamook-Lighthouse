"""Glows: a tiny spot (SIZE 1-2, e.g. an anglerfish lure) or a soft orb. Goes in custom\\."""
import math
import random
from PIL import Image, ImageDraw, ImageFilter

COUNT = 12           # how many (1-40); use 1 for a lure
SIZE = 3             # core diameter: 1-2 = spot, bigger = orb
GLOW_COLOR = (130, 255, 210)
COLOR_VARIANCE = 30  # random colour shift (0-120)
BRIGHTNESS = 80      # halo strength, % (0-100)
PULSE_MS = 2000      # one pulse, milliseconds (smaller = more often)
FADE = 70            # how far it dims between pulses, % (0-100)
SPOT_X = 10          # middle of the group
SPOT_Y = -110        # underwater is negative
SPREAD_X = 300       # 0 = exactly at SPOT_X
SPREAD_Y = 80
DRIFT = 4            # gentle bobbing in pixels
_B = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
_FRAMES = 8


def glow(image, color=(130, 255, 210), radius=8, strength=0.7):
    """Add a dotted halo around any picture (also used by other custom files)."""
    image = image.convert("RGBA")
    size = (image.width + radius * 2, image.height + radius * 2)
    mask = Image.new("L", size)
    mask.paste(image.getchannel("A"), (radius, radius))
    mask = mask.filter(ImageFilter.GaussianBlur(max(0.5, radius / 2)))
    peak = max(1, mask.getextrema()[1])
    halo = Image.new("RGBA", size)
    for y in range(size[1]):
        for x in range(size[0]):
            if mask.getpixel((x, y)) / peak * strength * 16 > _B[y % 4 * 4 + x % 4]:
                halo.putpixel((x, y), (*color, 255))
    halo.alpha_composite(image, (radius, radius))
    return halo


def creatures(spot_key):
    rng = random.Random(spot_key + "glow")
    size = max(1, min(40, SIZE))
    v = abs(COLOR_VARIANCE)
    out = []
    for n in range(max(1, min(40, COUNT))):
        color = tuple(max(0, min(255, c + rng.randint(-v, v))) for c in GLOW_COLOR)
        core = Image.new("RGBA", (size, size))
        ImageDraw.Draw(core).ellipse((0, 0, size - 1, size - 1),
                                     fill=(*(min(255, c + 90) for c in color), 255))
        frames = []
        for i in range(_FRAMES):
            level = 1 - FADE / 100 * (1 - math.cos(math.tau * i / _FRAMES)) / 2
            strength = BRIGHTNESS / 100 * max(0, level)
            # spots get a tight ring; orbs a halo that grows with size
            frames.append(glow(core, color, max(2, size), strength))
        x = SPOT_X + rng.randint(-abs(SPREAD_X), abs(SPREAD_X))
        y = SPOT_Y + rng.randint(-abs(SPREAD_Y), abs(SPREAD_Y))
        start = rng.randrange(_FRAMES) if COUNT > 1 else 0
        steps = []
        for k in range(_FRAMES):
            bob = math.tau * k / _FRAMES
            steps.append(((k + start) % _FRAMES, x + round(DRIFT * math.sin(bob + n)),
                          y + round(DRIFT * math.cos(bob + n) / 2), max(20, PULSE_MS // _FRAMES)))
        out.append(dict(frames=frames, steps=steps, depth=3))
    return out
