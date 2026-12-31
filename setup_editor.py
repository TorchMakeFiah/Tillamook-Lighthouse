"""Put your name and wording on the installer and launcher.

Keep in the project top folder. EDIT the settings, then build.ps1 runs it.
Use plain text: no quotes, $ or backslashes inside the settings.
"""
import re
from pathlib import Path

# ----------- your settings -----------
MOD_NAME = "Tillamook Lighthouse"
AUTHOR = "TorchMakeFiah"
AREA = "Oregon Coast"            # match new_area() in new_area_spot.py
FINISH_TEXT = "Ready. Close Cast n Chill, open the launcher and press Play."
# Title picture: a .jpg or .png file in the project folder. "" = keep the current one.
LAUNCHER_IMAGE = "tilly_title.jpg"
# -------------------------------------

# Keeps the original creator's credit, as his licence expects.
CREDIT = f"{MOD_NAME} by {AUTHOR}, based on Tides of the Halifax by Michael Perry"
SRC = Path(__file__).resolve().parent / "src"

for value in (MOD_NAME, AUTHOR, AREA, FINISH_TEXT):
    if not value or any(c in value for c in "\"'$`\\"):
        raise SystemExit(f"setup_editor.py: remove quotes, $ or backslashes from: {value!r}")


def change(text, pattern, new):
    """Replace what follows group 1. Stops if the expected line is missing."""
    text, count = re.subn(pattern, lambda m: m.group(1) + new, text, flags=re.M)
    if not count:
        raise SystemExit(f"setup_editor.py: could not find {pattern}")
    return text


# Installer
path = SRC / "setup.nsi"
text = path.read_text(encoding="utf-8")
for pattern, new in (
    (r'^(Name )".*"', f'"{MOD_NAME}"'),
    (r'^(!define MUI_FINISHPAGE_RUN_TEXT )".*"', f'"Open {MOD_NAME}"'),
    (r'^(!define MUI_FINISHPAGE_TEXT )".*"', f'"{FINISH_TEXT} {CREDIT}."'),
    (r'("\$SMPROGRAMS\\)[^"\\]*\.lnk"', f'{MOD_NAME}.lnk"'),     # Start menu name
    (r'("DisplayName" )".*"', f'"{MOD_NAME} ({AUTHOR})"'),       # Windows app list
):
    text = change(text, pattern, new)
path.write_text(text, encoding="utf-8")

# Launcher window
path = SRC / "tides.py"
text = path.read_text(encoding="utf-8")
string = r"""(?:'[^'\n]*'|"[^"\n]*")"""
for pattern, new in (
    (r"^(\s*win\.title\().*\)$", f"'{MOD_NAME}')"),
    (rf"(create_text\(20,H-18,text=){string}", f"'{CREDIT}'"),
    (rf"(self\.play=button\(bar,){string}", f"'Play {AREA}'"),
):
    text = change(text, pattern, new)
path.write_text(text, encoding="utf-8")
# Title picture (also supplies the installer's side strip)
if LAUNCHER_IMAGE:
    from PIL import Image, ImageOps
    picture = SRC.parent / LAUNCHER_IMAGE
    if not picture.is_file():
        raise SystemExit(f"setup_editor.py: {picture} not found")
    with Image.open(picture) as im:             # 1344 x 756 is the original's size
        ImageOps.fit(im.convert("RGB"), (1344, 756)).save(SRC / "launcher.jpg", quality=92)
    for name, patterns in (
        ("tides.py", (r"(Image\.open\(BASE/)'[^']+'",)),
        ("package.py", (r"(Image\.open\()'[^']+\.jpg'(?=\)\.convert\('RGB'\)\.crop)",
                        r"(for filename in \[)'[^']+\.jpg'")),
    ):
        path = SRC / name
        text = path.read_text(encoding="utf-8")
        for pattern in patterns:
            text = change(text, pattern, "'launcher.jpg'")
        path.write_text(text, encoding="utf-8")
print("Installer and launcher updated.")