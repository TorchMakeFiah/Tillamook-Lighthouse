from PIL import Image

SCALE = 0.5   # smaller number = more zoomed out
art = Image.open("src/tilly_back_full.png").convert("RGBA")
w = round(1080 * SCALE)
h = min(310, round(art.height * w / art.width))
art = art.resize((w, h), Image.Resampling.NEAREST)
canvas = Image.new("RGBA", (1080, 310))
for x in range((1080 - w) // 2 % w - w, 1080, w):   # repeat sideways
    canvas.paste(art, (x, 310 - h))
canvas.save("src/tilly_bg.png")