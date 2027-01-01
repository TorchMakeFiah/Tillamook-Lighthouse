r"""SPOT EDITOR.  Install once: python -m pip install PySide6   Run: python spot_gui_generator.py

WHAT IT DOES: edits your areas/spots and art, then writes the bottom section of
new_area_spot.py for you.
HOW: on start it runs that section with stand-in functions to read your spots.
Save keeps new_area_spot.orig.py (first time) and leaves the previous section
commented with #~. Editor settings live in spot_gui.json.
IMAGES: Add copies a PNG into src if missing, then opens the crop window: drag a
box around what you want. Several boxes = animation frames (sprite layer).
Wheel = scale, drag = move. Drag a box on empty space to pick several (Ctrl+click
adds one). Delete key removes. Locked images ignore left-click: RIGHT-CLICK one to
pick it, then "Lock / unlock". Background images start locked. Effects = the .py files in custom\, shown animated.
EFFECTS: "Add effect" lists the .py files in custom\\. Drag one to move it; its
CAPITAL settings become knobs (hover for the comment).
FILES: "Save draft" (Ctrl+S) writes a .draft file only. "Implement" changes
new_area_spot.py. Settings moves the yellow box or overlays a game screenshot.
Layers: back/front are flattened above the waterline; sprite = can be underwater
or animated (written as a file in custom\\).
The canvas is an instant SKETCH. "True preview" builds and shows the real render.
"""
import ast, json, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageEnhance
from PySide6.QtCore import Qt, QTimer, QElapsedTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QKeySequence, QShortcut
from PySide6.QtWidgets import *

ROOT = Path(__file__).resolve().parent
SRC, CUSTOM, STATE = ROOT / "src", ROOT / "custom", ROOT / "spot_gui.json"
OPTIONS = ROOT / "gui_settings.json"
MAIN = 'if __name__ == "__main__":'


def read_main(path, names):
    """Run a script's bottom section with stand-ins, to capture its calls."""
    text = path.read_text(encoding="utf-8")
    body = text[text.index(MAIN) + len(MAIN):]
    exec("if True:" + body, dict(names))


