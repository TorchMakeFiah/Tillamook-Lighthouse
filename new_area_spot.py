r"""Your area and spots. Run this FIRST, then new_fish.py (build.ps1 does both).

WHERE: project top folder (next to src).   EDIT: only the bottom section.

The spots you define here are the ONLY spots in the mod. Each has your own key
("tillamook"); use it in new_fish.py spots=[...] and test_spot(...).

LOCKS: a spot is open unless you give unlocker="fish-slug" (a fish from
new_fish.py). Catch that fish, then tip Rusty, and the spot opens. At least one
spot must be open, and the fish must swim somewhere you can already reach.

NOTHING is drawn unless you ask: no animals, dolphins, boats or clouds.
include=[...] can use any of these at any spot:
  clouds ripples osprey bird crab shrimp bait angler fiddler mullet leap run
  raccoon boat tree grass dolphins flats props manatee pelican-post cormorant
  moon-jelly stone-crab car edge diving-pelican terrapin alligator
  horseshoe-crab hermit-crab tern sandpiper green-turtle spray beacon
  bed-decor (shells, posts and clutter on the riverbed)
They appear where the original code put them, so check the preview (a car with
no bridge will look odd). Also the name of any file in your custom folder.

fauna.py	anglers, fiddlers, mullet, crawling crabs, terns, turtle, jelly, alligator, sandpipers, cormorant
life.py	trees, grass, birds, osprey, blue crabs, shrimp
lagoon.py	anchovies, manatee, terrapin, pelicans
wind.py, tide.py	clouds, ripples, spray, raccoon
traffic.py, dolphin.py, beacon.py	boats and cars, dolphins, light beam

CUSTOM CREATURES: make a folder "custom" next to src. custom\seal.py:

    def creatures(spot_key):
        return [dict(
            frames=["seal1.png", "seal2.png"],   # PNGs in the custom folder
            steps=[(0, -200, -40, 500), (1, -150, -40, 500)],  # (frame, x, y, ms), loops
            depth=3,     # bigger = farther back
        )]

x 0 is mid-screen. y 0 is the waterline, negative is underwater.
Then include=["seal"].

YOUR PICTURES: background / foreground are 1080 x 310 PNGs in src. extras are
stamped on the foreground; x 0 is the left edge and y 0 the top.
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
CUSTOM = ROOT / "custom"
_AREA, _SPOTS = {}, {}

# creature -> the original spot whose code draws it
DONOR = {n: d for d, names in {
    "harbour": "clouds ripples osprey bird crab shrimp bait angler fiddler mullet leap run raccoon "
               "boat manatee pelican-post cormorant moon-jelly",
    "dunlawton": "car edge diving-pelican stone-crab",
    "creek": "alligator terrapin grass tree",
    "lighthouse": "horseshoe-crab hermit-crab tern green-turtle sandpiper",
    "jetty": "spray",
}.items() for n in names.split()}
BUILT_IN = sorted([*DONOR, "dolphins", "flats", "props", "beacon", "bed-decor"])


def _need(ok, msg):
    if not ok:
        raise SystemExit("ERROR: " + msg)


def _png(name, size=None):
    _need(Path(name).name == name and name.lower().endswith(".png"), f"{name}: use a .png file name, no folders")
    _need((SRC / name).is_file(), f"src\\{name} not found")
    if size:
        from PIL import Image
        with Image.open(SRC / name) as im:
            _need(im.size == size, f"{name} is {im.size}, it must be {size}")


def new_area(name, description):
    """Rename the map area (the mod has one). Returns it, to pass to new_spot."""
    _need(not _AREA, "only one area is supported for now")
    _need(name.strip() and description.strip(), "area needs a name and description")
    _AREA.update(name=name, description=description)
    return _AREA


def custom_include():
    """Names of the creature files in the custom folder."""
    return sorted(p.stem for p in CUSTOM.glob("*.py"))


def new_spot(
    area,               # the value returned by new_area
    key,                # YOUR name for this spot, e.g. "tillamook"
    title,              # name shown on the map
    pin,                # (x, y) map position
    hint,               # short description
    unlocker=None,      # fish slug that opens it; None = open from the start
    include=(),         # see the list at the top
    background=None,    # your 1080x310 PNG, far away
    foreground=None,    # your 1080x310 PNG, near shore
    extras=(),          # [("rock.png", x, y), ...]
    water=("859e81", "293e34", "779584", "b0b590"),   # upper, deep, ambient, edge
    depth=236,          # how deep the riverbed is, 150-300
    bottom="mixed",     # "mud", "sand" or "mixed"
    wind=3,             # 0-10
):
    _need(area is _AREA and _AREA, "pass the value returned by new_area")
    _need(re.fullmatch(r"[a-z]+(-[a-z]+)*", key), f"key '{key}': lowercase words and dashes")
    _need(key not in _SPOTS, f"key '{key}' used twice")
    _need(key not in ("harbour", "dunlawton", "creek", "lighthouse", "jetty", "island", "mixed"),
          f"'{key}' is used inside the old code, pick another key")
    _need(len(_SPOTS) < 6, "six spots at most (more is untested)")
    _need(title.strip() and hint.strip(), "title and hint cannot be empty")
    _need(len(pin) == 2 and all(type(v) is int for v in pin), "pin must be two whole numbers")
    mine = custom_include()
    for name in include:
        _need(name in BUILT_IN or name in mine, f"cannot include '{name}'. Built in: {BUILT_IN}. Custom: {mine}")
    for f in (background, foreground):
        if f:
            _png(f)
    for e in extras:
        _need(len(e) == 3, "each extra is (file, x, y)")
        _png(e[0])
        _need(0 <= e[1] < 1080 and 0 <= e[2] < 310, f"{e[0]}: position is off the picture")
    _need(len(water) == 4 and all(re.fullmatch("[0-9a-fA-F]{6}", c) for c in water), "water is four hex colours like '859e81'")
    _need(150 <= depth <= 300, "depth must be 150-300")
    _need(bottom in ("mud", "sand", "mixed"), "bottom is 'mud', 'sand' or 'mixed'")
    _need(0 <= wind <= 10, "wind must be 0-10")
    _SPOTS[key] = dict(title=title, x=pin[0], y=pin[1], hint=hint, unlocker=unlocker, include=list(include),
                       custom=[n for n in include if n in mine], background=background,
                       foreground=foreground, extras=[tuple(e) for e in extras], water=tuple(water),
                       depth=depth, bottom=bottom, wind=wind)


def rename_area(text, name, description):
    """Put the area name into river.py's text."""
    for key, value in (('"Area",\\s*"halifax",', name), ('"halifax-desc",', description)):
        text, n = re.subn(rf"""({key}\s*)("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""",
                          lambda m: m.group(1) + repr(value), text)
        _need(n == 1, "river.py has changed; cannot rename the area")
    return text


