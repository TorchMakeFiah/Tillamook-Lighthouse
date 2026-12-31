"""Size background / foreground art. Keep in the project top folder.

    python art.py ruler
        makes src/ruler.png. Use it as background=, build, and see in the game
        which height numbers are visible.
    python art.py fit big_picture.png tilly_back.png 130
        shrinks the picture to 130 px tall, repeats it sideways, sits it on the
        waterline and saves src/tilly_back.png (1080 x 310).
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

SRC = Path(__file__).resolve().parent / "src"

if sys.argv[1:] == ["ruler"]:
    im = Image.new("RGBA", (1080, 310))
    d = ImageDraw.Draw(im)
    for height in range(20, 310, 20):            # pixels above the waterline
        d.line([(0, 309 - height), (1079, 309 - height)], fill="red")
        for x in range(10, 1080, 120):
            d.text((x, 298 - height), str(height), fill="black")
    for x in range(0, 1080, 90):                 # pixels from the left edge
        d.text((x + 2, 300), str(x), fill="blue")
    im.save(SRC / "ruler.png")
elif len(sys.argv) == 5 and sys.argv[1] == "fit":
    art = Image.open(sys.argv[2]).convert("RGBA")
    art = art.crop(art.getbbox())                # trim empty edges
    h = max(1, min(310, int(sys.argv[4])))
    w = max(1, round(art.width * h / art.height))
    art = art.resize((w, h), Image.Resampling.NEAREST)
    out = Image.new("RGBA", (1080, 310))
    for x in range((1080 - w) // 2 % w - w, 1080, w):   # one copy centred
        out.paste(art, (x, 310 - h))
    out.save(SRC / sys.argv[3])
else:
    raise SystemExit(__doc__)
print("Done.")
