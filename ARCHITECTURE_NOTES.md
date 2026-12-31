# Architecture notes (phase 1: fish)

## The big picture

| Term | What it is | Defined in |
|---|---|---|
| **Area** | Area is the whole region (Halifax River) | `river.py` (`id="halifax"`), drawn by `travelmap.py` |
| **Spot** | A fishing location inside the area that you click to go fishing (Harbour Village, North Jetty...) | `region.py`, `SPOTS` |
| **Zone** | One of ten invisible swim boxes (0-9) inside a spot | numbers in `river.py`, `ZONES` |
| **Fish** | A species: name, picture, size, behavior | several files, below |

- A spot's list decides **whether** a fish is there.
- The fish's zone decides **where in the water** it is. It is one number per fish, the same for every spot.
- The riverbed differs by spot, so `lift_spawns` (`harbour.py`) may push a box up.

The files live in `src`. Edits show up only after you rebuild.

## region.py: spots

Each `Spot` has: number, `slug` (internal id), title, map x, map y, hint, fish list.

**Example:** add tarpon to Harbour Village by adding `tarpon` to its fish list.

```python
"sheepshead spadefish ... sea-robin tarpon",
```

- Change titles and hints freely. Leave `slug` alone: scenery code depends on it.
- Some hints are replaced by unlock text from `progress.py`.
- **Art:** none for a fish change. Spot scenery is phase 2.

## fish.py: names and pictures

`ROSTER` maps slug to in-game name. The rest cuts each fish out of an art file.

**Example:** `'tarpon': 'Silver Lorem',`

**Art:**

| File | Fish (left to right, top to bottom) |
|---|---|
| `catches.png` | jack crevalle, puffer / lane snapper, grouper / cutlassfish, black drum |
| `catches2.png` | seatrout, snook / tarpon, croaker / bull shark, cownose ray |
| `catches3.png` | sea robin, toadfish (top left and bottom left cells) |
| `grid0.jpg`, `grid1.jpg`, `snapper.jpg` | the other fish, on green backgrounds |

To redraw a fish: paint over its cell. Keep the image size, face right, stay inside the cell and keep the background transparent. A new image file must also be listed in `package.py` (`new_fish.py` does this).

## biology.py: size and behavior

```python
"tarpon": Fish((51, 48), (26, 7), 98.4, 355, "law text",
               "school", "aggressive", "breacher", "ninja", "rare", "FB"),
```

Usual (inches, pounds), smallest, longest, heaviest, law, idle, chase, fight, flee, rarity, source code.

- A weight in `RECORD` caps the heaviest.

| Setting | Choices |
|---|---|
| idle | hoverer, predator, school, ambusher, drifter |
| chase | tentative, steady, aggressive, skittish |
| fight | diver, zigzag, charger, breacher |
| flee | stoic, cautious, ninja, goldfish, ghost |
| rarity | common, uncommon, rare |

**Example:** change `"rare"` to `"common"` to see tarpon more often. **Art:** none. Size changes rescale the picture automatically.

## river.py: tackle, zones, building

- `TACKLE`: stamina, speed, lures that work.
- `BAITS`: baits and which fish get a bonus.
- `ZONES`: swim box per fish. `SOLITARY`: fish that don't school.
- `populate`: places fish in each spot.

**Example:** `"tarpon": 4,` in `ZONES` puts tarpon in the deep band.

To move a fish sideways at one spot, add this in `populate` under `s["fish"] = PREFIX + k`:

```python
if k == "tarpon" and spot.slug == "jetty":
    s["worldBounds"].update(x=-200.0, width=150.0)   # smaller x = farther left
```

**Art:** none for these. Bait icons are in `baits.png`.

## progress.py: Rusty, unlocks, trophies

- `SPOT_KEYS`: fish needed to unlock each spot, plus Rusty's lines.
- `RULES`: lines Rusty says for certain catches.
- `MOUNTS`: the two legends on his wall.

**Example:** to unlock Dunlawton with only a pinfish, change its fish to `("pinfish",)` and update the hint text beside it. The trailing comma matters.

**Art:** none. Trophy pictures are made from the fish's own art.

## Adding a fish with new_fish.py

1. Save `new_fish.py` in the project's top folder.
2. Edit the `NEW_FISH(...)` block at the bottom. One block per fish.
3. It replaces `fish.py`, `river.py`, `biology.py` and `progress.py` with originals plus your fish. **Hand edits in those four are overwritten** (a backup is kept).

## Workflow

1. Close Cast n Chill.
2. Edit `new_fish.py` or art.
3. From the project's top folder:

```powershell
src\.venv\Scripts\python.exe new_fish.py
cd src
.\.venv\Scripts\python.exe package.py
& "${env:ProgramFiles(x86)}\NSIS\makensis.exe" setup.nsi
.\Tides-of-the-Halifax-Setup.exe
cd ..
```

4. In the launcher: **Remove expansion**, then **Play Halifax River**.
5. Test one change at a time, then commit it with Git.

Note: some of the project's own tests expect exactly the original 28 fish, so they will fail after you add one.
