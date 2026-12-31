"""Glow. Goes in the custom folder.

Two uses:
  1. include=["glow"] in new_spot: pulsing motes drift underwater.
  2. In other custom files:  from custom_glow import glow
                             picture = glow(picture, color=(120, 255, 220))
Only solid pixels are used (a dot pattern fakes the soft edge).
"""
import math
import random
from PIL import Image, ImageDraw, ImageFilter

# ---------- knobs for the motes ----------
COUNT = 14
COLOR = (130, 255, 210)
SPEED_MS = 200          # bigger = slower pulse
# -----------------------------------------
_PATTERN = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)


def glow(image, color=COLOR, radius=8, strength=0.7):
    """Return image with a halo. It grows by radius on every side, so it stays centred."""
    image = image.convert("RGBA")
    size = (image.width + radius * 2, image.height + radius * 2)
    mask = Image.new("L", size)
    mask.paste(image.getchannel("A"), (radius, radius))
    mask = mask.filter(ImageFilter.GaussianBlur(radius / 2))
    peak = max(1, mask.getextrema()[1])
    halo = Image.new("RGBA", size)
    for y in range(size[1]):
        for x in range(size[0]):
            if mask.getpixel((x, y)) / peak * strength * 16 > _PATTERN[y % 4 * 4 + x % 4]:
                halo.putpixel((x, y), (*color, 255))
    halo.alpha_composite(image, (radius, radius))
    return halo


def creatures(spot_key):
    dot = Image.new("RGBA", (3, 3))
    ImageDraw.Draw(dot).rectangle((0, 0, 2, 2), fill=(235, 255, 245, 255))
    frames = [glow(dot, radius=7, strength=0.25 + 0.6 * (1 + math.sin(math.tau * i / 6)) / 2)
              for i in range(6)]
    rng = random.Random(spot_key)           # same places on every build
    motes = []
    for n in range(COUNT):
        x, y = rng.randint(-350, 350), rng.randint(-200, -20)
        order = [(i + n) % 6 for i in range(6)]
        motes.append(dict(frames=frames, depth=3,
                          steps=[(f, x, y + round(3 * math.sin(math.tau * k / 6)), SPEED_MS)
                                 for k, f in enumerate(order)]))
    return motes
