"""FISH EDITOR.  Run: python new_fish_gui.py   (needs PySide6 and spot_gui_generator.py)

Reads the NEW_FISH calls at the bottom of new_fish.py, lets you edit them, and
writes them back (old ones stay commented with #~). "Pick art" copies a picture to
src if missing; drag a box around one fish and it is saved as its own PNG.
"Save draft" (Ctrl+S) writes fish.draft only; "Implement" writes fish.json, which
new_fish.py reads. Ctrl+Z undoes.
ONE fish is open at a time: New, Load, then Implement adds or updates just that
one, and refuses if something is wrong. The shader's moving effects don't apply to
fish: the game shows each as one still picture.
Hover over any field for help. The swimming picture is only an IMPRESSION: real behaviour runs inside the game.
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
import copy, json, math, sys
from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import *
from spot_gui_generator import ROOT, SRC, into_src, knob, pixmap, crop_boxes, confirm, Drafts, shader_box, read_json, add_tips
import shader

CHOICES = dict(idle="hoverer predator school ambusher drifter", chase="tentative steady aggressive skittish",
               fight="diver zigzag charger breacher", flee="stoic cautious ninja goldfish ghost",
               rarity="common uncommon rare")
# ZONE NOTES: edit this text; it shows when you hover over the zone knob.
# Fish using each zone in the original mod: 0 sheepshead, 3 blacktip,
# 4 flounder (deep), 7 redfish, 9 puffer.
ZONE_NOTES = "TBD - need to determine where/what zones mean"

TIPS = dict(zone=ZONE_NOTES + "\nA number 0-9 for the swim area (depth and left/right).", slug="internal id, lowercase-with-dashes", name="shown in game",
            law="the keep rule text", lures="jighead, float, dropshot, swimbait, glidebait",
            rusty_says="Rusty's lines, separated by |  (6 at most)", rarity="How often it appears",
            stamina="1-5: how long it fights", speed="1-5: how fast", solitary="on = alone, off = a school",
            smallest="must be below usual", usual="a typical catch", largest="must be above usual",
            idle="Movement when left alone. ambusher sits stillest", chase="How it goes after a lure",
            fight="How it fights", flee="How it runs away", spots="Your spot keys, comma separated")
NEW = dict(slug="new-fish", name="New", spots=[], zone=0, usual=(14, 2), smallest=(8, 1), largest=(30, 20),
           law="No limit", idle="ambusher", chase="steady", fight="diver", flee="stoic", rarity="common",
           stamina=3, speed=3, lures=["float"], solitary=False, art_file="catches.png",
           art_cell=(0, 0), rusty_says=[])


class App(Drafts, QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fish editor")
        self.fish = []
        self.fish = read_json("fish.json", {"editor": []})["editor"][:1]
        self.origin = self.fish[0]["slug"] if self.fish else None
        self.fish = self.fish or [copy.deepcopy(NEW)]
        layout, left = QHBoxLayout(self), QVBoxLayout()
        self.view, self.panel = QLabel(), QScrollArea()
        self.view.setFixedSize(420, 300); self.view.setStyleSheet("background:#47604f")
        left.addWidget(self.view); layout.addLayout(left)
        self.panel.setWidgetResizable(True); self.panel.setMinimumWidth(420); layout.addWidget(self.panel)
        self.show_fish()
        top = QWidget(); rows = QVBoxLayout(top); menu, tools = QMenuBar(), QToolBar()
        rows.addWidget(menu); rows.addWidget(tools); layout.setMenuBar(top)
        for label, fn, tip in (("New", self.add, "Start a blank fish."),
                               ("Load...", self.load_item, "Open a draft or a fish already in the game."),
                               ("Pick art", self.art, "Choose a PNG and drag a box around one fish, facing right."),
                               ("Save draft", self.save_draft, "Keep your work without touching the game (Ctrl+S).")):
            tools.addAction(label, fn).setToolTip(tip)
        gap = QWidget(); gap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred); tools.addWidget(gap)
        tools.addAction("Remove from game", self.delete).setToolTip("Take this fish out of fish.json.")
        tools.addAction("Implement", self.implement).setToolTip("Check this fish and put it into fish.json.")
        self.setup_drafts(menu, "fish", __doc__)
        self.clean = json.dumps(self.state())
        if self.drafts():
            self.restore(json.loads(self.drafts()[0].read_text(encoding="utf-8")))
        self.t = 0
        timer = QTimer(self); timer.timeout.connect(self.swim); timer.start(40)

    def state(self):
        return dict(fish=self.fish[0], origin=self.origin)

    def restore(self, data):
        one = data[0] if isinstance(data, list) else data["fish"]      # old drafts held a list
        self.origin = one["slug"] if isinstance(data, list) else data["origin"]
        self.fish = [copy.deepcopy({**NEW, **one})]
        self.show_fish()
        self.clean = json.dumps(self.state())

    def show_fish(self):
        d = self.d = self.fish[0]
        d.pop("baits", None)                          # dropped from older drafts
        page = QWidget(); form = QFormLayout(page)

        def row(label, widget):
            widget.setToolTip(TIPS.get(label.split()[0], label)); form.addRow(label, widget); return widget

        for k in ("slug", "name", "law"):
            row(k, QLineEdit(d[k])).textEdited.connect(lambda v, k=k: d.__setitem__(k, v))
        for k in ("spots", "rusty_says"):
            sep = "|" if k == "rusty_says" else ","
            row(k, QLineEdit(sep.join(d[k]))).textEdited.connect(
                lambda v, k=k, sep=sep: d.__setitem__(k, [x.strip() for x in v.split(sep) if x.strip()]))
        for k, values in (("lures", "jighead float dropshot swimbait glidebait"),):
            box = QGroupBox(); h = QGridLayout(box)
            for n, value in enumerate(values.split()):
                r = QRadioButton(value); r.setAutoExclusive(False); r.setChecked(value in d[k]); h.addWidget(r, n // 3, n % 3)
                r.toggled.connect(lambda on, k=k, value=value: d.__setitem__(
                    k, [x for x in d[k] if x != value] + ([value] if on else [])))
            row(k, box)
        shader_box(form, d.setdefault("shader", {}), self.load_art, animated=False)
        for k, values in CHOICES.items():
            box = QGroupBox(); h = QGridLayout(box)
            for n, value in enumerate(values.split()):
                r = QRadioButton(value); r.setChecked(d[k] == value); h.addWidget(r, n // 3, n % 3)
                r.toggled.connect(lambda on, k=k, value=value: on and d.__setitem__(k, value))
            row(k, box)
        for k, lo, hi in (("zone", 0, 9), ("stamina", 1, 5), ("speed", 1, 5)):
            knob(form, k, lo, hi, d[k], lambda v, k=k: d.__setitem__(k, v), TIPS.get(k, k))
        for k in ("smallest", "usual", "largest"):
            for i, (unit, top) in enumerate((("inches", 1000), ("pounds", 5000))):
                w = QDoubleSpinBox(); w.setRange(0.1, top); w.setValue(d[k][i])
                w.valueChanged.connect(lambda v, k=k, i=i: d.__setitem__(k, tuple(v if j == i else x for j, x in enumerate(d[k]))))
                row(f"{k} {unit} (0.1 to {top})", w)
        solo = row("solitary", QCheckBox()); solo.setChecked(d["solitary"])
        solo.toggled.connect(lambda v: d.__setitem__("solitary", v))
        add_tips(form, TIPS)
        self.panel.setWidget(page)
        self.load_art()

    def picture(self):
        """The fish picture, cropped and shaded."""
        im = Image.open(SRC / self.d["art_file"]).convert("RGBA")
        if self.d["art_cell"] is not None:
            c, r = self.d["art_cell"]; w, h = im.width // 2, im.height // 3
            im = im.crop((c * w, r * h, (c + 1) * w, (r + 1) * h))
        return shader.apply(im.crop(im.getbbox()), self.d.get("shader", {}))

    def load_art(self):
        self.art_now = self.picture()

    def swim(self):
        """Smallest, usual and largest, drawn to relative length."""
        from PySide6.QtGui import QPainter
        from PySide6.QtCore import Qt
        self.t += 0.01 * self.d["speed"]
        flip = math.cos(self.t) <= 0
        art = self.art_now.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else self.art_now
        frame = pixmap(Image.new("RGBA", (420, 300), "#47604f"))
        p = QPainter(frame); p.setPen(Qt.white)
        big = max(self.d["largest"][0], 0.1)
        for n, key in enumerate(("smallest", "usual", "largest")):
            w = max(4, round(170 * self.d[key][0] / big))
            h = max(1, round(art.height * w / art.width))
            if h > 85:
                w, h = max(1, round(w * 85 / h)), 85
            fish = pixmap(art.resize((w, h), Image.Resampling.NEAREST))
            p.drawText(6, n * 100 + 14, f"{key}: {self.d[key][0]:g} in")
            p.drawPixmap(int(125 + 100 * math.sin(self.t + n)), n * 100 + 55 - h // 2, fish)
        p.end()
        self.view.setPixmap(frame)

    def add(self):
        if self.discard_ok():
            self.restore(dict(fish=dict(copy.deepcopy(NEW), slug="new-fish"), origin=None))

    def implemented(self):
        return {x["slug"]: dict(fish=x, origin=x["slug"]) for x in read_json("fish.json", {"editor": []})["editor"]}

    def delete(self):
        """Pick any fish in fish.json and take it out. Drafts are kept."""
        data = read_json("fish.json", None)
        names = [x["slug"] for x in data["fish"]] if data else []
        if not names:
            return QMessageBox.information(self, "Remove", "No fish are in the game.")
        slug, ok = QInputDialog.getItem(self, "Remove from game", "Fish to remove:", names, 0, False)
        if not ok:
            return
        locks = [x["key"] for x in read_json("spots.json", {"spots": []})["spots"] if x["unlocker"] == slug]
        note = f"\n\nIt unlocks these spots, so change them before building: {', '.join(locks)}" if locks else ""
        if QMessageBox.question(self, "Remove", f"Remove '{slug}' from the game?{note}") != QMessageBox.Yes:
            return
        for key in ("fish", "editor"):
            data[key] = [x for x in data[key] if x["slug"] != slug]
        (ROOT / "fish.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        if slug == self.origin:
            self.origin = None

    def problems(self):
        """Why this fish cannot be implemented ('' if it can)."""
        import re, new_fish
        d = self.d
        others = [x for x in read_json("fish.json", {"fish": []})["fish"] if x["slug"] != self.origin]
        if d["slug"] in [x["slug"] for x in others]:
            return f"A fish with slug '{d['slug']}' already exists. Load it, or change the slug."
        if d["name"].strip().lower() in [x["name"].strip().lower() for x in others]:
            return f"A fish named '{d['name']}' already exists."
        stock = re.sub(r"(?ms)^[ \t]*# >>> NEW_FISH.*?# <<< NEW_FISH", "", (SRC / "fish.py").read_text(encoding="utf-8"))
        if re.search(rf"['\"]{re.escape(d['slug'])}['\"]", stock):
            return f"'{d['slug']}' is used by the original mod. Pick another slug."
        spots = read_json("spots.json", {"spots": []})["spots"]
        if not spots:
            return "No spots exist yet. Implement a spot first."
        new_fish._names = lambda: dict(keys={x["key"]: x["unlocker"] for x in spots}, area={})
        new_fish._FISH.clear()
        try:
            new_fish.NEW_FISH(**{k: v for k, v in d.items() if k != "shader"})   # the build's own checks
        except (SystemExit, Exception) as error:
            return str(error)
        return ""

    def art(self):
        file, _ = QFileDialog.getOpenFileName(self, "Sheet or fish (facing right)", str(SRC), "PNG (*.png)")
        if not file:
            return
        name = into_src(file)
        boxes = crop_boxes(self, name, single=True)
        if boxes is None:
            return
        if boxes:
            x, y, w, h = boxes[0]
            cut = f"{name[:-4]}_{x}_{y}_{w}x{h}.png"
            Image.open(SRC / name).crop((x, y, x + w, y + h)).save(SRC / cut)
            name = cut
        self.d.update(art_file=name, art_cell=None); self.load_art()

    def implement(self):
        """Check this fish, then add or update only this one in fish.json."""
        error = self.problems()
        if error:
            return QMessageBox.warning(self, "Cannot implement", error)
        entry = {k: v for k, v in self.d.items() if k != "shader"}
        picture = None
        if self.d.get("shader", {}).get("on"):
            entry.update(art_file=f"gui_fish_{self.d['slug']}.png", art_cell=None)
            picture = self.picture()
        if not confirm(self, "Save fish.json", json.dumps(entry, indent=1)):
            return
        if picture:
            picture.save(SRC / entry["art_file"])
        data = read_json("fish.json", {"fish": [], "editor": []})
        for rows, new in ((data["fish"], entry), (data["editor"], self.d)):
            at = next((n for n, x in enumerate(rows) if x["slug"] == self.origin), len(rows))
            rows[at:at + 1] = [new]
        (ROOT / "fish.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        self.origin = self.d["slug"]
        self.save_draft()
        QMessageBox.information(self, "Implemented", "Implemented. Run build.ps1.")


if __name__ == "__main__":
    qt = QApplication(sys.argv)
    w = App(); w.show()
    sys.exit(qt.exec())
