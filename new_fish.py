"""Add fish to the mod (Tides of the Halifax fork).

WHERE: save this in the project's top folder (the one that contains src).
EDIT:  only the "YOUR FISH" section at the bottom. One NEW_FISH(...) call per fish.
RUN:   src\\.venv\\Scripts\\python.exe new_fish.py
Then rebuild (see ARCHITECTURE_NOTES.md).

WHAT IT CHANGES in src:
  fish.py, river.py, biology.py, progress.py
      REPLACED with the original from GitHub plus your fish. Hand edits to these
      four are overwritten, so keep your changes in this script.
  region.py, package.py
      Your local copy is kept; a marked block is added.
Old copies go to a backup_... folder first. Running it again is safe.
To remove a fish, delete its NEW_FISH call and run again.
"""
import json
import re
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

# Pinned to the version this script was written against. "main" gets his newest,
# which may no longer match the places this script inserts into.
REF = "623eac16ba26c660242de6e8ba6cacf8091a4b9a"
URL = "https://raw.githubusercontent.com/MichaelAPerry/tides-of-the-halifax/{}/src/{}"
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"

IDLE = ("hoverer", "predator", "school", "ambusher", "drifter")
CHASE = ("tentative", "steady", "aggressive", "skittish")
FIGHT = ("diver", "zigzag", "charger", "breacher")
FLEE = ("stoic", "cautious", "ninja", "goldfish", "ghost")
RARITY = ("common", "uncommon", "rare")
LURES = ("jighead", "float", "dropshot", "swimbait", "glidebait")
BAITS = ("live-shrimp", "frozen-shrimp", "fiddler", "mullet", "cut-bait")

_FISH = []

def _names():
    """Your spots and area, written by new_area_spot.py."""
    path = SRC / "spot_names.json"
    if not path.is_file():
        raise SystemExit("Run new_area_spot.py first.")
    return json.loads(path.read_text(encoding="utf-8"))