# This text becomes src/my_spots.py
HOOKS = r'''
"""Generated by new_area_spot.py. Do not edit; edit that file instead."""
import re
from dataclasses import replace
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent


CURRENT = [None]   # the spot being built


def wants(key, name):
    return name in SPOTS_CONF[key]["include"]


def custom(key, tools):
    import life
    out = []
    for name in SPOTS_CONF[key]["custom"]:
        for n, c in enumerate(_module(name).creatures(key)):
            pics = [f if isinstance(f, Image.Image) else Image.open(HERE / ("custom_" + f)).convert("RGBA") for f in c["frames"]]
            label = "custom-%s-%d" % (name.replace("_", "-"), n + 1)
            seq = [("start", [tuple(step) for step in c["steps"]], [["start"]], 1)]
            out.append(life.track(*tools, label, label, (0, 0, c.get("depth", 3)), pics, seq))
    return out


def _module(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location("custom_" + name, HERE / ("custom_" + name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hide(track):
    """Keep the track but draw nothing and play nothing."""
    for seq in track["data"]["anims"]:
        for frame in seq["frames"]:
            frame.update(meshIndices=[0], sound="", effect="")
    return track


def _load(name, time):
    from habitat import LIGHT
    im = Image.open(HERE / name).convert("RGBA")
    # backgrounds and foregrounds get centred on a 1080 x 310 canvas
    layers = [c[k] for c in SPOTS_CONF.values() for k in ("background", "foreground")]
    if name in layers:
        canvas = Image.new("RGBA", (1080, 310))
        canvas.paste(im, ((1080 - im.width) // 2, 310 - im.height))
        im = canvas
    bands = [b.point(lambda v, m=m: min(255, round(v * m))) for b, m in zip(im.split(), LIGHT[time])]
    return Image.merge("RGBA", (*bands, im.getchannel("A")))


def apply(spots):
    """Replace every original spot with yours (region.SPOTS, edited in place)."""
    import beacon, bed, dolphin, fish, habitat, life, progress, region, scenery, tide, wind
    Spot = region.Spot
    spots[:] = [Spot(i, key, c["title"], c["x"], c["y"], c["hint"], "-")    # "-": no fish until new_fish.py
                for i, (key, c) in enumerate(SPOTS_CONF.items(), 1)]

    progress.SPOT_KEYS.clear()
    for s in spots:
        c = SPOTS_CONF[s.slug]
        habitat.WATER[s.slug] = (*c["water"], c["depth"])
        wind.FORCE[s.slug] = float(c["wind"])
        if c["unlocker"]:
            name = fish.ROSTER.get(c["unlocker"], c["unlocker"])
            progress.SPOT_KEYS[s.id] = ((c["unlocker"],), f"Catch a {name}, then tip Rusty.",
                                        (f"Nice catch, bud. {c['title']} is open.",))

    def blank(size=(1080, 310)):
        return Image.new("RGBA", size)

    def new_art(self, time):
        c = SPOTS_CONF[self.slug]
        base = _load(c["foreground"], time) if c["foreground"] else blank()
        for name, x, y in c["extras"]:
            base.alpha_composite(_load(name, time), (x, y))
        return base

    def new_far(self, time):
        c = SPOTS_CONF[self.slug]
        return _load(c["background"], time) if c["background"] else blank()

    Spot.art, Spot.far = new_art, new_far

    flats, paint, prop, dolphins, floor, tracks = (
        tide.flats, scenery.paint, life.prop, dolphin.anims, bed.bottom, life.tracks)

    def new_flats(spot, time):
        CURRENT[0] = spot.slug
        if not wants(spot.slug, "flats"):
            return blank()
        return flats(replace(spot, slug="island"), time)

    def new_floor(spot, top, time):
        CURRENT[0] = spot.slug
        import lagoon                # imported here: at startup it causes a circular import
        look = {"mud": "harbour", "sand": "island", "mixed": "mixed"}[SPOTS_CONF[spot.slug]["bottom"]]
        decorate = lagoon.decorate

        def mine(img, sp, top_, r):
            if wants(spot.slug, "bed-decor"):
                decorate(img, replace(sp, slug="creek" if sp.slug == "mixed" else sp.slug), top_, r)

        lagoon.decorate = mine
        try:
            return floor(replace(spot, slug=look), top, time)
        finally:
            lagoon.decorate = decorate

    def new_paint(*args):
        img = paint(*args)
        return img if wants(CURRENT[0], "props") else blank(img.size)

    def new_prop(*args):
        track = prop(*args)
        return track if wants(CURRENT[0], "props") else _hide(track)

    def new_dolphins(stock, *args):
        out = dolphins(stock, *args)
        if not wants(CURRENT[0], "dolphins"):
            for a in out:
                if a not in stock:
                    _hide(a)
        return out

    def new_tracks(spot, bank, top, tools):
        include, out = SPOTS_CONF[spot.slug]["include"], []
        for donor in sorted({DONOR[n] for n in include if n in DONOR}):
            stand_in = replace(spot, slug=donor, index=1 if donor == "harbour" else 2)
            for a in tracks(stand_in, bank, top, tools):
                label = re.sub(r"^[+-]\d+_halifax-", "", a["name"])
                kind = re.sub(r"\d+$", "", label)
                kind = "clouds" if kind == "cloud" else kind
                if kind in include and DONOR[kind] == donor:
                    out.append(a)
        if "beacon" in include:
            out.append(beacon.light(bank, tools))
        return out + custom(spot.slug, tools)

    tide.flats, scenery.paint, life.prop = new_flats, new_paint, new_prop
    dolphin.anims, bed.bottom, life.tracks = new_dolphins, new_floor, new_tracks
'''


