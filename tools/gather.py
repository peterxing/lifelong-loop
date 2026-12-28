#!/usr/bin/env python3
"""Gather what the art, audio and research steps wrote into the small files the game reads.

    py tools\\gather.py

  Art/landmarks/landmarks.json  ->  Content/Data/landmarks.json
  Art/audio/audio.json          ->  Content/Data/audio.json
  Art/people/people.json        ->  Content/Data/people.json
  docs/research/*.json          ->  Content/Data/guide.json
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Content" / "Data"
# Modelled, but not placed: our terrain is too flat at Henderson Road, so the bridge would end in mid-air.
NOT_PLACED = {"henderson_waves"}


def load(p):
    p = ROOT / p
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else None


def save(name, value):
    (DATA / name).write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf8", newline="\n")
    print(f"{name}: {len(value)}")


def slug(s):
    """The name dates.json uses for a line of a list: its first six words."""
    return "-".join(re.findall(r"[a-z0-9]+", s.lower())[:6])


def guide():
    """The guide for families. Each line carries the last day it's right as worded, if it has one, and the day it was last checked, if that wasn't the last time."""
    paths, proof = load("docs/research/pathways.json"), load("docs/research/evidence.json")
    if not paths or not proof:
        return
    dates, seen = load("docs/research/dates.json") or {}, load("docs/research/checked.json") or {}
    asof = seen.get("asOf") or paths["asOf"]

    def with_dates(row, i):
        until, on = dates.get(i, {}).get("until"), seen.get("late", {}).get(i)
        return dict(row, **({"until": until} if until else {}), **({"on": on} if on and on != asof else {}))

    stages = []
    for s in paths["stages"]:
        stages.append(dict(id=s["id"], name=s["name"], ages=s["ages"], facts=[with_dates({k: f[k] for k in ("id", "title", "text", "source", "url", "published", "for", "new") if k in f}, f["id"]) for f in s["facts"]],
                           checklist=[with_dates(dict(text=c["text"], url=c.get("url", "")), f"{s['id']}:{slug(c['text'])}") for c in s["checklist"]],
                           changes=s["changes"], changesUntil=[dates.get(f"{s['id']}:{slug(c)}", {}).get("until", "") for c in s["changes"]]))
    save("guide.json", dict(asOf=asof, places=seen.get("places", paths["asOf"]), stages=stages, help=[with_dates(x, "help:" + slug(x["name"])) for x in proof["help_services"]]))


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    marks = load("Art/landmarks/landmarks.json")
    if marks:
        rows = []
        for key, v in (marks.items() if isinstance(marks, dict) else ((m["file"], m) for m in marks)):
            if key not in NOT_PLACED and (ROOT / "Art" / "landmarks" / v["file"]).exists():
                row = dict(id=key, name=v["name"], file=v["file"], origin=v["origin"], about=v.get("about", ""), height=v.get("height", 0))
                wheel = v.get("pivots", {}).get("wheel")
                if wheel:
                    row["wheel_axis"] = wheel["axis"]
                rows.append(row)
        save("landmarks.json", rows)

    audio = load("Art/audio/audio.json")
    if audio:
        rows = audio["files"] if isinstance(audio, dict) else audio
        save("audio.json", [dict(name=r["name"], volume=r.get("volume", 1.0)) for r in rows if (ROOT / "Art" / "audio" / r.get("file", r["name"] + ".wav")).exists()])

    people = load("Art/people/people.json")
    if people:
        save("people.json", {p["name"]: dict(walk=p.get("walk_speed", 1.1), run=p.get("run_speed", 2.6), tall=p["height"], seat=p.get("seat_height", 0), group=p.get("group", "")) for p in people["people"]})

    guide()


if __name__ == "__main__":
    main()
