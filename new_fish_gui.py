"""FISH EDITOR.  Run: python new_fish_gui.py   (needs PySide6 and spot_gui_generator.py)

Reads the NEW_FISH calls at the bottom of new_fish.py, lets you edit them, and
writes them back (old ones stay commented with #~). "Pick art" copies a picture to
src if missing; drag a box around one fish and it is saved as its own PNG.
"Save draft" (Ctrl+S) writes <fish's name>.draft only; "Implement" changes new_fish.py.
Hover over any field for help. The swimming picture is only an IMPRESSION: real behaviour runs inside the game.
"""
import json, math, sys
from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import *
from spot_gui_generator import ROOT, SRC, read_main, write_main, into_src, knob, pixmap, crop_boxes, confirm, Drafts

CHOICES = dict(idle="hoverer predator school ambusher drifter", chase="tentative steady aggressive skittish",
               fight="diver zigzag charger breacher", flee="stoic cautious ninja goldfish ghost",
               rarity="common uncommon rare")
# ZONE NOTES: edit this text; it shows when you hover over the zone knob.
# Fish using each zone in the original mod: 0 sheepshead, 3 blacktip,
# 4 flounder (deep), 7 redfish, 9 puffer.
ZONE_NOTES = "TBD - need to determine where/what zones mean"

TIPS = dict(zone=ZONE_NOTES, slug="internal id, lowercase-with-dashes", name="shown in game",
            law="the keep rule text", lures="jighead, float, dropshot, swimbait, glidebait",
            baits="live-shrimp, frozen-shrimp, fiddler, mullet, cut-bait (optional bonus)",
            rusty_says="Rusty's lines, separated by |  (6 at most)", rarity="How often it appears",
            stamina="1-5: how long it fights", speed="1-5: how fast", solitary="on = alone, off = a school",
            smallest="must be below usual", usual="a typical catch", largest="must be above usual",
            idle="Movement when left alone. ambusher sits stillest", chase="How it goes after a lure",
            fight="How it fights", flee="How it runs away", spots="Your spot keys, comma separated")
NEW = dict(slug="new-fish", name="New", spots=[], zone=0, usual=(14, 2), smallest=(8, 1), largest=(30, 20),
           law="No limit", idle="ambusher", chase="steady", fight="diver", flee="stoic", rarity="common",
           stamina=3, speed=3, lures=["float"], baits=[], solitary=False, art_file="catches.png",
           art_cell=(0, 0), rusty_says=[])