def NEW_FISH(
    slug,                 # internal id: lowercase and dashes, e.g. "ling-cod"
    name,                 # name shown in game
    spots,                # your spot keys, e.g. ["tillamook"]
    zone,                 # 0-9, see ZONES below
    usual,                # (inches, pounds) typical catch
    smallest,             # (inches, pounds)
    largest,              # (inches, pounds)
    law="Lorem ipsum dolor sit amet",   # "what you may keep" text
    idle="ambusher",      # how it swims when left alone (IDLE)
    chase="steady",       # how it goes after a lure (CHASE)
    fight="diver",        # how it fights on the line (FIGHT)
    flee="stoic",         # how it flees (FLEE)
    rarity="common",      # RARITY
    stamina=3,            # 1-5
    speed=3,              # 1-5
    lures=("float",),     # one or more of LURES
    baits=(),             # optional, from BAITS: baits that give a bonus
    solitary=False,       # True = one at a time, False = a school
    art_file="catches.png",   # transparent PNG in src, fish facing RIGHT
    art_cell=(0, 0),      # (column, row) on a sheet; None = the file is one fish
    swim_box=None,        # optional {spot: (x, width)}: left/right range per spot
    rusty_says=(),        # optional: up to 6 lines Rusty says about this fish
):
    """Register one fish. Nothing is written until BUILD() runs.

    ZONES: ten invisible "swim boxes" copied from the original game, numbered 0-9.
    A box sets depth and left/right range. The number is per FISH, not per spot;
    the riverbed at a spot may push the box up. I don't know each box's exact
    depth (it lives in the game files), so copy a fish that swims where you want:
      0 sheepshead, spadefish          5 mangrove-snapper, sailcat, seatrout
      1 pinfish, cutlassfish           6 bonnethead, jack-crevalle, cownose-ray
      2 sharpnose, tarpon              7 whiting, redfish, black-drum, snook
      3 blacktip, grouper, bull-shark  8 hardhead, croaker
      4 flounder, ray (deep, thin)     9 lizardfish, puffer, sea-robin, toadfish

    swim_box: smaller x is farther left. Try values and watch, e.g.
      {"tillamook": (-200, 150)}. Spots you leave out use the zone's own range.

    MOVEMENT: no style keeps a fish perfectly still. "ambusher" (lizardfish,
    flounder) is the closest to sitting and waiting.

    ART: (column, row) counts from 0. catches.png, catches2.png are 2 wide x 3
    tall. Pointing at a used cell REUSES that picture. For new art, save your own
    transparent PNG in src and use art_cell=None.
    """
    def need(ok, msg):
        if not ok:
            raise ValueError(f"NEW_FISH('{slug}'): {msg}")

    def one_of(label, value, allowed):
        need(value in allowed, f"{label}={value!r} is not valid. Choose from {', '.join(allowed)}")

    need(isinstance(slug, str) and re.fullmatch(r"[a-z]+(-[a-z]+)*", slug), "slug must be lowercase words joined by dashes")
    need(slug not in [f["slug"] for f in _FISH], "you called this slug twice")
    need(isinstance(name, str) and name.strip(), "name is empty")
    need(isinstance(law, str), "law must be text")
    for label, value in (("spots", spots), ("lures", lures), ("baits", baits), ("rusty_says", rusty_says)):
        need(isinstance(value, (list, tuple)), f"{label} must be a list, e.g. [\"a\"]")
    need(spots, "list at least one spot")
    for s in spots:
        one_of("spot", s, tuple(_names()["keys"]))
    need(lures, "list at least one lure")
    for x in lures:
        one_of("lure", x, LURES)
    for x in baits:
        one_of("bait", x, BAITS)
    need(type(zone) is int and 0 <= zone <= 9, "zone must be a whole number 0-9")
    for label, value, allowed in (("idle", idle, IDLE), ("chase", chase, CHASE), ("fight", fight, FIGHT),
                                  ("flee", flee, FLEE), ("rarity", rarity, RARITY)):
        one_of(label, value, allowed)
    need(type(stamina) is int and 1 <= stamina <= 5, "stamina must be 1-5")
    need(type(speed) is int and 1 <= speed <= 5, "speed must be 1-5")
    for label, pair in (("smallest", smallest), ("usual", usual), ("largest", largest)):
        need(isinstance(pair, (list, tuple)) and len(pair) == 2 and all(
            isinstance(v, (int, float)) and v > 0 for v in pair), f"{label} must be (inches, pounds), both above 0")
    for i, unit in enumerate(("inches", "pounds")):
        need(smallest[i] < usual[i] < largest[i], f"{unit} must go smallest < usual < largest")
    #need(largest[1] <= 700, "largest weight over 700 lb is beyond anything in the mod")
    need(len(rusty_says) <= 6, "rusty_says allows 6 lines at most")
    if swim_box:
        for s, box in swim_box.items():
            need(s in spots, f"swim_box has '{s}', which is not in spots")
            need(len(box) == 2 and box[1] >= 20, "swim_box values are (x, width) with width 20 or more")

    path = SRC / art_file
    need(Path(art_file).name == art_file and art_file.lower().endswith(".png"), "art_file must be a .png name, no folders")
    need(path.is_file(), f"{path} not found")
    if art_cell is not None:
        need(len(art_cell) == 2 and art_cell[0] in (0, 1) and art_cell[1] in (0, 1, 2),
             "art_cell is (column 0-1, row 0-2) or None")
    try:
        from PIL import Image
    except ImportError:
        raise SystemExit("Run with src\\.venv\\Scripts\\python.exe (it has the image library).")
    with Image.open(path) as im:
        im = im.convert("RGBA")
        if art_cell is not None:
            w, h = im.width // 2, im.height // 3
            im = im.crop((art_cell[0] * w, art_cell[1] * h, (art_cell[0] + 1) * w, (art_cell[1] + 1) * h))
        alpha = im.getchannel("A")
        need(alpha.getextrema()[0] < 115, f"{art_file} needs a transparent background")
        need(alpha.point(lambda a: 255 if a >= 115 else 0).getbbox(), "that picture or cell is empty")

    _FISH.append(dict(
        slug=slug, name=name, spots=list(spots), zone=zone, usual=tuple(usual), smallest=tuple(smallest),
        largest=tuple(largest), law=law, idle=idle, chase=chase, fight=fight, flee=flee, rarity=rarity,
        stamina=stamina, speed=speed, lures=" ".join(lures), baits=list(baits), solitary=solitary,
        art_file=art_file, art_cell=None if art_cell is None else tuple(art_cell),
        swim_box=dict(swim_box or {}), rusty_says=tuple(rusty_says)))


