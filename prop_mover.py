"""Drag foreground props with the mouse. Keep in the project top folder.

    python new_area_spot.py                    (first, so your spots exist)
    python prop_mover.py tillamook             (moves that spot's extras)
    python prop_mover.py tillamook rock.png    (also adds src/rock.png)

Close the window and it prints the extras=[...] line to paste into new_spot.
Yellow box: ESTIMATE of what the game shows. Boat: a shore boat, for scale.
"""
import sys
import tkinter as tk
from pathlib import Path
from PIL import Image, ImageDraw, ImageTk

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
import new_area_spot as na
import region, my_spots, traffic

if len(sys.argv) < 2 or sys.argv[1] not in my_spots.SPOTS_CONF:
    raise SystemExit(f"Name a spot: {list(my_spots.SPOTS_CONF)}")
key = sys.argv[1]
conf = my_spots.SPOTS_CONF[key]
props = [list(e) for e in conf["extras"]] + [[name, 500, 200] for name in sys.argv[2:]]
for name, _, _ in props:
    if not (SRC / name).is_file():
        raise SystemExit(f"src/{name} not found")

# draw the spot without the props, then add the guides
conf["extras"] = []
na._SPOTS[key] = conf
na.test_spot(key, "day", open_it=False)
base = Image.open(na.ROOT / f"preview_{key}_day.png").resize((1080, 683), Image.Resampling.NEAREST).convert("RGBA")
boat = traffic.boat("console")
base.alpha_composite(boat, (540 - boat.width // 2, 310 - boat.height))
ImageDraw.Draw(base).rectangle((270, 150, 810, 618), outline="yellow")

win = tk.Tk()
win.title(f"Props: {key}")
canvas = tk.Canvas(win, width=1080, height=683, highlightthickness=0)
canvas.pack()
keep = [ImageTk.PhotoImage(base)]          # tkinter needs the references kept
canvas.create_image(0, 0, image=keep[0], anchor="nw")
items = {}
for prop in props:
    keep.append(ImageTk.PhotoImage(Image.open(SRC / prop[0]).convert("RGBA")))
    items[canvas.create_image(prop[1], prop[2], image=keep[-1], anchor="nw")] = prop
held = []


def press(event):
    hits = [i for i in canvas.find_overlapping(event.x, event.y, event.x, event.y) if i in items]
    held[:] = [hits[-1], event.x - items[hits[-1]][1], event.y - items[hits[-1]][2]] if hits else []


def drag(event):
    if held:
        item, dx, dy = held
        x = max(0, min(1079, event.x - dx))
        y = max(0, min(309, event.y - dy))
        items[item][1:] = [x, y]
        canvas.coords(item, x, y)
        win.title(f"{items[item][0]}  x={x}  y={y}")


canvas.bind("<Button-1>", press)
canvas.bind("<B1-Motion>", drag)
win.mainloop()
print(f"extras={[tuple(p) for p in props]},")
