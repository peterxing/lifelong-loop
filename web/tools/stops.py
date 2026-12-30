"""Every stop you can travel to: the ten in Content/Data/stops.json, and the one for students from abroad, which only the web version has."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def every_stop():
    ten = json.loads((ROOT / "Content" / "Data" / "stops.json").read_text(encoding="utf8"))
    return ten + [json.loads((ROOT / "web" / "src" / "overseas.json").read_text(encoding="utf8"))["stage"]]