def _insert(text, anchor, block, file, indent="", after=False):
    """Put a marked block just before (or after) the one line containing anchor."""
    if text.count(anchor) != 1:
        raise SystemExit(f"{file}: expected exactly one {anchor!r}. Nothing was changed.")
    at = text.index(anchor)
    at = text.index("\n", at) + 1 if after else text.rfind("\n", 0, at) + 1
    body = "".join(indent + line + "\n" for line in block.splitlines())
    return f"{text[:at]}{indent}# >>> NEW_FISH\n{body}{indent}# <<< NEW_FISH\n{text[at:]}"


def _strip(text):
    return re.sub(r"(?ms)^[ \t]*# >>> NEW_FISH\n.*?# <<< NEW_FISH\n", "", text)


def BUILD():
    """Download originals, add every registered fish, check everything, then write."""
    spots = _names()["keys"]             # {spot key: unlocker fish or None}
    for key in spots:
        if not any(key in f["spots"] for f in _FISH):
            raise SystemExit(f"Spot '{key}' has no fish. Add it to a NEW_FISH spots list.")
    reach = {k for k, u in spots.items() if not u}
    while True:
        more = {k for k, u in spots.items() if any(f["slug"] == u and reach & set(f["spots"]) for f in _FISH)}
        if more <= reach:
            break
        reach |= more
    stuck = set(spots) - reach
    if stuck:
        raise SystemExit(f"These spots can never unlock: {sorted(stuck)}. Check each unlocker is a fish "
                         "you defined, and that it swims somewhere open.")
    if not (SRC / "region.py").is_file():
        raise SystemExit("Put new_fish.py in the project's top folder, next to src.")

    def original(name):
        with urllib.request.urlopen(URL.format(REF, name), timeout=30) as r:
            return r.read().decode("utf-8").replace("\r\n", "\n")

    fish, river, bio, prog = (original(n) for n in ("fish.py", "river.py", "biology.py", "progress.py"))
    region = _strip((SRC / "region.py").read_text(encoding="utf-8"))
    package = _strip((SRC / "package.py").read_text(encoding="utf-8"))
    for f in _FISH:
        if re.search(rf"['\"]{f['slug']}['\"]", fish):
            raise SystemExit(f"'{f['slug']}' already exists in the mod. Pick another slug.")

    k = lambda f: repr(f["slug"])

    # fish.py: the name and where the picture comes from
    fish = _insert(fish, "SHEETS = (", "\n".join(f"ROSTER[{k(f)}] = {f['name']!r}" for f in _FISH), "fish.py")
    art = {f["slug"]: (f["art_file"], f["art_cell"]) for f in _FISH}
    fish = _insert(fish, "    if slug=='mangrove-snapper':", f"""mine = {art!r}
if slug in mine:
    file, cell = mine[slug]
    im = Image.open(Path(__file__).with_name(file)).convert('RGBA')
    if cell is not None:
        w, h = im.width // 2, im.height // 3
        im = im.crop((cell[0] * w, cell[1] * h, (cell[0] + 1) * w, (cell[1] + 1) * h))
    im.putalpha(im.getchannel('A').point(lambda a: 255 if a >= 115 else 0))
    return im.crop(im.getbbox())""", "fish.py", indent="    ")

    # biology.py: size and behaviour
    bio = _insert(bio, "def limits(k):", "\n".join(
        f"FISH[{k(f)}] = Fish({f['usual']}, {f['smallest']}, {f['largest'][0]}, {f['largest'][1]}, {f['law']!r},\n"
        f"    {f['idle']!r}, {f['chase']!r}, {f['fight']!r}, {f['flee']!r}, {f['rarity']!r}, 'custom')"
        for f in _FISH), "biology.py")

    # river.py: lures, baits, zone, schooling, swim boxes
    river = _insert(river, "import biology", "\n".join(
        f"TACKLE[{k(f)}] = ({f['stamina']}, {f['speed']}, {f['lures']!r})" for f in _FISH), "river.py")
    lines = [f"BAITS[{b!r}] = (*BAITS[{b!r}][:2], BAITS[{b!r}][2] + ' ' + {k(f)})" for f in _FISH for b in f["baits"]]
    if lines:
        river = _insert(river, "def pointer(pid):", "\n".join(lines), "river.py")
    lines = [f"ZONES[{k(f)}] = {f['zone']}" for f in _FISH]
    lines += [f"SOLITARY += ({k(f)},)" for f in _FISH if f["solitary"]]
    boxes = {(f["slug"], s): tuple(map(float, b)) for f in _FISH for s, b in f["swim_box"].items()}
    lines.append(f"SWIM_BOX = {boxes!r}")
    river = _insert(river, "def populate(scene, spot):", "\n".join(lines), "river.py")
    river = _insert(river, 's["fish"] = PREFIX + k', """if (k, spot.slug) in SWIM_BOX:
    x, width = SWIM_BOX[k, spot.slug]
    s["worldBounds"].update(x=x, width=width)""", "river.py", indent="        ", after=True)

    # progress.py: Rusty's optional lines
    lines = [f"RULES['halifax-rule-' + {k(f)}] = ({k(f)}, {f['rusty_says']!r})" for f in _FISH if f["rusty_says"]]
    if lines:
        prog = _insert(prog, "MOUNTS = {", "\n".join(lines), "progress.py")

    # region.py: only your fish, at your spots
    add = {f["slug"]: f["spots"] for f in _FISH}
    region = region.rstrip("\n") + f"""

# >>> NEW_FISH
from dataclasses import replace
_ADD = {add!r}
SPOTS[:] = [replace(s, catches=" ".join(k for k, v in _ADD.items() if s.slug in v) or "-") for s in SPOTS]
# <<< NEW_FISH
"""

    area = _names()["area"]
    if area:
        import new_area_spot
        river = new_area_spot.rename_area(river, **area)

    # package.py: pack any new picture into the .exe
    new_art = sorted({f["art_file"] for f in _FISH if f"'{f['art_file']}'" not in package})
    if new_art:
        package = _insert(package, "subprocess.run([*args,'tides.py']",
                          f"for name in {new_art!r}:\n    args.extend(['--add-data', name + ';.'])",
                          "package.py", indent="    ")

    out = {"fish.py": fish, "river.py": river, "biology.py": bio, "progress.py": prog,
           "region.py": region, "package.py": package}
    for name, text in out.items():
        compile(text, name, "exec")          # catch syntax errors before writing

    backup = Path(tempfile.mkdtemp(prefix=time.strftime("backup_%Y%m%d_%H%M%S_"), dir=ROOT))
    for name, text in out.items():
        shutil.copy2(SRC / name, backup / name)
        (SRC / name).write_text(text, encoding="utf-8")

    # Load the result and check each fish really works. Undo if not.
    sys.path.insert(0, str(SRC))
    sys.dont_write_bytecode = True
    try:
        import biology, fish as art_module, region as regions
        for f in _FISH:
            for table in biology.curves(f["slug"]):
                if not table["min"] < table["avg"] < table["max"]:
                    raise ValueError(f"{f['slug']}: sizes don't make a usable curve. Spread them out more.")
            art_module.fish(f["slug"], 64, 64)
            assert any(f["slug"] in s.catches.split() for s in regions.SPOTS)
    except Exception:
        for name in out:
            shutil.copy2(backup / name, SRC / name)
        print("Check failed. Your files were restored.")
        raise
    for s in regions.SPOTS:
        size = len(", ".join(art_module.ROSTER[x] for x in s.catches.split()))
        if size > 140:
            print(f"WARNING: fish names at '{s.slug}' total {size} characters; the mod's own test "
                  "allows 140. Use a shorter name or fewer fish there.")
    print(f"Custom fish now in the mod: {', '.join(f['slug'] for f in _FISH) or 'none'}. Backup: {backup.name}")


