"""Every visual effect, used by both editors. Keep it in the project folder.
Add an effect: one line in DEFAULTS, one in OPTIONS, a few in apply().
Only solid or empty pixels come out. Scaling never blurs."""
import math
import random
from PIL import Image, ImageChops, ImageEnhance, ImageFilter

DEFAULTS = dict(on=False, tint=0, tint_color="6eaabe", see_through=0, glow=0, glow_color="82ffd2",
                chroma=0, wave=0, static=0, fade=0, pulse=0)
OPTIONS = {  # name: (max, moves?, help)
    "tint": (100, False, "% mixed toward tint_color"), "see_through": (90, False, "% of pixels punched out"),
    "glow": (20, False, "halo size in pixels"), "chroma": (10, False, "red/blue split in pixels"),
    "wave": (20, True, "seaweed sway in pixels"), "static": (60, True, "% of pixels turned to noise"),
    "fade": (100, True, "fade out and back, %"), "pulse": (80, True, "brightness throb, %")}
_BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)


def moving(s):
    return bool(s.get("on")) and any(s.get(k) for k, v in OPTIONS.items() if v[1])


def _rgb(hexcode):
    return tuple(bytes.fromhex(hexcode))


def _dither(alpha, keep):
    """Solid/empty mask that keeps roughly `keep` (0-1) of the solid pixels."""
    tile = Image.new("L", (4, 4))
    tile.putdata([255 if v < keep * 16 else 0 for v in _BAYER])
    mask = Image.new("L", alpha.size)
    for x in range(0, alpha.width, 4):
        for y in range(0, alpha.height, 4):
            mask.paste(tile, (x, y))
    return ImageChops.multiply(alpha.point(lambda a: 255 if a >= 115 else 0), mask)


def apply(image, settings, phase=0.0):
    """One frame. phase runs 0..1 through an animation loop."""
    s = {**DEFAULTS, **settings}
    if not s["on"]:
        return image
    turn = math.tau * phase
    pad = s["wave"] + s["chroma"] + s["glow"]
    im = Image.new("RGBA", (image.width + pad * 2, image.height + pad * 2))
    im.paste(image, (pad, pad))
    if s["wave"]:                                  # bend rows; the bottom stays put
        bent = Image.new("RGBA", im.size)
        for y in range(im.height):
            up = max(0, min(1, (pad + image.height - y) / image.height))
            shift = round(s["wave"] * up * math.sin(turn + up * 9))
            bent.paste(im.crop((0, y, im.width, y + 1)), (shift, y))
        im = bent
    alpha = im.getchannel("A")
    rgb = im.convert("RGB")
    rgb = Image.blend(rgb, Image.new("RGB", im.size, _rgb(s["tint_color"])), s["tint"] / 100)
    rgb = ImageEnhance.Brightness(rgb).enhance(1 + s["pulse"] / 100 * math.sin(turn))
    if s["static"]:
        rng = random.Random(int(phase * 1000))
        noise = Image.frombytes("L", im.size, rng.randbytes(im.width * im.height))
        hit = noise.point(lambda v: 255 if v < s["static"] * 2.55 else 0)
        grey = Image.frombytes("L", im.size, rng.randbytes(im.width * im.height))
        rgb.paste(grey.convert("RGB"), (0, 0), hit)
    if s["chroma"]:
        r, g, b = rgb.split()
        d = s["chroma"]
        rgb = Image.merge("RGB", (ImageChops.offset(r, -d, 0), g, ImageChops.offset(b, d, 0)))
        alpha = ImageChops.lighter(alpha, ImageChops.lighter(ImageChops.offset(alpha, -d, 0),
                                                             ImageChops.offset(alpha, d, 0)))
    keep = (1 - s["see_through"] / 100) * (1 - s["fade"] / 100 * (1 - math.cos(turn)) / 2)
    out = rgb.convert("RGBA")
    out.putalpha(_dither(alpha, keep))
    if s["glow"]:
        soft = out.getchannel("A").filter(ImageFilter.GaussianBlur(s["glow"] / 2))
        halo = Image.new("RGBA", im.size, (*_rgb(s["glow_color"]), 255))
        halo.putalpha(_dither(soft.point(lambda v: min(255, v * 3)), 0.4 * keep))
        halo.alpha_composite(out)
        out = halo
    return out
