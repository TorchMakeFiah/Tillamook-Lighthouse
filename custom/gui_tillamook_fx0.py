# made by spot_gui_generator.py: one placed copy of fog.py
import importlib.util
from pathlib import Path


def creatures(spot_key):
    spec = importlib.util.spec_from_file_location("fx", Path(__file__).with_name("custom_fog.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name, value in {'FADE': 203, 'DRIFT': 45, 'SPREAD_X': 379, 'DENSITY': 23, 'BANKS': 37, 'THICKNESS': 91, 'FADE_SECONDS': 22}.items():
        setattr(mod, name, value)
    out = mod.creatures(spot_key)
    for c in out:
        c["steps"] = [(f, x + 0, y + 0, ms) for f, x, y, ms in c["steps"]]
        c["depth"] = 30
    return out