# ===================== YOUR FISH (edit below) =====================
if __name__ == "__main__":
    NEW_FISH(
        slug="oarfish",
        name="Giant Oarfish",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=9,
        usual=(300, 20),
        smallest=(200, 15),
        largest=(500, 30),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches.png",
        art_cell=(0, 0),
        rusty_says=["Beware this harbringer of doom, an resident of unknown abysses."],
    )
    NEW_FISH(
        slug="angler",
        name="Black Anglerfish",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=0,
        usual=(14, 2),
        smallest=(8, 0.4),
        largest=(30, 20),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches.png",
        art_cell=(1, 0),
        rusty_says=["A visitor from the hadopelagic, yearning to rise to the Sun."],
    )
    NEW_FISH(
        slug="sawfish",
        name="Broad Sawfish",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(300, 200),
        smallest=(200, 150),
        largest=(500, 300),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches.png",
        art_cell=(0, 1),
        rusty_says=["A dangerous tyrant from the muck at the bottom of the sea."],
    )
    NEW_FISH(
        slug="lingcod",
        name="Lingcod",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(14, 2),
        smallest=(8, 0.4),
        largest=(60, 50),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches.png",
        art_cell=(1, 1),
        rusty_says=["A pedestrian pescetarian known up and down the coast."],
    )
    NEW_FISH(
        slug="goblin",
        name="Goblin Shark",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(60, 20),
        smallest=(20, 5),
        largest=(120, 400),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches.png",
        art_cell=(0, 2),
        rusty_says=["A power-mad fiend, said to be blazed in the fires of Hell itself."],
    )
    NEW_FISH(
        slug="hatchet",
        name="Hatchet Fish",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(20, 10),
        smallest=(8, 0.4),
        largest=(30, 20),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches.png",
        art_cell=(1, 2),
        rusty_says=["Tremble at the sight of this berserker, hitman from the depths."],
    )
    NEW_FISH(
        slug="bass",
        name="White Sea Bass",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(60, 20),
        smallest=(20, 5),
        largest=(120, 400),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches_2.png",
        art_cell=(0, 0),
        rusty_says=["A delicious dish, a gorgeous fish."],
    )
    NEW_FISH(
        slug="metroid",
        name="Larval Metroid",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(30, 15),
        smallest=(8, 0.4),
        largest=(50, 40),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches_2.png",
        art_cell=(1, 0),
        rusty_says=["An extraterrestrial child, visiting our Earth from the Stars."],
    )
    NEW_FISH(
        slug="carrion",
        name="Carrion",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(14, 2),
        smallest=(8, 0.4),
        largest=(120, 2000),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches_2.png",
        art_cell=(0, 1),
        rusty_says=["An amorphous blob of unknown origin. Beware its grasp."],
    )
    NEW_FISH(
        slug="lionfish",
        name="Lionfish",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(14, 2),
        smallest=(12, 1),
        largest=(30, 30),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches_2.png",
        art_cell=(1, 1),
        rusty_says=["A venomous midwater stalker. Its barbs are worse than its bite."],
    )
    NEW_FISH(
        slug="b-grouper",
        name="Black Grouper",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(60, 100),
        smallest=(40, 20),
        largest=(96, 800),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches_2.png",
        art_cell=(0, 2),
        rusty_says=["Overlarge cretin of the depths. Its hunger knows no bounds."],
    )
    NEW_FISH(
        slug="barry",
        name="Barracuda",               # keep short: see the 140-character warning
        spots=["tillamook"],
        zone=1,
        usual=(60, 20),
        smallest=(20, 5),
        largest=(72, 150),
        law="Lorem ipsum dolor sit amet",
        idle="ambusher",            # closest to "doesn't move"
        lures=["float"],
        solitary=False,
        art_file="tilly_catches_2.png",
        art_cell=(1, 2),
        rusty_says=["A razor-sharp predator built for speed. Fear its power!"],
    )
    # Second fish? Copy the NEW_FISH(...) block here and change the values.
    BUILD()