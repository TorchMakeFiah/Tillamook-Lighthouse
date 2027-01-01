"""Bubbles rising from ONE point (a vent, a clam, a fish's mouth). Goes in custom\\.
Drag the effect in the spot editor to place the source."""
import math
import random
from PIL import Image, ImageDraw

COUNT = 14           # bubbles in the stream (1-60)
SIZE = 5             # average diameter in pixels (1-30)
SIZE_DEVIATION = 3   # random +/- on the size
SPEED = 30           # pixels per second upward
RISE = 180           # how far they climb before vanishing
DRIFT = 12           # how far the stream fans out by the top
WOBBLE = 2           # side-to-side jiggle in pixels
SOURCE_X = 10        # the source: 0 = screen middle
SOURCE_Y = -220      # the source: negative = underwater
BUBBLE_COLOR = (200, 235, 255)
_STEPS = 40


def creatures(spot_key):
    rng = random.Random(spot_key + "bubbles")
    count = max(1, min(60, COUNT))
    rise = max(10, RISE)
    ms = max(20, int(rise / max(1, SPEED) * 1000 / _STEPS))
    out = []
    for n in range(count):
        size = max(1, min(40, SIZE + rng.randint(-abs(SIZE_DEVIATION), abs(SIZE_DEVIATION))))
        im = Image.new("RGBA", (size, size))
        d = ImageDraw.Draw(im)
        if size < 3:
            d.rectangle((0, 0, size - 1, size - 1), fill=(*BUBBLE_COLOR, 255))
        else:
            d.ellipse((0, 0, size - 1, size - 1), outline=(*BUBBLE_COLOR, 255))
            d.point((size // 3, size // 3), fill=(255, 255, 255, 255))
        offset = n * _STEPS // count                 # evenly spaced along the stream
        side, phase = rng.uniform(-1, 1), rng.random() * math.tau
        steps = []
        for k in range(_STEPS):
            up = (k + offset) % _STEPS / _STEPS      # 0 at the source, 1 at the top
            x = SOURCE_X + side * DRIFT * up + WOBBLE * up * math.sin(phase + up * 14)
            steps.append((0, round(x), round(SOURCE_Y + rise * up), ms))
        out.append(dict(frames=[im], steps=steps, depth=3))
    return out
