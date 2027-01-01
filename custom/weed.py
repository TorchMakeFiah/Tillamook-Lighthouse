"""Ghostly swaying seaweed.   Goes in custom\\ next to weed.png.

The game can't run a real shader on a sprite, so we fake one: we make several
bent, tinted copies of weed.png and flip through them like a cartoon.

Needs the newest one-line change in new_area_spot.py (frames may be pictures).
"""
import math
from pathlib import Path

from PIL import Image

# ---------------- knobs: change these ----------------
PLACES = (-350, -120, 180, 390)  # left/right position of each clump (0 = middle)
HEIGHT_Y = -256    # up/down of the clump's centre (below 0 = underwater)
FRAMES = 80         # pictures per wave; more = smoother
SPEED_MS = 1500     # time per picture; bigger = slower, dreamier
BEND = 5           # how far the tips sway, in pixels
RIPPLES = 0.5      # number of S-bends from root to tip
SEE_THROUGH = 0.55  # share of pixels kept: 1 = solid, 0.5 = lacy
GLOW = (110, 170, 190)  # ghostly colour (red, green, blue)
GLOW_MIX = 0.35    # 0 = original colours, 1 = all glow colour
# -----------------------------------------------------


def _bend(art, phase):
    """One frame: slide each row of pixels sideways along a wave."""
    out = Image.new("RGBA", (art.width + BEND * 2, art.height))  # room to sway
    for row in range(art.height):
        up = 1 - row / art.height          # 0 at the root, 1 at the tip
        shift = BEND * up * math.sin(phase + up * RIPPLES * math.tau)
        strip = art.crop((0, row, art.width, row + 1))
        out.paste(strip, (BEND + round(shift), row))
    return out


def _ghost(art):
    """Tint toward GLOW, then punch a fine pattern of holes so water shows through.

    Every pixel is either solid or empty. Half-transparent pixels are avoided
    because they are the likely reason the earlier version did not show in game.
    """
    tinted = Image.blend(art.convert("RGB"), Image.new("RGB", art.size, GLOW), GLOW_MIX).convert("RGBA")
    pattern = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)   # 4 x 4 dither
    old = art.getchannel("A")
    new = Image.new("L", art.size, 0)
    for y in range(art.height):
        for x in range(art.width):
            if old.getpixel((x, y)) >= 115 and pattern[y % 4 * 4 + x % 4] < SEE_THROUGH * 16:
                new.putpixel((x, y), 255)
    tinted.putalpha(new)
    return tinted


def creatures(spot_key):
    """Called by the game. Returns one entry per clump."""
    # the build copies custom\weed.png to src\custom_weed.png
    art = _ghost(Image.open(Path(__file__).with_name("custom_weed.png")).convert("RGBA"))
    frames = [_bend(art, math.tau * i / FRAMES) for i in range(FRAMES)]

    clumps = []
    for n, x in enumerate(PLACES):
        # each clump starts at a different frame, so they don't move in step
        order = [(i + n * 3) % FRAMES for i in range(FRAMES)]
        clumps.append(dict(
            frames=frames,
            steps=[(i, x, HEIGHT_Y, SPEED_MS) for i in order],  # (frame, x, y, ms)
            depth=3,  # bigger = farther back
        ))
    return clumps