def _strip(text):
    return re.sub(r"(?ms)^[ \t]*# >>> NEW_SPOT\n.*?# <<< NEW_SPOT\n", "", text)


def BUILD():
    """Write src/my_spots.py and hook it in."""
    _need((SRC / "region.py").is_file(), "put this file next to the src folder")
    _need(_SPOTS, "define at least one spot")
    _need(any(not c["unlocker"] for c in _SPOTS.values()), "at least one spot must have no unlocker")
    (SRC / "my_spots.py").write_text(
        HOOKS.lstrip() + f"\nSPOTS_CONF = {_SPOTS!r}\nDONOR = {DONOR!r}\n", encoding="utf-8")

    path = SRC / "region.py"
    text = _strip(path.read_text(encoding="utf-8")).rstrip("\n") + "\n"
    hook = "# >>> NEW_SPOT\nimport my_spots\nmy_spots.apply(SPOTS)\n# <<< NEW_SPOT\n"
    at = text.find("# >>> NEW_FISH")                # the fish list must come after the spots
    text = text + "\n" + hook if at < 0 else text[:at] + hook + text[at:]
    path.write_text(text, encoding="utf-8")

    path = SRC / "package.py"
    text = _strip(path.read_text(encoding="utf-8"))
    files = {f for c in _SPOTS.values() for f in
             [c["background"], c["foreground"], *(e[0] for e in c["extras"])] if f}
    if CUSTOM.is_dir():
        for p in [*CUSTOM.glob("*.py"), *CUSTOM.glob("*.png")]:
            shutil.copy2(p, SRC / ("custom_" + p.name))
            files.add("custom_" + p.name)
    files = sorted(files)
    anchor = "    subprocess.run([*args,'tides.py']"
    _need(text.count(anchor) == 1, "package.py has changed; cannot add art")
    block = (f"    # >>> NEW_SPOT\n    for name in {files!r}:\n"
             "        args.extend(['--add-data', name + ';.'])\n    # <<< NEW_SPOT\n")
    path.write_text(text.replace(anchor, block + anchor), encoding="utf-8")

    if _AREA:
        path = SRC / "river.py"
        path.write_text(rename_area(path.read_text(encoding="utf-8"), **_AREA), encoding="utf-8")
    names = dict(keys={k: c["unlocker"] for k, c in _SPOTS.items()}, area=_AREA)
    (SRC / "spot_names.json").write_text(json.dumps(names), encoding="utf-8")
    for key, c in _SPOTS.items():
        print(f"{key:16}{c['title']:24}{'opens with ' + c['unlocker'] if c['unlocker'] else 'open'}")


