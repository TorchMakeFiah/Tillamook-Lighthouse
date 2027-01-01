r"""SPOT EDITOR.  Install once: python -m pip install PySide6   Run: python spot_gui_generator.py

WHAT IT DOES: edits your areas/spots and art, then writes the bottom section of
FILES: Implement writes spots.json, which new_area_spot.py reads. Ctrl+Z undoes. "Save draft" keeps drafts\\spots\\<key>.draft;
Order: Forward / Backward / To front / To back. "True preview" renders a throwaway
copy and saves nothing. "Fish" shows this spot's implemented fish to scale.
"Load" opens drafts or spots already in the game. Effects drag and delete like images. ONE spot is open at a time: New, Load, then
Implement adds or updates just that one (it refuses if something is wrong).
SHADER: tick the box on an image to use shader.py.
FILES: "Save draft"
IMAGES: Add image takes a PNG (drag a box to crop) or an animated GIF.
LAYERS: sprite (nearest, may be underwater or animated) is above foreground
("front"), which is above background ("back", far away, slides slowest). Back and
front must stay above the water. Inside one layer each image or effect has a
number, 1 = frontmost; type a new one and the others shuffle along.
Wheel = scale, drag = move, box-drag = pick several, Delete removes. Locked things
ignore left-click: RIGHT-CLICK to pick them. "Show fish" draws the fish to scale.
FILES: "Save draft" (Ctrl+S) writes a .draft file only. "Implement" changes
new_area_spot.py. Settings moves the yellow box or overlays a game screenshot.
Layers: back/front are flattened above the waterline; sprite = can be underwater
or animated (written as a file in custom\\).
The canvas is an instant SKETCH. "True preview" builds and shows the real render.
"""

# --- launched the "wrong" way (right-click > Python)? Switch to the Python on PATH.
import os, shutil, subprocess, sys, traceback


def _tell(text):
    """Show a message even when there is no console."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text[-1800:], "Editor problem", 0x10)
    else:
        print(text)


def _report(*error):
    _tell("".join(traceback.format_exception(*error)))


if __name__ == "__main__":
    # No black console window: hand over to pythonw.exe (the windowless Python).
    if os.name == "nt" and os.path.basename(sys.executable).lower() == "python.exe":
        windowless = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if os.path.exists(windowless):
            subprocess.Popen([windowless, os.path.abspath(__file__)])
            sys.exit(0)
    if sys.stdout is None:                   # pythonw has nowhere to print
        sys.stdout = sys.stderr = open(os.devnull, "w")
    sys.excepthook = _report                 # errors appear in a message box
    try:
        import PIL, PySide6
    except ImportError as missing:
        other = shutil.which("python")
        if other and not os.environ.get("TORCH_RELAUNCHED"):
            os.environ["TORCH_RELAUNCHED"] = "1"
            sys.exit(subprocess.call([other, os.path.abspath(__file__)]))
        _tell(f"{missing}\nRun: python -m pip install PySide6 pillow\n(this Python is {sys.executable})")
        sys.exit(1)
import ast, copy, json, random, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageEnhance, ImageSequence
from PySide6.QtCore import Qt, QTimer, QElapsedTimer, QRectF
from PySide6.QtGui import QPainterPath, QColor, QImage, QPainter, QPen, QPixmap, QKeySequence, QShortcut
from PySide6.QtWidgets import *
import shader

ROOT = Path(__file__).resolve().parent
SRC, CUSTOM, STATE = ROOT / "src", ROOT / "custom", ROOT / "spot_gui.json"
OPTIONS = ROOT / "gui_settings.json"
MAIN = 'if __name__ == "__main__":'


def read_json(name, fallback):
    path = ROOT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else fallback


def into_src(file):
    """Copy a picture into src unless one of that name is already there."""
    dest = SRC / Path(file).name
    if not dest.exists():
        shutil.copy2(file, dest)
    return dest.name


def knob(form, label, lo, hi, value, changed, tip=""):
    """Dial + typed number, kept in step."""
    row, dial, box = QHBoxLayout(), QDial(), QSpinBox()
    for w in (dial, box):
        w.setRange(lo, hi); w.setValue(value); w.setToolTip(tip)
    dial.setFixedSize(40, 40)
    dial.valueChanged.connect(box.setValue)
    box.valueChanged.connect(lambda v: (dial.setValue(v), changed(v)))
    row.addWidget(dial); row.addWidget(box)
    form.addRow(f"{label} ({lo} to {hi})", row)
    return box


def pixmap(im):
    im = im.convert("RGBA")
    return QPixmap.fromImage(QImage(im.tobytes(), im.width, im.height, im.width * 4, QImage.Format_RGBA8888).copy())


def load_module(name):
    """Load custom\\<name>.py the way the build does (copied to src as custom_*)."""
    import importlib.util
    for f in [*CUSTOM.glob("*.py"), *CUSTOM.glob("*.png")]:
        shutil.copy2(f, SRC / ("custom_" + f.name))
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))
    spec = importlib.util.spec_from_file_location("custom_" + name, SRC / f"custom_{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


class Drafts:
    """Menu bar, draft files, help and the unsaved-work warning (both editors)."""
    def setup_drafts(self, bar, kind, help_text):
        """kind is "spot" or "fish"; ID is the field that names one."""
        self.kind, self.ID = kind, "key" if kind == "spot" else "slug"
        self.folder, self.history, self.last = ROOT / "drafts" / kind, [], None
        QShortcut(QKeySequence("Ctrl+Z"), self, self.undo)
        watch = QTimer(self); watch.timeout.connect(self.remember); watch.start(300)
        menu = bar.addMenu("File")
        menu.addAction("Save draft", QKeySequence("Ctrl+S"), self.save_draft)
        menu.addAction("Load...", self.load_item)
        bar.addAction("Help", lambda: confirm(self, "Help", help_text, help_only=True))

    def drafts(self):
        """Every draft, newest first (including the old single spots/fish.draft)."""
        old = ROOT / ("spots.draft" if self.kind == "spot" else "fish.draft")
        found = [*self.folder.glob("*.draft"), *([old] if old.exists() else [])]
        return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)

    def save_draft(self):
        name = re.sub(r"[^\w-]", "_", self.state()[self.kind][self.ID]) or "unnamed"
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / f"{name}.draft").write_text(json.dumps(self.state(), indent=1), encoding="utf-8")
        self.clean = json.dumps(self.state())
        return True

    def load_item(self):
        """Pick from drafts and from what is in the game."""
        choices = {f"{p.stem}   [draft]": p for p in self.drafts()}
        choices.update({f"{name}   [in game]": data for name, data in self.implemented().items()})
        if not choices:
            return QMessageBox.information(self, "Load", "No drafts and nothing in the game yet.")
        pick, ok = QInputDialog.getItem(self, "Load", "Open:", list(choices), 0, False)
        if ok and self.discard_ok():
            data = choices[pick]
            self.restore(json.loads(data.read_text(encoding="utf-8")) if isinstance(data, Path) else data)

    def discard_ok(self):
        return json.dumps(self.state()) == self.clean or QMessageBox.question(
            self, "Unsaved work", "Throw away unsaved changes?") == QMessageBox.Yes

    def remember(self):
        """Note each change for undo (a whole drag or dial turn counts once)."""
        if QApplication.mouseButtons() != Qt.NoButton:
            return
        now = json.dumps(self.state())
        if self.last is not None and now != self.last:
            self.history = self.history[-100:] + [self.last]
        self.last = now

    def undo(self):
        self.remember()
        if self.history:
            clean, self.last = self.clean, self.history.pop()
            self.restore(json.loads(self.last))
            self.clean = clean

    def closeEvent(self, event):
        if json.dumps(self.state()) == self.clean:
            return event.accept()
        answer = QMessageBox.warning(self, "Unsaved work", "Save a draft before closing?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if answer == QMessageBox.Discard or (answer == QMessageBox.Save and self.save_draft()):
            event.accept()
        else:
            event.ignore()


def add_tips(layout, tips):
    """Give each row's label and widgets its hover help."""
    for r in range(layout.rowCount()):
        label = layout.itemAt(r, QFormLayout.LabelRole)
        field = layout.itemAt(r, QFormLayout.FieldRole) or layout.itemAt(r, QFormLayout.SpanningRole)
        if not field:
            continue
        w, row = field.widget(), field.layout()
        if isinstance(w, QGroupBox) and isinstance(w.layout(), QFormLayout):
            add_tips(w.layout(), tips)
        name = label.widget().text() if label else getattr(w, "text", lambda: "")()
        tip = tips.get(name.split(" (")[0])
        if tip:
            widgets = [w] if w else [row.itemAt(i).widget() for i in range(row.count())]
            for x in widgets + ([label.widget()] if label else []):
                x.setToolTip(tip)