def write_main(path, code):
    text = path.read_text(encoding="utf-8")
    head, old = text.split("\n" + MAIN, 1)
    orig = path.with_suffix(".orig.py")
    if not orig.exists():
        orig.write_text(text, encoding="utf-8")
    backup = "".join(f"    #~ {l.strip()}\n" for l in old.splitlines() if l.strip() and "#~" not in l)
    path.write_text(f"{head}\n{MAIN}\n{code}\n{backup}", encoding="utf-8")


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
    def setup_drafts(self, bar, draft, help_text):
        self.draft = draft
        menu = bar.addMenu("File")
        menu.addAction("Save draft", QKeySequence("Ctrl+S"), lambda: self.save_draft(self.draft))
        menu.addAction("Save draft as...", self.save_as)
        menu.addAction("Open draft...", self.open_draft)
        menu.addAction("Implement", self.implement)
        bar.addAction("Help", lambda: confirm(self, "Help", help_text, help_only=True))

    def save_draft(self, path):
        path.write_text(json.dumps(self.state(), indent=1), encoding="utf-8")
        self.draft, self.clean = path, json.dumps(self.state())
        return True

    def save_as(self):
        name, _ = QFileDialog.getSaveFileName(self, "Save draft", str(self.draft), "Draft (*.draft)")
        return bool(name) and self.save_draft(Path(name))

    def open_draft(self):
        name, _ = QFileDialog.getOpenFileName(self, "Open draft", str(ROOT), "Draft (*.draft)")
        if name:
            self.draft = Path(name)
            self.restore(json.loads(self.draft.read_text(encoding="utf-8")))

    def closeEvent(self, event):
        if json.dumps(self.state()) == self.clean:
            return event.accept()
        answer = QMessageBox.warning(self, "Unsaved work", "Save a draft before closing?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if answer == QMessageBox.Discard or (answer == QMessageBox.Save and self.save_draft(self.draft)):
            event.accept()
        else:
            event.ignore()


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
    """Crop, colour, scale and glow. Returns one same-sized picture per frame."""
    sheet = Image.open(SRC / item["file"]).convert("RGBA")
    out = []
    for x, y, w, h in item["boxes"] or [(0, 0, *sheet.size)]:
        im = sheet.crop((x, y, x + w, y + h))
        alpha = im.getchannel("A")
        hue, sat, val = im.convert("RGB").convert("HSV").split()
        hue = hue.point(lambda p: (p + item["hue"] * 256 // 360) % 256)
        rgb = Image.merge("HSV", (hue, sat, val)).convert("RGB")
        for tool, key in ((ImageEnhance.Color, "saturation"), (ImageEnhance.Contrast, "contrast"),
                          (ImageEnhance.Brightness, "brightness")):
            rgb = tool(rgb).enhance(item[key] / 100)
        rgb.putalpha(alpha)
        rgb = rgb.resize((max(1, w * item["scale"] // 100), max(1, h * item["scale"] // 100)), Image.Resampling.NEAREST)
        out.append(load_module("glow").glow(rgb) if item["glow"] and item["layer"] == "sprite" else rgb)
    W, H = max(i.width for i in out), max(i.height for i in out)
    for n, im in enumerate(out):                      # pad: centred, bottoms level
        pad = Image.new("RGBA", (W, H)); pad.paste(im, ((W - im.width) // 2, H - im.height)); out[n] = pad
    return out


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
    text = QPlainTextEdit(code if help_only else code.replace(", ", ",\n        ")); text.setReadOnly(True); col.addWidget(text)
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
    return out
'''

NEW_ITEM = dict(layer="front", x=540, y=200, scale=100, hue=0, saturation=100, contrast=100,
                brightness=100, boxes=[], ms=200, glow=False, locked=False)
NEW_SPOT = dict(key="newspot", title="New Spot", pin=[0, 0], hint="Describe it.", unlocker=None,
                include=[], water=["859e81", "293e34", "779584", "b0b590"], depth=236,
                bottom="mixed", wind=3, items=[], effects=[])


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
        # right-click reaches locked images too (topmost first; effects have no number)
        hit = next((g.data(0) for g in self.items(e.position().toPoint()) if g.data(0) is not None), None)
        self.app.right_pick(hit, bool(e.modifiers() & Qt.ControlModifier))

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

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Spot editor")
        self.load()
        self.fx, self.opts = None, dict(box_x=270, box_y=150, box_w=540, box_h=468, bed_shift=0,
                                        shot="", shot_x=0, shot_y=0, shot_scale=100, shot_opacity=50)
        if OPTIONS.exists():
            self.opts.update(json.loads(OPTIONS.read_text()))
        self.canvas, self.list, self.ruler = Canvas(self), QComboBox(), True
        self.list.currentIndexChanged.connect(lambda i: self.show_spot(i))
        bar = self.addToolBar("tools")
        for text, fn in (("New spot", self.new_spot), ("Delete spot", self.delete_spot), ("Add image", self.add),
                         ("Copy image (Ctrl+D)", self.copy), ("Remove image", self.remove),
                         ("Crop", self.crop), ("Lock / unlock", self.lock),
                         ("Implement", self.implement), ("True preview", self.preview),
                         ("Settings", self.settings)):
            bar.addAction(text, fn)
        bar.addWidget(self.list)
        effects = QComboBox(); effects.addItem("Add effect...")
        effects.addItems(sorted(p.stem for p in CUSTOM.glob("*.py") if not p.stem.startswith("gui_")))
        effects.activated.connect(lambda i: (self.add_effect(effects.itemText(i)) if i else None, effects.setCurrentIndex(0)))
        bar.insertWidget(bar.actions()[3], effects)
        box = QCheckBox("Ruler"); box.setChecked(True)
        box.toggled.connect(lambda on: (setattr(self, "ruler", on), self.draw()))
        bar.addWidget(box)
        QShortcut(QKeySequence("Ctrl+D"), self, self.copy)
        self.panel = QScrollArea(); self.panel.setWidgetResizable(True); self.panel.setMinimumWidth(330)
        split = QSplitter(); split.addWidget(self.canvas); split.addWidget(self.panel)
        self.setCentralWidget(split)
        self.sel = None
        self.clock = QElapsedTimer(); self.clock.start()
        self.anims, timer = [], QTimer(self)
        timer.timeout.connect(self.animate); timer.start(50)
        self.list.addItems([s["key"] for s in self.spots])
        self.setup_drafts(self.menuBar(), ROOT / "spots.draft", __doc__)
        self.clean = json.dumps(self.state())
        if self.draft.exists():
            self.restore(json.loads(self.draft.read_text(encoding="utf-8")))

    def state(self):
        return dict(area=self.area, spots=self.spots)

    def restore(self, data):
        self.area, self.spots = data["area"], data["spots"]
        self.list.blockSignals(True); self.list.clear()
        self.list.addItems([s["key"] for s in self.spots]); self.list.blockSignals(False)
        self.show_spot(0)
        self.clean = json.dumps(self.state())

    def add_effect(self, name):
        self.fx = dict(name=name, dx=0, dy=0, params={})
        self.spot["effects"].append(self.fx); self.sel = None; self.form(); self.draw()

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
        b = QPushButton("Game screenshot...")
        b.clicked.connect(lambda: apply("shot", QFileDialog.getOpenFileName(dlg, "Screenshot", str(ROOT), "Images (*.png *.jpg)")[0]))
        f.addRow(b); dlg.exec()
        OPTIONS.write_text(json.dumps(o))

    # ---------- loading and saving ----------
    @staticmethod
    def upgrade(old):
        """Turn settings from the first editor (cols/rows/frames) into boxes."""
        item = {**NEW_ITEM, **old}
        cols, rows = item.pop("cols", 1), item.pop("rows", 1)
        frames = item.pop("frames", [0])
        if cols * rows > 1 and not item["boxes"]:
            w, h = Image.open(SRC / item["file"]).size
            w, h = w // cols, h // rows
            item["boxes"] = [[n % cols * w, n // cols * h, w, h] for n in (f % (cols * rows) for f in frames)]
        return item

    def load(self):
        saved = json.loads(STATE.read_text()) if STATE.exists() else {}
        self.area, self.spots = ["Oregon Coast", "Fish the coast."], []

        def new_area(name, description):
            self.area = [name, description]

        def new_spot(area, **kw):
            spot = {**json.loads(json.dumps(NEW_SPOT)), **kw}
            old = saved.get(spot["key"])
            if old is not None:                      # keep editable image settings
                if isinstance(old, dict):
                    spot["effects"], old = old["effects"], old["items"]
                spot["items"] = [self.upgrade(i) for i in old]
            else:
                for layer, name in (("back", spot.pop("background", None)), ("front", spot.pop("foreground", None))):
                    if name:
                        spot["items"].append({**NEW_ITEM, "file": name, "layer": layer, "x": 540, "y": 155})
                for name, x, y in spot.pop("extras", ()):
                    w, h = Image.open(SRC / name).size
                    spot["items"].append({**NEW_ITEM, "file": name, "x": x + w // 2, "y": y + h // 2})
            spot.pop("background", None); spot.pop("foreground", None); spot.pop("extras", None)
            if not spot["effects"]:
                spot["effects"] = [dict(name=n, dx=0, dy=0, params={}) for n in spot["include"]
                                   if (CUSTOM / f"{n}.py").exists() and not n.startswith("gui_")]
            spot["include"] = []
            for item in spot["items"]:
                if item["layer"] == "back":
                    item["locked"] = True            # backgrounds start locked
            self.spots.append(spot)

        import new_area_spot as na
        read_main(ROOT / "new_area_spot.py", dict(new_area=new_area, new_spot=new_spot, BUILT_IN=na.BUILT_IN,
                  SLOTS=(), BUILD=lambda: None, test_spot=lambda *a, **k: None))

    def implement(self):
        """Work everything out, show the code, then write only if confirmed."""
        code = [f"    coast = new_area({self.area[0]!r}, {self.area[1]!r})"]
        pictures, scripts = {}, {}
        for s in self.spots:
            key, args = s["key"], {k: s[k] for k in NEW_SPOT if k not in ("items", "effects")}
            layers = {"back": None, "front": None}
            include = []
            for n, e in enumerate(s["effects"]):       # one small wrapper file per placed effect
                name = f"gui_{key.replace('-', '_')}_fx{n}"
                scripts[CUSTOM / f"{name}.py"] = WRAPPER.format(base=e["name"], params=e["params"], dx=e["dx"], dy=e["dy"])
                include.append(name)
            for n, it in enumerate(s["items"]):
                frames = render(it)
                if it["layer"] == "sprite":
                    name = f"gui_{key.replace('-', '_')}_{n}"
                    files = [f"{name}_{i}.png" for i in range(len(frames))]
                    pictures.update({CUSTOM / f: im for f, im in zip(files, frames)})
                    steps = [(i, it["x"] - 540, 310 - it["y"], it["ms"]) for i in range(len(files))]
                    scripts[CUSTOM / f"{name}.py"] = (
                        f"def creatures(spot_key):\n    return [dict(frames={files!r}, steps={steps!r}, depth=3)]\n")
                    include.append(name)
                else:
                    if layers[it["layer"]] is None:
                        layers[it["layer"]] = Image.new("RGBA", (1080, 310))
                    im = frames[0]
                    layers[it["layer"]].paste(im, (it["x"] - im.width // 2, it["y"] - im.height // 2), im)
            args["include"], args["pin"] = include, tuple(s["pin"])
            for layer, field in (("back", "background"), ("front", "foreground")):
                args[field] = None
                if layers[layer]:
                    args[field] = f"gui_{key}_{layer}.png"; pictures[SRC / args[field]] = layers[layer]
            code.append("    new_spot(coast, " + ", ".join(f"{k}={v!r}" for k, v in args.items()) + ")")
        code += ["    BUILD()"] + [f"    test_spot({s['key']!r}, open_it=False)" for s in self.spots]
        if not confirm(self, "Save spots", "\n".join(code)):
            return False
        CUSTOM.mkdir(exist_ok=True)
        for path, im in pictures.items():
            im.save(path)
        for path, text in scripts.items():
            path.write_text(text)
        STATE.write_text(json.dumps({s["key"]: dict(items=s["items"], effects=s["effects"]) for s in self.spots}, indent=1))
        write_main(ROOT / "new_area_spot.py", "\n".join(code))
        self.save_draft(self.draft)
        self.statusBar().showMessage("Implemented. Run build.ps1 to put it in the game.")
        return True

    def preview(self):
        if not self.implement():
            return
        run = subprocess.run([sys.executable, "new_area_spot.py"], cwd=ROOT, capture_output=True, text=True)
        png = ROOT / f"preview_{self.spot['key']}_day.png"
        if run.returncode:
            return QMessageBox.warning(self, "Build failed", run.stderr[-1500:])
        self.shot = QLabel(); self.shot.setPixmap(QPixmap(str(png)).scaledToWidth(1080)); self.shot.show()

    # ---------- spots and images ----------
    def new_spot(self):
        self.spots.append({**json.loads(json.dumps(NEW_SPOT)), "key": "spot-" + "abcdef"[len(self.spots) % 6]})
        self.list.addItem(self.spots[-1]["key"]); self.list.setCurrentIndex(len(self.spots) - 1)

    def delete_spot(self):
        if len(self.spots) > 1:
            i = self.list.currentIndex(); self.spots.pop(i); self.list.removeItem(i)

    def show_spot(self, i):
        self.spot, self.sel, self.fx = self.spots[i], None, None
        self.form(); self.draw()

    def add(self):
        file, _ = QFileDialog.getOpenFileName(self, "Picture", str(SRC), "PNG (*.png)")
        if file:
            self.spot["items"].append({**NEW_ITEM, "file": into_src(file), "boxes": []})
            self.sel = self.spot["items"][-1]; self.crop()

    def copy(self):
        if self.sel:
            self.spot["items"].append({**self.sel, "x": self.sel["x"] + 30, "locked": False,
                                       "boxes": [list(b) for b in self.sel["boxes"]]})
            self.sel = self.spot["items"][-1]; self.form(); self.draw()

    def remove(self):
        if self.fx:
            self.spot["effects"] = [e for e in self.spot["effects"] if e is not self.fx]
            self.fx = None; self.form(); self.draw()
            return
        keep = [i for i in self.spot["items"] if i["locked"] or not any(i is p for p in self.picked)]
        if len(keep) < len(self.spot["items"]):
            self.spot["items"] = keep
            self.sel = None; self.form(); self.draw()

    def right_pick(self, number, add):
        item = None if number is None else self.spot["items"][number]
        self.fx = None
        others = [p for p in self.picked if p is not item] if add else []
        self.picked = others + ([item] if item else [])
        self.form(); self.draw()

    def crop(self):
        if self.sel and not self.sel["locked"]:
            boxes = crop_boxes(self, self.sel["file"], self.sel["boxes"])
            if boxes is not None:
                self.sel["boxes"] = boxes
                if len(boxes) > 1:
                    self.sel["layer"] = "sprite"      # only sprites animate
            self.form(); self.draw()

    def lock(self):
        if self.picked:
            lock = not all(p["locked"] for p in self.picked)
            for p in self.picked:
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
        fx = None
        for g in self.canvas.scene().selectedItems():
            if g.data(1) is not None:                 # an effect: remember its offset
                fx = self.spot["effects"][g.data(1)]
                fx["dx"], fx["dy"] = round(g.x()), round(-g.y())
                continue
            item = self.spot["items"][g.data(0)]
            item["x"] = round(g.x() + g.pixmap().width() / 2)
            item["y"] = round(g.y() + g.pixmap().height() / 2)
            picked.append(item)
        changed = {id(p) for p in picked} != {id(p) for p in self.picked}
        had_locked = any(p["locked"] for p in self.picked)
        self.picked, self.fx = picked, fx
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
        order = {"back": 0, "front": 1, "sprite": 2}
        for n, it in sorted(enumerate(self.spot["items"]), key=lambda p: order[p[1]["layer"]]):
            frames = [pixmap(i) for i in render(it)]
            g = sc.addPixmap(frames[0]); g.setData(0, n)
            g.setPos(it["x"] - frames[0].width() / 2, it["y"] - frames[0].height() / 2)
            if it["locked"]:
                g.setAcceptedMouseButtons(Qt.NoButton)    # clicks pass through
            else:
                g.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
                g.setSelected(any(it is p for p in self.picked))
            if it["locked"] and any(it is p for p in self.picked):
                sc.addRect(g.sceneBoundingRect(), QPen(Qt.white, 2, Qt.DashLine)).setAcceptedMouseButtons(Qt.NoButton)
            if it["layer"] == "sprite" and len(frames) > 1:
                self.anims.append((g, frames, [(i, None, None, it["ms"]) for i in range(len(frames))]))
        for n, e in enumerate(self.spot["effects"]):
            try:
                module = load_module(e["name"])
                for k, v in e["params"].items():
                    setattr(module, k, v)
                group = QGraphicsItemGroup(); sc.addItem(group)
                for c in module.creatures(self.spot["key"]):
                    frames = [pixmap(f if isinstance(f, Image.Image) else Image.open(SRC / ("custom_" + f)))
                              for f in c["frames"]]
                    g = QGraphicsPixmapItem(frames[0]); group.addToGroup(g)
                    self.anims.append((g, frames, c["steps"]))
                group.setData(1, n); group.setPos(e["dx"], -e["dy"])
                group.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
                group.setSelected(e is self.fx)
            except Exception as error:
                self.statusBar().showMessage(f"{e['name']}.py failed: {error}")
        self.animate()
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
        text("Key", s["key"], lambda v: (s.__setitem__("key", v), self.list.setItemText(self.list.currentIndex(), v)),
             "lowercase-with-dashes; use it in new_fish")
        text("Title", s["title"], put(s, "title", False))
        text("Hint", s["hint"], put(s, "hint", False))
        fishfile = ROOT / "new_fish.py"
        slugs = re.findall(r"slug=['\"]([a-z-]+)", fishfile.read_text(encoding="utf-8")) if fishfile.exists() else []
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
        if e and (CUSTOM / f"{e['name']}.py").exists():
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
        pick.activated.connect(self.choose); f.addRow("Image", pick)
        it = self.sel if len(self.picked) == 1 else None
        if len(self.picked) > 1:
            f.addRow(QLabel(f"{len(self.picked)} images selected: drag, wheel, Delete or Lock / unlock"))
        if it:
            b = QCheckBox("Locked"); b.setChecked(it["locked"]); b.toggled.connect(lambda _: self.lock()); f.addRow(b)
        if it and not it["locked"]:
            def layer(value):
                it["layer"] = value
                it["locked"] = value == "back"        # a new background locks itself
                self.draw()
                QTimer.singleShot(0, self.form)       # rebuild after this signal ends
            combo("Layer", ["back", "front", "sprite"], it["layer"], layer)
            for k, lo, hi in (("x", 0, 1080), ("y", 0, 683), ("scale", 5, 800), ("hue", -180, 180),
                              ("saturation", 0, 300), ("contrast", 0, 300), ("brightness", 0, 300), ("ms", 20, 5000)):
                knob(f, k, lo, hi, it[k], put(it, k), "ms = time per animation frame")
            g = QCheckBox("Glow (sprite layer)"); g.setChecked(it["glow"]); g.toggled.connect(put(it, "glow")); f.addRow(g)
        self.panel.setWidget(page)


if __name__ == "__main__":
    qt = QApplication(sys.argv)
    w = App(); w.resize(1440, 760); w.show()
    sys.exit(qt.exec())
