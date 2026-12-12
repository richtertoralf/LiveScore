import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
__version__ = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def build(root=ROOT):
    """Softwarestand aus der Buildinformation der Installation (installation.json).

    Ohne Installation, etwa im Checkout, bleiben Commit und Branch unbekannt (None);
    sie werden nie aus Git abgeleitet.
    """
    try:
        info = json.loads((root / "installation.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = {}
    return {"version": __version__, "commit": info.get("commit") or None,
            "branch": info.get("branch") or None, "dirty": bool(info.get("dirty"))}