HELP = {
    "Area name": "The region on the game map, e.g. Oregon Coast.\nSet it on your first spot; all spots share it.",
    "Area description": "One sentence about the area, shown in the game.",
    "Key": "Your private name for this spot (lowercase-with-dashes).\nFish use it to say where they live.",
    "Title": "The spot's name as players see it.", "Hint": "Short tip shown with the spot.",
    "Unlocker": "(open) = available from the start.\nOr pick a fish: catch it, tip Rusty, and this spot opens.",
    "Pin x": "Map pin, left (-) to right (+).", "Pin y": "Map pin position, up and down.",
    "Depth": "How deep the riverbed is. Bigger = deeper water.", "Wind": "0 = calm. Bigger = things sway harder.",
    "Bottom": "What the riverbed looks like: mixed, mud or sand.",
    "Upper water": "Water colour near the surface. Click to change.", "Deep water": "Water colour at the bottom.",
    "Ambient": "Tint of the light in the water.", "Edge": "Colour of the waterline.",
    "Effect": "Effects placed on this spot. Pick one to change it.",
    "Image": "Pictures on this spot. Use this list to pick one hidden under another.",
    "Layer": "Nearest to farthest:\nsprite - above everything; may be underwater or animated\n"
             "front - the near shore, above all of back\nback - far away, slides slowest\n"
             "front and back must stay above the water.",
    "Order": "Position inside this layer only: 1 = frontmost, 999 = rearmost.\nNo two share a number; "
             "the others shuffle along.\nA sprite numbered 999 is still above every front image.",
    "x": "Left-right position of the picture's centre.", "y": "Up-down position. 310 is the waterline; bigger is lower.",
    "scale": "Size in percent. Mouse wheel does this too. Pixels stay sharp.",
    "hue": "Rotates the colours.", "saturation": "0 = grey, 100 = original.", "contrast": "100 = original.",
    "brightness": "100 = original.", "ms": "Milliseconds per animation frame. Bigger = slower.",
    "move x": "Slide the whole effect left or right.", "move y": "Slide the effect up (+) or down (-).",
    "Shader": "Tick to use the effects below on the selected image only.",
    "tint": "Mix toward the tint colour, 0-100%.", "see_through": "Punches tiny holes so water shows through.",
    "glow": "Size of the halo around the picture.", "chroma": "Splits red and blue for a ghostly edge.",
    "wave": "Seaweed-like sway. Animated.", "static": "TV-noise speckle. Animated.",
    "fade": "Fades out and back in. Animated.", "pulse": "Brightness throbs. Animated.",
    "tint_color": "Colour used by tint.", "glow_color": "Colour of the halo.",
}


def settings_of(module_name):
    """The CAPITAL = value  # comment lines of a custom file: (name, value, comment)."""
    text = (CUSTOM / f"{module_name}.py").read_text(encoding="utf-8")
    found = []
    for key, value, note in re.findall(r"^([A-Z][A-Z0-9_]*)\s*=\s*([^#\n]+?)\s*(?:#\s*(.*))?$", text, re.M):
        try:
            found.append((key, ast.literal_eval(value), note or key))
        except (ValueError, SyntaxError):
            pass
    return found