class App(Drafts, QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fish editor")
        self.fish = []
        read_main(ROOT / "new_fish.py", dict(NEW_FISH=lambda **k: self.fish.append({**NEW, **k}), BUILD=lambda: None))
        self.fish = self.fish or [dict(NEW)]
        layout, left = QHBoxLayout(self), QVBoxLayout()
        self.list, self.view, self.panel = QComboBox(), QLabel(), QScrollArea()
        left.addWidget(self.list)
        for label, fn in (("New fish", self.add), ("Delete fish", self.delete), ("Pick art", self.art), ("Save draft", lambda: self.save_draft(self.draft)), ("Implement", self.implement)):
            b = QPushButton(label); b.clicked.connect(fn); left.addWidget(b)
        self.view.setFixedSize(420, 200); self.view.setStyleSheet("background:#47604f")
        left.addWidget(self.view); layout.addLayout(left)
        self.panel.setWidgetResizable(True); self.panel.setMinimumWidth(420); layout.addWidget(self.panel)
        self.list.currentIndexChanged.connect(self.show_fish)
        self.list.addItems([f["slug"] for f in self.fish])
        bar = QMenuBar(); layout.setMenuBar(bar)
        self.setup_drafts(bar, ROOT / f"{self.d['name']}.draft", __doc__)
        self.clean = json.dumps(self.state())
        if self.draft.exists():
            self.restore(json.loads(self.draft.read_text(encoding="utf-8")))
        self.t = 0
        timer = QTimer(self); timer.timeout.connect(self.swim); timer.start(40)

    def state(self):
        return self.fish

    def restore(self, data):
        self.fish = data
        self.list.blockSignals(True); self.list.clear()
        self.list.addItems([f["slug"] for f in data]); self.list.blockSignals(False)
        self.show_fish(0)
        self.clean = json.dumps(self.state())

    def show_fish(self, i):
        d = self.d = self.fish[i]
        page = QWidget(); form = QFormLayout(page)

        def row(label, widget):
            widget.setToolTip(TIPS.get(label.split()[0], label)); form.addRow(label, widget); return widget

        for k in ("slug", "name", "law"):
            row(k, QLineEdit(d[k])).textEdited.connect(lambda v, k=k: d.__setitem__(k, v))
        for k in ("spots", "lures", "baits", "rusty_says"):
            sep = "|" if k == "rusty_says" else ","
            row(k, QLineEdit(sep.join(d[k]))).textEdited.connect(
                lambda v, k=k, sep=sep: d.__setitem__(k, [x.strip() for x in v.split(sep) if x.strip()]))
        for k, values in CHOICES.items():
            box = QGroupBox(); h = QGridLayout(box)
            for n, value in enumerate(values.split()):
                r = QRadioButton(value); r.setChecked(d[k] == value); h.addWidget(r, n // 3, n % 3)
                r.toggled.connect(lambda on, k=k, value=value: on and d.__setitem__(k, value))
            row(k, box)
        for k, lo, hi in (("zone", 0, 9), ("stamina", 1, 5), ("speed", 1, 5)):
            knob(form, k, lo, hi, d[k], lambda v, k=k: d.__setitem__(k, v), TIPS.get(k, k))
        for k in ("smallest", "usual", "largest"):
            for i, (unit, top) in enumerate((("inches", 200), ("pounds", 700))):
                w = QDoubleSpinBox(); w.setRange(0.1, top); w.setValue(d[k][i])
                w.valueChanged.connect(lambda v, k=k, i=i: d.__setitem__(k, tuple(v if j == i else x for j, x in enumerate(d[k]))))
                row(f"{k} {unit} (0.1 to {top})", w)
        solo = row("solitary", QCheckBox()); solo.setChecked(d["solitary"])
        solo.toggled.connect(lambda v: d.__setitem__("solitary", v))
        self.panel.setWidget(page)
        self.load_art()

    def load_art(self):
        im = Image.open(SRC / self.d["art_file"]).convert("RGBA")
        if self.d["art_cell"] is not None:
            c, r = self.d["art_cell"]; w, h = im.width // 2, im.height // 3
            im = im.crop((c * w, r * h, (c + 1) * w, (r + 1) * h))
        im = im.crop(im.getbbox()); im.thumbnail((110, 80))
        self.right, self.left_ = pixmap(im), pixmap(im.transpose(Image.Transpose.FLIP_LEFT_RIGHT))

    def swim(self):
        self.t += 0.01 * self.d["speed"]
        pm = self.right if math.cos(self.t) > 0 else self.left_
        frame = self.right.__class__(420, 200); frame.fill("#47604f")
        from PySide6.QtGui import QPainter
        p = QPainter(frame)
        p.drawPixmap(int(155 + 140 * math.sin(self.t)), int(70 + 20 * math.sin(self.t * 3)), pm); p.end()
        self.view.setPixmap(frame)

    def add(self):
        self.fish.append({**NEW, "slug": "fish-" + "abcdefghij"[len(self.fish) % 10]})
        self.list.addItem(self.fish[-1]["slug"]); self.list.setCurrentIndex(len(self.fish) - 1)

    def delete(self):
        if len(self.fish) > 1:
            i = self.list.currentIndex(); self.fish.pop(i); self.list.removeItem(i)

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
        code = ["    NEW_FISH(" + ", ".join(f"{k}={v!r}" for k, v in f.items()) + ")" for f in self.fish]
        text = "\n".join(code + ["    BUILD()"])
        if not confirm(self, "Save fish", text):
            return
        write_main(ROOT / "new_fish.py", text)
        self.save_draft(self.draft)
        QMessageBox.information(self, "Implemented", "Implemented. Run build.ps1.")


if __name__ == "__main__":
    qt = QApplication(sys.argv)
    w = App(); w.show()
    sys.exit(qt.exec())
