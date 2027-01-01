# Torch's mod kit

## Initial Requirements
	Have Cast 'n' Chill.
	Install Python 3 and NSIS.
	`python -m pip install PySide6`. 

## The short version
1. `python spot_gui_generator.py`: set the area, make your first spot (no unlocker), **Implement**.
2. `python new_fish_gui.py`: make fish for that spot, **Implement** each one.
3. More spots? Implement the spot, then its fish. For a locked spot, implement its unlocker fish first.
4. Run `powershell -ExecutionPolicy Bypass -File .\build.ps1`

Every spot needs at least one fish before you build.

## Draft vs. Implement
- **Save draft** stores your work in `drafts\spot\` or `drafts\fish\`, one file each. The game is not affected. **Load...** opens drafts or anything already in the game.
- **Implement** shows the data, then writes `spots.json` or `fish.json`, which `new_area_spot.py` and `new_fish.py` read.
- Never edit `.py` code to add content. Delete a `.draft` to reload from the `.json`.

## Where files go
| Folder | What goes there |
|---|---|
| project folder | `shader.py`, the editors, `new_*.py`, `build.ps1`, `setup_editor.py`, drafts, your title picture |
| `src\` | pictures for scenery and fish (the editors copy them for you) |
| `custom\` | effects such as `glow.py` and `weed.py`, plus their PNGs |

Files starting `gui_` or `custom_` are made automatically. Don't edit them. A picture is not copied over one with the same name, so give changed art a new name.

## Spot editor
- **Add image**, drag a box to crop it. Several boxes make an animation.
- Layers: `back` (far, starts locked), `front` (near shore), `sprite` (underwater or animated).
- Left-click picks, drag on empty space picks several, right-click picks a locked image, Delete removes.
- **Add effect** places a file from `custom\`. Drag it, then tune its settings on the right.
- Tick **Shader** on an image for tint, see-through, glow, color split, wave, static, fade and pulse. Ctrl+Z undoes.
- **Settings:** load a game screenshot, line it up, and adjust the yellow box to match.
- **True preview** implements first, then shows a fuller render.
- Give a locked spot an **Unlocker** fish. At least one spot stays open.

## Fish editor
- **Pick art:** drag a box around one fish, facing right, transparent background.
- **spots:** your spot keys. Every spot needs at least one fish.
- Hover for help. Zone notes are at the top of `new_fish_gui.py` (`ZONE_NOTES`).

## Making your own effect
Put settings in CAPITALS with a comment; they become knobs:

```python
COUNT = 14   # how many
```

The file also needs a `creatures(spot_key)` function. Copy `glow.py` to start.

## What build.ps1 does
1. `new_area_spot.py`: applies spots, copies `custom\` into `src\`.
2. `new_fish.py`: applies fish. It replaces `fish.py`, `river.py`, `biology.py` and `progress.py` in `src\`.
3. `setup_editor.py`: your name, text and title picture (edit the settings at its top).
4. Removes the installed mod, builds the launcher and installer, then runs the installer.

It stops at the first error. Read the last red lines. Close Cast n Chill before building.

## Credit
Built on [Tides of the Halifax](https://github.com/MichaelAPerry/tides-of-the-halifax) by Michael Perry (MIT code). Keep his `LICENSE`.