def test_spot(key, time="day", seconds=4, open_it=True):
    """Draw one spot to preview_<key>_<time>.png and open it. Run after BUILD().

    A still frame, `seconds` into the animation. The riverbed shape is approximate,
    and dolphins, the beacon and the game's own props are not drawn.
    """
    _need(key in _SPOTS, f"unknown spot '{key}'. Yours: {list(_SPOTS)}")
    _need(time in ("dawn", "day", "dusk", "night"), "time is dawn, day, dusk or night")
    sys.path.insert(0, str(SRC))
    from unittest.mock import patch
    from PIL import Image
    import region, life, habitat, bed, tide, motion_check, my_spots
    spot = next(s for s in region.SPOTS if s.slug == key)

    ground = {"segments": [{"x": x, "y": 373} for x in (0, 80, *range(176, 1774, 100), 1773, 1964)]}
    top = habitat.configure({"paletteColours": []}, spot, ground)

    def capture(*a):
        name, label, root, pics, seqs = a[-5:]
        return dict(name="+0_halifax-" + label, draw=(root, pics, seqs))

    with patch.object(life, "track", capture):
        found = life.tracks(spot, {"pos": {"x": 0, "z": 38}}, top, ())
    shown = sorted(found, key=lambda a: -a["draw"][0][2])

    sky = {"day": "#8fd0e0", "dusk": "#9a9ab8", "dawn": "#d9b6ae", "night": "#141d38"}[time]
    im = Image.new("RGBA", (1080, 683), sky)
    layers = [(60, spot.far(time)), (38, spot.art(time)), (35, tide.flats(spot, time))]
    water_done = False

    def water():
        im.alpha_composite(bed.water(time, key).crop((380, 0, 1460, 373)), (0, 310))
        im.alpha_composite(bed.bottom(spot, top, time).crop((380, 0, 1460, 373)), (0, 310))

    for track in shown:
        (x, y, z), pics, seqs = track["draw"]
        while layers and layers[0][0] >= z:
            im.alpha_composite(layers.pop(0)[1])
        if not layers and not water_done:
            water()
            water_done = True
        i, dx, dy, _ = motion_check.playing(seqs, time, seconds * 1000)
        if i is None:
            continue
        a = pics[i]
        left, up = round(540 + x + dx - a.width / 2), round(310 - y - dy - a.height / 2)
        if left < 1080 and up < 683 and left + a.width > 0 and up + a.height > 0:
            im.alpha_composite(a, (max(0, left), max(0, up)), (max(0, -left), max(0, -up)))
    for _, layer in layers:
        im.alpha_composite(layer)
    if not water_done:
        water()
    out = ROOT / f"preview_{key}_{time}.png"
    im.resize((2160, 1366), Image.Resampling.NEAREST).convert("RGB").save(out)
    print("Wildlife shown:", ", ".join(sorted({re.sub(r"^\+0_halifax-|\d+$", "", a["name"]) for a in shown})) or "none")
    print("Preview:", out.name)
    if open_it and hasattr(os, "startfile"):
        os.startfile(out)


# ===================== YOUR AREA AND SPOTS (edit below) =====================
if __name__ == "__main__":
    coast = new_area("Oregon Coast", "Fish the waters off Tillamook Head.")

    new_spot(
        area=coast,
        key="tillamook",
        title="Tillamook Rock",
        pin=(79, -69),
        hint="Fish the rocks below Terrible Tilly.",
        unlocker=None,              # open from the start
        water=("3a4a5c", "0f1720", "34465a", "5a6878"),
        include=["weed"],
        background="tilly_bg.png",            # e.g. "tilly_back.png" (1080x310)
        foreground=None,            # e.g. "tilly_front.png" (1080x310)
        depth=236,          # how deep the riverbed is, 150-300
        bottom="mud",     # "mud", "sand" or "mixed"
        wind=8,             # 0-10
    )
    # A locked second spot would look like this:
    # new_spot(coast, key="head", title="Tillamook Head", pin=(20, -30),
    #          hint="Under the cliffs.", unlocker="lorem-ipsum")

    BUILD()
    test_spot("tillamook", "day")