def render(item):
    """Crop, colour, scale, shade. Returns (same-sized frames, milliseconds each)."""
    source = Image.open(SRC / item["file"])
    if item["file"].lower().endswith(".gif"):
        raw = [(f.convert("RGBA"), f.info.get("duration") or 100) for f in ImageSequence.Iterator(source)]
    else:
        raw = [(source.convert("RGBA"), 150)]
    bases = []
    for im, ms in raw:
        if item["boxes"]:
            x, y, w, h = item["boxes"][0]
            im = im.crop((x, y, x + w, y + h))
        alpha = im.getchannel("A")
        hue, sat, val = im.convert("RGB").convert("HSV").split()
        hue = hue.point(lambda p: (p + item["hue"] * 256 // 360) % 256)
        rgb = Image.merge("HSV", (hue, sat, val)).convert("RGB")
        for tool, key in ((ImageEnhance.Color, "saturation"), (ImageEnhance.Contrast, "contrast"),
                          (ImageEnhance.Brightness, "brightness")):
            rgb = tool(rgb).enhance(item[key] / 100)
        rgb.putalpha(alpha)
        size = (max(1, im.width * item["scale"] // 100), max(1, im.height * item["scale"] // 100))
        bases.append((rgb.resize(size, Image.Resampling.NEAREST), ms))
    s = item.get("shader", {})
    count = max(len(bases), 8) if shader.moving(s) else len(bases)
    frames = [shader.apply(bases[n % len(bases)][0], s, n / count) for n in range(count)]
    return frames, [bases[n % len(bases)][1] for n in range(count)]


def shader_box(form, settings, changed, animated=True):
    """Tick box that greys out its options when off."""
    box = QGroupBox("Shader"); box.setCheckable(True); box.setChecked(settings.get("on", False))
    inner = QFormLayout(box)

    def put(k, v):
        settings[k] = v; changed()
    box.toggled.connect(lambda v: put("on", v))
    for k, (top, moves, tip) in shader.OPTIONS.items():
        if animated or not moves:
            knob(inner, k, 0, top, settings.get(k, 0), lambda v, k=k: put(k, v), tip)
    for k in ("tint_color", "glow_color"):
        b = QPushButton(settings.get(k, shader.DEFAULTS[k]))

        def pick(_, k=k, b=b):
            c = QColorDialog.getColor(QColor("#" + b.text()), box)
            if c.isValid():
                b.setText(c.name()[1:]); put(k, b.text())
        b.clicked.connect(pick); inner.addRow(k, b)
    form.addRow(box)


class Sheet(QLabel):
    """The picture in the crop window. Drag to draw a box."""
    def __init__(self, pm, zoom, boxes, single):
        super().__init__()
        self.pm, self.zoom, self.boxes, self.single, self.start, self.now = pm, zoom, boxes, single, None, None
        self.setFixedSize(pm.size())

    def point(self, e):
        p = e.position()
        return (max(0, min(round(p.x() / self.zoom), round(self.pm.width() / self.zoom))),
                max(0, min(round(p.y() / self.zoom), round(self.pm.height() / self.zoom))))

    def mousePressEvent(self, e):
        self.start = self.now = self.point(e)

    def mouseMoveEvent(self, e):
        self.now = self.point(e); self.update()

    def mouseReleaseEvent(self, e):
        (ax, ay), (bx, by) = self.start, self.point(e)
        self.start = None
        if abs(bx - ax) > 1 and abs(by - ay) > 1:
            if self.single:
                self.boxes.clear()
            self.boxes.append([min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay)])
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#555")); p.drawPixmap(0, 0, self.pm)
        z = self.zoom
        p.setPen(QPen(Qt.yellow, 2))
        for n, (x, y, w, h) in enumerate(self.boxes):
            p.drawRect(int(x * z), int(y * z), int(w * z), int(h * z))
            p.drawText(int(x * z) + 3, int(y * z) + 14, str(n + 1))
        if self.start:
            (ax, ay), (bx, by) = self.start, self.now
            p.drawRect(int(min(ax, bx) * z), int(min(ay, by) * z), int(abs(bx - ax) * z), int(abs(by - ay) * z))


def crop_boxes(parent, file, boxes=(), single=False):
    """Crop window. Returns a list of [x, y, w, h], or None if cancelled."""
    im = Image.open(SRC / file).convert("RGBA")
    zoom = min(8, 900 / im.width, 550 / im.height)
    pm = pixmap(im).scaled(max(1, int(im.width * zoom)), max(1, int(im.height * zoom)))
    dlg = QDialog(parent); dlg.setWindowTitle("Crop: drag a box" + ("" if single else "; more boxes = more frames"))
    sheet = Sheet(pm, zoom, [list(b) for b in boxes], single)
    col, row, demo = QVBoxLayout(dlg), QHBoxLayout(), QLabel()
    col.addWidget(sheet); col.addLayout(row)

    def grid():
        c, ok = QInputDialog.getInt(dlg, "Grid", "Columns (1 to 32)", 2, 1, 32)
        r, ok2 = QInputDialog.getInt(dlg, "Grid", "Rows (1 to 32)", 1, 1, 32)
        if ok and ok2:
            w, h = im.width // c, im.height // r
            sheet.boxes[:] = [[i * w, j * h, w, h] for j in range(r) for i in range(c)]; sheet.update()

    for label, fn in (([] if single else [("Grid", grid)]) +
                      [("Undo box", lambda: (sheet.boxes[-1:] and sheet.boxes.pop(), sheet.update())),
                       ("Whole picture", lambda: (sheet.boxes.clear(), sheet.update())),
                       ("OK", dlg.accept), ("Cancel", dlg.reject)]):
        b = QPushButton(label); b.setAutoDefault(False); b.clicked.connect(fn); row.addWidget(b)
    row.addWidget(demo)
    tick = [0]

    def play():                                       # animated thumbnail of the boxes
        if sheet.boxes:
            tick[0] += 1
            x, y, w, h = sheet.boxes[tick[0] % len(sheet.boxes)]
            demo.setPixmap(pixmap(im.crop((x, y, x + w, y + h))).scaled(90, 90, Qt.KeepAspectRatio))

    timer = QTimer(dlg); timer.timeout.connect(play); timer.start(200)
    ok = dlg.exec()
    timer.stop()
    return sheet.boxes if ok else None


def confirm(parent, title, code, help_only=False):
    """Show the code about to be written. True = go ahead."""
    dlg = QDialog(parent); dlg.setWindowTitle(title); dlg.resize(900, 500)
    col = QVBoxLayout(dlg)
    col.addWidget(QLabel("" if help_only else "This will be written. Save it?"))
    text = QPlainTextEdit(code); text.setReadOnly(True); col.addWidget(text)
    buttons = QDialogButtonBox(QDialogButtonBox.Close if help_only else QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dlg.accept); buttons.rejected.connect(dlg.reject); col.addWidget(buttons)
    return bool(dlg.exec())


WRAPPER = '''# made by spot_gui_generator.py: one placed copy of {base}.py
import importlib.util
from pathlib import Path


def creatures(spot_key):
    spec = importlib.util.spec_from_file_location("fx", Path(__file__).with_name("custom_{base}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name, value in {params!r}.items():
        setattr(mod, name, value)
    out = mod.creatures(spot_key)
    for c in out:
        c["steps"] = [(f, x + {dx}, y + {dy}, ms) for f, x, y, ms in c["steps"]]
        c["depth"] = {depth}
    return out
'''

DEFAULT_OPTIONS = dict(box_x=270, box_y=150, box_w=540, box_h=468, bed_shift=0,
                       shot="", shot_x=0, shot_y=0, shot_scale=100, shot_opacity=50)
NEW_ITEM = dict(layer="front", x=540, y=200, scale=100, hue=0, saturation=100, contrast=100,
                brightness=100, boxes=[], shader={}, locked=False)
NEW_SPOT = dict(key="newspot", title="New Spot", pin=[0, 0], hint="Describe it.", unlocker=None,
                include=[], water=["859e81", "293e34", "779584", "b0b590"], depth=236,
                bottom="mixed", wind=3, items=[], effects=[])


RANK = {"sprite": 0, "front": 1, "back": 2}            # smaller = nearer
BANDS = {"sprite": (3, 30), "front": (31, 37), "back": (40, 59)}    # game depths


def stack(spot):
    """Images and effects together, nearest first: by layer, then by number."""
    return sorted(spot["items"] + spot["effects"], key=lambda t: (RANK[t["layer"]], t["n"]))


def renumber(order):
    """Number each layer 1, 2, 3... in the order given."""
    count = dict.fromkeys(RANK, 0)
    for thing in order:
        count[thing["layer"]] += 1
        thing["n"] = count[thing["layer"]]


def depth_of(thing, members):
    low, high = BANDS[thing["layer"]]
    return low + round((high - low) * (thing["n"] - 1) / max(1, members - 1))


def is_still(t):
    return "name" not in t and not t["file"].lower().endswith(".gif") and not shader.moving(t["shader"])


def baked(spot, layer):
    """The rearmost still pictures of back or front become one scenery picture.
    That is what slides at its own speed and gets the day/night tint."""
    out = []
    for t in reversed([t for t in stack(spot) if t["layer"] == layer]):
        if not is_still(t):
            break
        out.append(t)
    return out                                   # rearmost first, ready to paste


class Handle(QGraphicsRectItem):
    """Parent of one effect's sprites, so they drag together."""
    def shape(self):
        path = QPainterPath()
        for child in self.childItems():
            path.addRect(child.mapRectToParent(child.boundingRect()).adjusted(-4, -4, 4, 4))
        return path


class Canvas(QGraphicsView):
    def __init__(self, app):
        self.sc = QGraphicsScene(0, 0, 1080, 683)    # kept, or Qt discards it
        super().__init__(self.sc)
        self.app = app
        self.setDragMode(QGraphicsView.RubberBandDrag)     # box-select

    def wheelEvent(self, e):
        self.app.scale_by(5 if e.angleDelta().y() > 0 else -5)

    def mousePressEvent(self, e):
        if e.button() != Qt.RightButton:
            return super().mousePressEvent(e)
        # right-click reaches locked things too; takes whatever is on top
        hit = fx = None
        for g in self.items(e.position().toPoint()):
            if g.data(0) is not None:
                hit = g.data(0); break
            if g.data(1) is not None:
                fx = g.data(1); break
        self.app.right_pick(hit, bool(e.modifiers() & Qt.ControlModifier), fx)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.RightButton:
            super().mouseReleaseEvent(e)
            self.app.moved()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.app.remove()
        else:
            super().keyPressEvent(e)


class App(Drafts, QMainWindow):
    # "picked" = every selected image; "sel" = the one the side panel edits
    sel = property(lambda self: self.picked[-1] if self.picked else None,
                   lambda self, item: setattr(self, "picked", [item] if item else []))
    fx = property(lambda self: self.fx_picked[-1] if self.fx_picked else None,
                  lambda self, e: setattr(self, "fx_picked", [e] if e else []))

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Spot editor")
        self.load()
        self.fx, self.opts = None, dict(DEFAULT_OPTIONS)
        if OPTIONS.exists():
            self.opts.update(json.loads(OPTIONS.read_text()))
        self.canvas, self.ruler, self.fish_on = Canvas(self), True, False
        bar = self.addToolBar("tools")
        for text, fn in (("New", self.new_spot), ("Load...", self.load_item), ("Add image", self.add),
                         ("Add effect", self.pick_effect),
                         ("Copy image (Ctrl+D)", self.copy),
                         ("Crop", self.crop), #("Lock / unlock", self.lock),
                         ("Save draft", self.save_draft), ("True preview", self.preview),
                         ("Settings", self.settings)):
            bar.addAction(text, fn)
        box = QCheckBox("Ruler"); box.setChecked(True)
        box.toggled.connect(lambda on: (setattr(self, "ruler", on), self.draw()))
        self.addToolBarBreak()
        view = self.addToolBar("view")               # own row, so nothing gets hidden
        view.addWidget(box)
        fish = QCheckBox("Show fish"); box.setChecked(True)
        fish.toggled.connect(lambda on: (setattr(self, "fish_on", on), self.draw()))
        fish.setToolTip("Fish from fish.json, to scale, scattered under water."); view.addWidget(fish)
        gap = QWidget(); gap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred); bar.addWidget(gap)
        bar.addAction("Remove from game", self.remove_spot)    # the final yea / nay, on the right
        bar.addAction("Implement", self.implement)
        tips = {"New": "Start a blank spot.", "Load...": "Open a draft or a spot already in the game.",
                "Add image": "Place a PNG or an animated GIF.", "Add effect": "Pick an effect file from the custom folder.", "Copy image (Ctrl+D)": "Duplicate with all its settings.",
                "Crop": "Redo the crop of the selected PNG.", "Lock / unlock": "Locked things ignore left clicks. Right-click to pick one.",
                "Save draft": "Keep your work without touching the game (Ctrl+S).", "True preview": "Implements, then draws the spot as built.",
                "Settings": "Yellow view box and screenshot overlay.", "Remove from game": "Take this spot out of spots.json.",
                "Implement": "Check this spot and put it into spots.json."}
        for action in bar.actions():
            action.setToolTip(tips.get(action.text(), action.toolTip()))
        box.setToolTip("Red height lines and the yellow view box.")
        QShortcut(QKeySequence("Ctrl+D"), self, self.copy)
        self.panel = QScrollArea(); self.panel.setWidgetResizable(True); self.panel.setMinimumWidth(330)
        split = QSplitter(); split.addWidget(self.canvas); split.addWidget(self.panel)
        self.setCentralWidget(split)
        self.sel = None
        self.clock = QElapsedTimer(); self.clock.start()
        self.anims, timer = [], QTimer(self)
        timer.timeout.connect(self.animate); timer.start(50)
        self.show_spot()
        self.setup_drafts(self.menuBar(), "spot", __doc__)
        self.clean = json.dumps(self.state())
        if self.drafts():                              # reopen the newest draft
            self.restore(json.loads(self.drafts()[0].read_text(encoding="utf-8")))

    def state(self):
        return dict(area=self.area, spot=self.spot, origin=self.origin)

    def restore(self, data):
        spot = data["spot"] if "spot" in data else data["spots"][0]      # old drafts held a list
        self.area, self.spots = data["area"], [spot]
        self.origin = data.get("origin", spot["key"])
        self.tidy(); self.show_spot()
        self.clean = json.dumps(self.state())

    def new_spot(self):
        if self.discard_ok():
            area = read_json("spots.json", {}).get("area", self.area)
            self.restore(dict(area=area, spot=dict(copy.deepcopy(NEW_SPOT), key="new-spot"), origin=None))

    def implemented(self):
        saved = read_json("spots.json", {}).get("editor", {})
        return {x["key"]: dict(area=saved["area"], spot=x, origin=x["key"]) for x in saved.get("spots", [])}

    def remove_spot(self):
        """Pick any spot in spots.json and take it out. Drafts are kept."""
        data = read_json("spots.json", None)
        names = [x["key"] for x in data["spots"]] if data else []
        if not names:
            return QMessageBox.information(self, "Remove", "No spots are in the game.")
        key, ok = QInputDialog.getItem(self, "Remove from game", "Spot to remove:", names, 0, False)
        if not ok:
            return
        users = [f["slug"] for f in read_json("fish.json", {"fish": []})["fish"] if key in f["spots"]]
        note = f"\n\nThese fish still list it, so edit them before building: {', '.join(users)}" if users else ""
        if QMessageBox.question(self, "Remove", f"Remove '{key}' from the game?{note}") != QMessageBox.Yes:
            return
        for rows in (data["spots"], data["editor"]["spots"]):
            rows[:] = [x for x in rows if x["key"] != key]
        (ROOT / "spots.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        if key == self.origin:
            self.origin = None
        self.statusBar().showMessage(f"Removed {key}.")

    def problems(self):
        """Why this spot cannot be implemented ('' if it can)."""
        import new_area_spot as na
        data = read_json("spots.json", {"spots": []})
        others = [x for x in data["spots"] if x["key"] != self.origin]
        s = self.spot
        fish = [x["slug"] for x in read_json("fish.json", {"fish": []})["fish"]]
        if s["key"] in [x["key"] for x in others]:
            return f"A spot with key '{s['key']}' already exists. Load it, or change the key."
        if others and data["area"] != self.area:
            return f"Area {self.area[0]!r} does not match the existing area {data['area'][0]!r} (name and description)."
        if s["unlocker"] and s["unlocker"] not in fish:
            return f"Unlocker fish '{s['unlocker']}' is not implemented."
        if s["unlocker"] and not any(not x["unlocker"] for x in others):
            return "At least one spot must be open (no unlocker)."
        for t in s["items"] + s["effects"]:
            if t["layer"] == "sprite":
                continue
            if "name" in t:
                module = load_module(t["name"])
                for k, v in t["params"].items():
                    setattr(module, k, v)
                low = any(y + t["dy"] < 0 for c in module.creatures(s["key"]) for _, _, y, _ in c["steps"])
            else:
                low = t["y"] + render(t)[0][0].height / 2 > 311
            if low:
                name = t.get("name") or t["file"]
                return (f"'{name}' is on the {t['layer']} layer but reaches under the water, where the game "
                        "would hide it. Move it up, or set its Layer to sprite.")
        na._AREA.clear(); na._SPOTS.clear()
        try:
            area = na.new_area(*self.area)
            for x in others:
                na.new_spot(area, **x)
            keys = ("key", "title", "hint", "unlocker", "water", "depth", "bottom", "wind")
            na.new_spot(area, pin=tuple(s["pin"]), **{k: s[k] for k in keys})
        except (SystemExit, Exception) as error:
            return str(error)
        return ""

    def show_spot(self):
        self.spot, self.sel, self.fx = self.spots[0], None, None
        self.form(); self.draw()

    def add_effect(self, name):
        self.fx = dict(name=name, dx=0, dy=0, params={}, layer="sprite", n=0)
        self.spot["effects"].append(self.fx); self.sel = None; renumber(stack(self.spot)); self.form(); self.draw()

    def settings(self):
        """Yellow box, seabed line and a screenshot to line things up with."""
        dlg = QDialog(self); dlg.setWindowTitle("Settings (changes show instantly)")
        f, o = QFormLayout(dlg), self.opts

        def apply(k, v):
            o[k] = v; self.draw()
        for k, lo, hi in (("box_x", 0, 1080), ("box_y", 0, 683), ("box_w", 50, 1080), ("box_h", 50, 683),
                          ("bed_shift", -200, 200), ("shot_x", -1080, 1080), ("shot_y", -700, 700),
                          ("shot_scale", 10, 400), ("shot_opacity", 0, 100)):
            knob(f, k, lo, hi, o[k], lambda v, k=k: apply(k, v), "shot_ = game screenshot overlay")
        def reset():
            o.clear(); o.update(DEFAULT_OPTIONS); self.draw(); dlg.accept()
            QTimer.singleShot(0, self.settings)
        d = QPushButton("Reset to defaults"); d.clicked.connect(reset); f.addRow(d)
        b = QPushButton("Game screenshot...")
        b.clicked.connect(lambda: apply("shot", QFileDialog.getOpenFileName(dlg, "Screenshot", str(ROOT), "Images (*.png *.jpg)")[0]))
        f.addRow(b); dlg.exec()
        OPTIONS.write_text(json.dumps(o))

    # ---------- loading and saving ----------
    def load(self):
        """A draft is restored after this; otherwise read what was implemented."""
        self.area, self.spots = ["Oregon Coast", "Fish the coast."], []
        data = read_json("spots.json", {})
        if data.get("editor", {}).get("spots"):
            self.area, self.spots = data["editor"]["area"], data["editor"]["spots"][:1]
        self.origin = self.spots[0]["key"] if self.spots else None
        self.spots = self.spots or [dict(copy.deepcopy(NEW_SPOT), key="new-spot")]
        self.tidy()

    def tidy(self):
        """Fill in new settings and forget effects whose file was deleted."""
        for n, spot in enumerate(self.spots):
            spot = self.spots[n] = {**json.loads(json.dumps(NEW_SPOT)), **spot, "include": []}
            spot["effects"] = [e for e in spot["effects"] if (CUSTOM / f"{e['name']}.py").exists()]
            spot["items"] = [copy.deepcopy({**NEW_ITEM, "layer": None, **i}) for i in spot["items"]]
            things = spot["items"] + spot["effects"]
            for t in things:                              # drafts without layers
                t.pop("z", None); t.pop("ms", None)
                if not t.get("layer"):
                    if not is_still(t) or t["y"] > 300:
                        t["layer"] = "sprite"
                    else:
                        t["layer"] = "back" if Image.open(SRC / t["file"]).width >= 900 else "front"
                t.setdefault("n", 999)
            for item in spot["items"]:
                item["boxes"] = item["boxes"][:1]         # one crop only; animation = GIF
            renumber(stack(spot))

    def compose(self):
        """Everything Implement would write, without writing it."""
        s = self.spot
        key = s["key"]
        count = {name: sum(t["layer"] == name for t in s["items"] + s["effects"]) for name in RANK}
        args = {k: s[k] for k in NEW_SPOT if k not in ("items", "effects")}
        include, pictures, scripts = [], {}, {}
        for n, e in enumerate(s["effects"]):           # one small wrapper file per placed effect
            name = f"gui_{key.replace('-', '_')}_fx{n}"
            scripts[CUSTOM / f"{name}.py"] = WRAPPER.format(base=e["name"], params=e["params"], dx=e["dx"],
                                                            dy=e["dy"], depth=depth_of(e, count[e["layer"]]))
            include.append(name)
        scenery, done = {}, []
        for layer in ("back", "front"):
            parts = baked(s, layer)
            if parts:
                scenery[layer] = Image.new("RGBA", (1080, 310))
            for it in parts:
                im = render(it)[0][0]
                scenery[layer].paste(im, (it["x"] - im.width // 2, it["y"] - im.height // 2), im)
            done += parts
        for n, it in enumerate(s["items"]):
            if any(it is b for b in done):
                continue
            frames, times = render(it)
            name = f"gui_{key.replace('-', '_')}_{n}"
            files = [f"{name}_{i}.png" for i in range(len(frames))]
            pictures.update({CUSTOM / f: im for f, im in zip(files, frames)})
            steps = [(i, it["x"] - 540, 310 - it["y"], ms) for i, ms in enumerate(times)]
            scripts[CUSTOM / f"{name}.py"] = (f"def creatures(spot_key):\n    return [dict(frames={files!r}, "
                                              f"steps={steps!r}, depth={depth_of(it, count[it["layer"]])})]\n")
            include.append(name)
        args["include"], args["pin"] = include, tuple(s["pin"])
        for layer, field in (("back", "background"), ("front", "foreground")):
            args[field] = None
            if layer in scenery:
                args[field] = f"gui_{key}_{layer}.png"; pictures[SRC / args[field]] = scenery[layer]
        data = read_json("spots.json", {"spots": [], "editor": {"spots": []}})
        for rows, new in ((data["spots"], args), (data["editor"]["spots"], copy.deepcopy(s))):
            at = next((n for n, x in enumerate(rows) if x["key"] == self.origin), len(rows))
            rows[at:at + 1] = [new]
        data["area"] = data["editor"]["area"] = self.area
        return data, pictures, scripts

    @staticmethod
    def write(root, data, pictures, scripts):
        (root / "custom").mkdir(exist_ok=True)
        for path, im in pictures.items():
            im.save(root / path.relative_to(ROOT))
        for path, text in scripts.items():
            (root / path.relative_to(ROOT)).write_text(text)
        (root / "spots.json").write_text(json.dumps(data, indent=1), encoding="utf-8")

    def implement(self):
        """Check this spot, show the data, then add or update only this one."""
        error = self.problems()
        if error:
            QMessageBox.warning(self, "Cannot implement", error)
            return False
        data, pictures, scripts = self.compose()
        if not confirm(self, "Save spots.json", json.dumps(data, indent=1)):
            return False
        self.write(ROOT, data, pictures, scripts)
        self.origin = self.spot["key"]
        self.save_draft()
        self.statusBar().showMessage("Implemented. Run build.ps1 to put it in the game.")
        return True

    def preview(self):
        """Render in a throwaway copy of the project: nothing of yours changes."""
        error = self.problems()
        if error:
            return QMessageBox.warning(self, "Cannot preview", error)
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder)
            skip = shutil.ignore_patterns(".venv", "dist", "build", "__pycache__", "*.exe")
            shutil.copytree(SRC, temp / "src", ignore=skip)
            if CUSTOM.is_dir():
                shutil.copytree(CUSTOM, temp / "custom", ignore=skip)
            shutil.copy2(ROOT / "new_area_spot.py", temp)
            self.write(temp, *self.compose())
            run = subprocess.run([sys.executable, "new_area_spot.py"], cwd=temp, capture_output=True, text=True)
            if run.returncode:
                return QMessageBox.warning(self, "Preview failed", run.stderr[-1500:])
            picture = QPixmap(str(temp / f"preview_{self.spot['key']}_day.png"))
        self.shot = QLabel(); self.shot.setPixmap(picture.scaledToWidth(1080)); self.shot.show()

    def set_layer(self, thing, layer):
        """Move to another layer; it arrives at number 1 there."""
        thing["layer"], thing["n"] = layer, 0
        renumber(stack(self.spot)); self.form(); self.draw()

    def set_number(self, thing, n):
        """Give thing this number in its layer; the others shuffle along."""
        order = [t for t in stack(self.spot) if t is not thing and t["layer"] == thing["layer"]]
        order.insert(max(1, min(n, len(order) + 1)) - 1, thing)
        renumber(order); self.form(); self.draw()

    def reorder(self, how):
        """how: forward, backward, front or back. The list runs front to back."""
        order = stack(self.spot)
        chosen = [id(t) for t in self.picked + self.fx_picked]
        mine = [t for t in order if id(t) in chosen]
        rest = [t for t in order if id(t) not in chosen]
        if how in ("front", "back"):
            order = mine + rest if how == "front" else rest + mine
        else:
            step = -1 if how == "forward" else 1
            for i in (range(1, len(order)) if step == -1 else range(len(order) - 2, -1, -1)):
                if id(order[i]) in chosen and id(order[i + step]) not in chosen:
                    order[i], order[i + step] = order[i + step], order[i]
        renumber(order); self.form(); self.draw()

    def add_fish(self, sc):
        """This spot's implemented fish, at the game's scale: 0.8 px per inch, 8 to 61 px."""
        keys = {self.spot["key"], self.origin}
        every = read_json("fish.json", {"fish": []})["fish"]
        here = [f for f in every if keys & set(f["spots"])]
        if not here:
            here = every
            self.statusBar().showMessage("No fish list this spot yet: showing all fish." if every
                                         else "fish.json has no fish. Implement some in the fish editor.")
        spots = random.Random(self.spot["key"])
        for n, f in enumerate(here):
            try:
                im = Image.open(SRC / f["art_file"]).convert("RGBA")
                if f.get("art_cell") is not None:
                    (c, r), w, h = f["art_cell"], im.width // 2, im.height // 3
                    im = im.crop((c * w, r * h, (c + 1) * w, (r + 1) * h))
                im = im.crop(im.getbbox())
                long = max(8, min(61, round(f["usual"][0] * 0.8)))
                im = im.resize((long, max(1, round(im.height * long / im.width))), Image.Resampling.NEAREST)
            except (OSError, ValueError) as error:
                self.statusBar().showMessage(f"{f['slug']}: {error}")
                continue
            g = sc.addPixmap(pixmap(im)); g.setZValue(500)
            g.setPos(spots.randint(280, 740), spots.randint(325, 310 + self.spot["depth"] - 45))
            g.setToolTip(f"{f['name']}: {f['usual'][0]:g} in"); g.setAcceptedMouseButtons(Qt.NoButton)

    # ---------- spots and images ----------
    def add(self):
        file, _ = QFileDialog.getOpenFileName(self, "Picture", str(SRC), "Pictures (*.png *.gif)")
        if not file:
            return
        name = into_src(file)
        wide = Image.open(SRC / name).width >= 900        # a big backdrop starts locked, on "back"
        layer = "sprite" if name.lower().endswith(".gif") else "back" if wide else "front"
        item = {**copy.deepcopy(NEW_ITEM), "file": name, "locked": wide, "layer": layer, "n": 999 if wide else 0}
        if wide:
            item["y"] = 155
        self.spot["items"].append(item)
        self.sel, self.fx = item, None
        renumber(stack(self.spot))
        if not wide:
            self.crop()
        self.form(); self.draw()

    def pick_effect(self):
        CUSTOM.mkdir(exist_ok=True)
        file, _ = QFileDialog.getOpenFileName(self, "Effect", str(CUSTOM), "Effects (*.py)")
        if not file or Path(file).stem.startswith("gui_"):
            return
        dest = CUSTOM / Path(file).name
        if not dest.exists():
            shutil.copy2(file, dest)
        self.add_effect(dest.stem)

    def copy(self):
        if self.sel:
            # deepcopy: same settings, but changing one will not change the other
            self.spot["items"].append({**copy.deepcopy(self.sel), "x": self.sel["x"] + 30, "locked": False, "n": 0})
            self.sel = self.spot["items"][-1]; renumber(stack(self.spot)); self.form(); self.draw()

    def remove(self):
        """Delete key or button: selected images and effects, after asking."""
        gone = [p for p in self.picked + self.fx_picked if not p.get("locked")]
        if not gone:
            if self.picked or self.fx_picked:
                QMessageBox.warning(self, "Locked", "Unlock it before deleting.")
            return
        if QMessageBox.question(self, "Delete", f"Delete {len(gone)} selected item(s)?") != QMessageBox.Yes:
            return
        for key in ("items", "effects"):
            self.spot[key] = [x for x in self.spot[key] if not any(x is g for g in gone)]
        renumber(stack(self.spot))
        self.sel, self.fx = None, None
        self.form(); self.draw()

    def right_pick(self, number, add, effect=None):
        item = None if number is None else self.spot["items"][number]
        self.fx = None if effect is None else self.spot["effects"][effect]
        others = [p for p in self.picked if p is not item] if add else []
        self.picked = others + ([item] if item else [])
        self.form(); self.draw()

    def crop(self):
        if self.sel and not self.sel["locked"] and not self.sel["file"].lower().endswith(".gif"):
            boxes = crop_boxes(self, self.sel["file"], self.sel["boxes"], single=True)
            if boxes is not None:
                self.sel["boxes"] = boxes
            self.form(); self.draw()

    def lock(self):
        chosen = self.picked + self.fx_picked
        if chosen:
            lock = not all(p.get("locked") for p in chosen)
            for p in chosen:
                p["locked"] = lock
            self.form(); self.draw()

    def choose(self, i):
        self.sel, self.fx = self.spot["items"][i - 1] if i else None, None
        self.form(); self.draw()

    def scale_by(self, step):
        free = [p for p in self.picked if not p["locked"]]
        for p in free:
            p["scale"] = max(5, min(800, p["scale"] + step))
        if free:
            self.form(); self.draw()

    def moved(self):
        """After a left click or drag: remember positions and what is selected."""
        picked = []
        effects = [e for e in self.fx_picked if e.get("locked")]
        for g in self.canvas.scene().selectedItems():
            if g.data(1) is not None:                 # an effect: remember its offset
                e = self.spot["effects"][g.data(1)]
                e["dx"], e["dy"] = round(g.x()), round(-g.y())
                effects.append(e)
                continue
            item = self.spot["items"][g.data(0)]
            item["x"] = round(g.x() + g.pixmap().width() / 2)
            item["y"] = round(g.y() + g.pixmap().height() / 2)
            picked.append(item)
        changed = {id(p) for p in picked} != {id(p) for p in self.picked}
        had_locked = any(p["locked"] for p in self.picked)
        self.picked, self.fx_picked = picked, effects
        self.form()
        if changed and had_locked:
            self.draw()                               # clear the dashed outline

    # ---------- drawing and form ----------
    def draw(self):
        sc = self.canvas.scene(); sc.clear()
        sc.addRect(0, 0, 1080, 310, Qt.NoPen, QColor("#8fd0e0"))
        sc.addRect(0, 310, 1080, 373, Qt.NoPen, QColor("#" + self.spot["water"][0]))
        sc.addRect(0, 310 + self.spot["depth"] + self.opts["bed_shift"], 1080, 683, Qt.NoPen, QColor("#8a704c"))
        self.anims = []                               # (graphic, frames, [(frame, x, y, ms)])
        for g in sc.items():
            g.setZValue(-100000)                       # sky, water, bed: behind every layer
        for n, it in enumerate(self.spot["items"]):
            pictures, times = render(it)
            frames = [pixmap(i) for i in pictures]
            g = sc.addPixmap(frames[0]); g.setData(0, n)
            g.setZValue(-(RANK[it["layer"]] * 1000 + it["n"]))
            g.setPos(it["x"] - frames[0].width() / 2, it["y"] - frames[0].height() / 2)
            if it["locked"]:
                g.setAcceptedMouseButtons(Qt.NoButton)    # clicks pass through
            else:
                g.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
                g.setSelected(any(it is p for p in self.picked))
            if it["locked"] and any(it is p for p in self.picked):
                sc.addRect(g.sceneBoundingRect(), QPen(Qt.white, 2, Qt.DashLine)).setAcceptedMouseButtons(Qt.NoButton)
            if len(frames) > 1:
                self.anims.append((g, frames, [(i, None, None, ms) for i, ms in enumerate(times)]))
        for n, e in enumerate(self.spot["effects"]):
            try:
                module = load_module(e["name"])
                for k, v in e["params"].items():
                    setattr(module, k, v)
                group, area = Handle(), QRectF(); group.setPen(Qt.NoPen); sc.addItem(group)
                group.setZValue(-(RANK[e["layer"]] * 1000 + e["n"]))
                for c in module.creatures(self.spot["key"]):
                    frames = [pixmap(f if isinstance(f, Image.Image) else Image.open(SRC / ("custom_" + f)))
                              for f in c["frames"]]
                    g = QGraphicsPixmapItem(frames[0], group); g.setAcceptedMouseButtons(Qt.NoButton)
                    for i, x, y, _ in c["steps"]:     # cover everywhere it travels
                        w, h = frames[i].width(), frames[i].height()
                        area = area.united(QRectF(540 + x - w / 2, 310 - y - h / 2, w, h))
                    self.anims.append((g, frames, c["steps"]))
                group.setRect(area); group.setData(1, n); group.setPos(e["dx"], -e["dy"])
                if e.get("locked"):
                    group.setAcceptedMouseButtons(Qt.NoButton)
                else:
                    group.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
                    group.setSelected(any(e is p for p in self.fx_picked))
            except Exception as error:
                self.statusBar().showMessage(f"{e['name']}.py failed: {error}")
        self.animate()
        if self.fish_on:
            self.add_fish(sc)
        before = set(sc.items())
        if self.ruler:
            for h in range(20, 310, 20):
                sc.addLine(0, 310 - h, 1080, 310 - h, QPen(QColor(255, 0, 0, 80)))
                sc.addSimpleText(str(h)).setPos(self.opts["box_x"] + 2, 300 - h)
            o = self.opts
            sc.addRect(o["box_x"], o["box_y"], o["box_w"], o["box_h"], QPen(Qt.yellow)).setAcceptedMouseButtons(Qt.NoButton)
        o = self.opts
        if o["shot"] and Path(o["shot"]).exists():
            pm = QPixmap(o["shot"])
            g = sc.addPixmap(pm); g.setScale(o["shot_scale"] / 100); g.setPos(o["shot_x"], o["shot_y"])
            g.setOpacity(o["shot_opacity"] / 100); g.setAcceptedMouseButtons(Qt.NoButton)
        for g in sc.items():
            if g not in before:
                g.setZValue(1000)                      # guides stay on top

    def animate(self):
        """Move every animated graphic to where it should be right now."""
        now = self.clock.elapsed()
        for g, frames, steps in self.anims:
            t = now % max(1, sum(step[3] for step in steps))
            for i, x, y, ms in steps:
                if t < ms:
                    break
                t -= ms
            g.setPixmap(frames[i])
            if x is not None:                         # effects also travel
                g.setPos(540 + x - frames[i].width() / 2, 310 - y - frames[i].height() / 2)

    def form(self):
        page, s = QWidget(), self.spot
        f = QFormLayout(page)

        def text(label, value, done, tip=""):
            w = QLineEdit(value); w.setToolTip(tip); w.textEdited.connect(done); f.addRow(label, w)

        def put(d, k, redraw=True):
            def set_(v):
                d[k] = v
                if redraw:
                    self.draw()
            return set_

        def combo(label, values, value, done):
            w = QComboBox(); w.addItems(values); w.setCurrentText(value); w.currentTextChanged.connect(done); f.addRow(label, w)

        text("Area name", self.area[0], lambda v: self.area.__setitem__(0, v))
        text("Area description", self.area[1], lambda v: self.area.__setitem__(1, v))
        text("Key", s["key"], put(s, "key", False),
             "lowercase-with-dashes; use it in new_fish")
        text("Title", s["title"], put(s, "title", False))
        text("Hint", s["hint"], put(s, "hint", False))
        fishfile = ROOT / "fish.json"
        slugs = [x["slug"] for x in json.loads(fishfile.read_text(encoding="utf-8"))["fish"]] if fishfile.exists() else []
        combo("Unlocker", ["(open)", *slugs], s["unlocker"] or "(open)",
              lambda v: s.__setitem__("unlocker", None if v == "(open)" else v))
        knob(f, "Pin x", -300, 300, s["pin"][0], lambda v: s.__setitem__("pin", [v, s["pin"][1]]))
        knob(f, "Pin y", -300, 300, s["pin"][1], lambda v: s.__setitem__("pin", [s["pin"][0], v]))
        knob(f, "Depth", 150, 300, s["depth"], put(s, "depth"))
        knob(f, "Wind", 0, 10, s["wind"], put(s, "wind", False))
        combo("Bottom", ["mixed", "mud", "sand"], s["bottom"], put(s, "bottom", False))
        for i, name in enumerate(("Upper water", "Deep water", "Ambient", "Edge")):
            b = QPushButton(s["water"][i]); b.setStyleSheet("background:#" + s["water"][i])

            def pick(_, i=i):
                c = QColorDialog.getColor(QColor("#" + s["water"][i]), self)
                if c.isValid():
                    s["water"][i] = c.name()[1:]; self.form(); self.draw()
            b.clicked.connect(pick); f.addRow(name, b)
        which = QComboBox()
        which.addItems(["(none)"] + [f"{n + 1}. {e['name']}" for n, e in enumerate(s["effects"])])
        which.setCurrentIndex(next((n + 1 for n, e in enumerate(s["effects"]) if e is self.fx), 0))

        def choose_fx(i):
            self.sel, self.fx = None, s["effects"][i - 1] if i else None
            self.draw(); QTimer.singleShot(0, self.form)
        which.activated.connect(choose_fx); f.addRow("Effect", which)
        e = self.fx
        def lock_row(thing):
            row, b, d = QHBoxLayout(), QCheckBox("Locked"), QPushButton("Delete")
            b.setChecked(thing.get("locked", False)); b.toggled.connect(lambda _: QTimer.singleShot(0, self.lock))
            d.clicked.connect(lambda: QTimer.singleShot(0, self.remove))
            b.setToolTip("Stops accidental moves."); d.setToolTip("Same as the Delete key. Asks first.")
            row.addWidget(b); row.addWidget(d); f.addRow(row)
            where = QComboBox(); where.addItems(["sprite", "front", "back"]); where.setCurrentText(thing["layer"])
            where.currentTextChanged.connect(lambda v: QTimer.singleShot(0, lambda: self.set_layer(thing, v)))
            f.addRow("Layer", where)
            number = QSpinBox(); number.setRange(1, 999); number.setValue(thing["n"])
            number.setKeyboardTracking(False)            # wait until you finish typing
            number.valueChanged.connect(lambda v: QTimer.singleShot(0, lambda: self.set_number(thing, v)))
            f.addRow("Order", number)
            for pair in ((("Forward", "forward"), ("Backward", "backward")), (("To front", "front"), ("To back", "back"))):
                line = QHBoxLayout()
                for label, how in pair:
                    button = QPushButton(label); line.addWidget(button)
                    button.setToolTip("Reorders within this layer only. Use Layer to change layers.")
                    button.clicked.connect(lambda _, how=how: QTimer.singleShot(0, lambda: self.reorder(how)))
                f.addRow(line)
        if e:
            lock_row(e)
        if e and not e.get("locked") and (CUSTOM / f"{e['name']}.py").exists():
            knob(f, "move x", -1080, 1080, e["dx"], put(e, "dx"), "left/right")
            knob(f, "move y", -600, 600, e["dy"], put(e, "dy"), "bigger = higher")
            for key, default, note in settings_of(e["name"]):
                value, p = e["params"].get(key, default), put(e["params"], key)
                if isinstance(value, int):
                    low = -600 if value < 0 else 0
                    knob(f, key, low, max(100, abs(value) * 4, 1000 if "MS" in key else 0), value, p, note)
                    continue
                if isinstance(value, float):
                    w = QDoubleSpinBox(); w.setRange(0, 20); w.setSingleStep(0.05); w.setValue(value); w.valueChanged.connect(p)
                elif key.endswith(("COLOR", "GLOW")):
                    w = QPushButton(str(tuple(value)))

                    def color(_, value=value, p=p):
                        c = QColorDialog.getColor(QColor(*value), self)
                        if c.isValid():
                            p((c.red(), c.green(), c.blue())); self.form()
                    w.clicked.connect(color)
                else:
                    w = QLineEdit(", ".join(map(str, value)) if isinstance(value, (list, tuple)) else str(value))

                    def typed(text, p=p):
                        numbers = [int(x) for x in re.findall(r"-?\d+", text)]
                        if numbers:
                            p(numbers)
                    w.textEdited.connect(typed)
                w.setToolTip(note); f.addRow(key, w)
        pick = QComboBox()
        pick.addItems(["(none)"] + [f"{n + 1}. {i['file']}{'  [locked]' if i['locked'] else ''}"
                                    for n, i in enumerate(s["items"])])
        pick.setCurrentIndex(next((n + 1 for n, i in enumerate(s["items"]) if i is self.sel), 0))
        pick.activated.connect(lambda i: QTimer.singleShot(0, lambda: self.choose(i))); f.addRow("Image", pick)
        it = self.sel if len(self.picked) == 1 else None
        if len(self.picked) > 1:
            f.addRow(QLabel(f"{len(self.picked)} images selected: drag, wheel, Delete or Lock / unlock"))
        if it:
            lock_row(it)
        if it and not it["locked"]:
            for k, lo, hi in (("x", 0, 1080), ("y", 0, 683), ("scale", 5, 800), ("hue", -180, 180),
                              ("saturation", 0, 300), ("contrast", 0, 300), ("brightness", 0, 300)):
                knob(f, k, lo, hi, it[k], put(it, k))
            shader_box(f, it["shader"], self.draw)
        add_tips(f, HELP)
        scroll = self.panel.verticalScrollBar().value()
        old = self.panel.takeWidget()
        if old:
            old.deleteLater()          # delete AFTER the click that asked for this finishes
        self.panel.setWidget(page)
        page.adjustSize()                            # so the scroll range exists already
        self.panel.verticalScrollBar().setValue(scroll)
        # and once more after Qt has finished laying the panel out
        QTimer.singleShot(0, lambda: self.panel.verticalScrollBar().setValue(scroll))


if __name__ == "__main__":
    qt = QApplication(sys.argv)
    w = App(); w.resize(1440, 760); w.show()
    sys.exit(qt.exec())
