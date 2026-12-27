#!/usr/bin/env python3
"""Furnish the 33 rooms and seat the people in them: Art/kit.json -> Content/Data/rooms.json.

    py tools\\stage_rooms.py

Room space is the kit's own: x to the right as you look in, y into the room, the open side at y = -2.8.
A turn of 0 faces out of the room towards us; positive turns go anticlockwise seen from above.
Chair and seat positions come from the kit's manifest, so a chair always meets its table.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = {a["name"].replace("SM_", ""): a for a in json.loads((ROOT / "Art" / "kit.json").read_text(encoding="utf8"))["assets"]}
CAST = {p["name"]: p for p in json.loads((ROOT / "Art" / "people" / "people.json").read_text(encoding="utf8"))["people"]}
AGE_SEAT = {5: 0.17, 10: 0.27, 15: 0.34, 18: 0.36, 21: 0.36, 30: 0.36, 42: 0.36}


def seat_of(who):
    if who in CAST and CAST[who].get("seat_height"):
        return CAST[who]["seat_height"]
    tail = who.rsplit("_", 1)[-1]
    return AGE_SEAT.get(int(tail), 0.35) if tail.isdigit() else 0.17 if who == "xin_yi" else 0.35


class Thing:
    """A piece of furniture at a place, a turn and a scale."""

    def __init__(self, name, x, y, turn=0.0, scale=1.0, lift=0.0):
        self.a, self.name, self.x, self.y, self.turn, self.k, self.lift = KIT[name], name, x, y, turn, scale, lift

    def at(self, x, y):
        t = math.radians(self.turn)
        return self.x + (x * math.cos(t) - y * math.sin(t)) * self.k, self.y + (x * math.sin(t) + y * math.cos(t)) * self.k


class Room:
    def __init__(self, scene, scale=0.87):
        self.id, self.k, self.props, self.people = scene, scale, [], []

    def put(self, name, x, y, turn=0.0, scale=None, lift=0.0):
        t = Thing(name, x, y, turn, self.k if scale is None else scale, lift)
        self.props.append([f"{t.a['category']}/{name}", round(x, 3), round(y, 3), round(turn, 1), round(t.k, 3), round(lift, 3)])
        return t

    def on(self, table, name, x=0.0, y=0.0, turn=0.0, scale=None):
        """Something small on a table top."""
        px, py = table.at(x, y)
        return self.put(name, px, py, table.turn + turn, scale, table.lift + table.a["top_z"] * table.k)

    def chair(self, table, i, kind, scale=None):
        """A chair at one of the places the table was made for."""
        x, y, turn = table.a["chairs"][i]
        px, py = table.at(x, y)
        return self.put(kind, px, py, table.turn + turn, scale)

    def sit(self, seat, clip="sit_idle", i=0):
        x, y, z, turn = seat.a["seats"][i]
        px, py = seat.at(x, y)
        self.people.append([round(px, 3), round(py, 3), round(seat.turn + turn, 1), clip, round(seat.lift + z * seat.k, 3)])

    def stand(self, x, y, turn=0.0, clip="idle"):
        self.people.append([x, y, turn, clip, -1])


def dining(r, laid=()):
    """The table at home, seen from the living room: places 2 and 3 face us, and there's one at each end."""
    t = r.put("DiningTable", 0.0, 0.0)
    ends = dict(left=(-0.98, 0.05, 90), right=(0.98, 0.05, -90), middle=(0.0, 0.60, 0))
    def place(where):
        if where in ends:
            x, y, turn = ends[where]
            px, py = t.at(x, y)
            return r.put("DiningChair", px, py, turn)
        return r.chair(t, where, "DiningChair")
    for name, x, y, turn in laid:
        r.on(t, name, x, y, turn)
    return t, place


def scenes(who):
    s = {}

    def room(i, scale=0.87):
        s[f"op-{i:02d}"] = r = Room(f"op-{i:02d}", scale)
        return r

    # ---- preschool
    r = room(1, 0.72)
    t = r.put("LowTable", 0.35, 0.15)
    seats = [r.chair(t, i, "LowChair") for i in (1, 2, 3)]
    r.stand(-0.95, 0.10, 48)
    r.sit(seats[1])
    r.on(t, "Worksheets", 0.05, 0.05, 12)
    r.put("ChildTable", 2.45, -0.35, 24)

    r = room(2)
    t, place = dining(r, [("Phone", 0.45, 0.02, 80), ("Mug", 0.34, 0.24, 30), ("Mug", -0.12, 0.10, -20)])
    a, b, c = place("right"), place(2), place(3)
    r.sit(a), r.sit(b), r.sit(c)

    r = room(3)
    r.stand(-1.05, 0.05, 30), r.stand(1.05, 0.05, -34), r.stand(0.05, -0.45, 6)

    # ---- primary
    def classroom(i, teacher, desk, pupil_clip, scale):
        r = room(i, scale)
        rows = [r.put("StudentDesk", x, y) for y in (-0.15, 1.05) for x in (0.45, 1.75)] + [r.put("StudentDesk", -0.85, 1.05)]
        chairs = [r.chair(d, 0, "StudentChair") for d in rows]
        for k, d in enumerate(rows):
            r.on(d, "Worksheets", 0.0, 0.02, (k * 37) % 21 - 10, 0.62 * scale)
        td = r.put("TeacherDesk", -2.35, 1.0, 32, 0.87)
        r.on(td, "BookPile_B", -0.35, 0.05, 10), r.on(td, "BookPile_A", 0.38, 0.08, -14)
        r.stand(*teacher)
        r.sit(chairs[desk], pupil_clip)
        return r

    classroom(4, (-0.55, 0.05, 42), 0, "sit_write", 0.74)

    def deck(i, scale=0.87):
        r = room(i, scale)
        return r, r.put("CanteenTable", 0.0, 0.1)

    r, t = deck(5, 0.74)
    r.sit(t, "sit_write", 3), r.sit(t, "sit_write", 5)
    r.on(t, "Worksheets", 0.55, 0.28, 6), r.on(t, "Tablet", -0.6, 0.30, 180), r.on(t, "BookPile_A", 0.05, 0.05, 30)

    r = room(6)
    t, place = dining(r, [("Worksheets", -0.32, 0.16, 180), ("BookPile_A", 0.10, 0.05, 12), ("Mug", 0.45, 0.05, 0)])
    a, b, c = place("right"), place(2), place(3)
    r.sit(a), r.sit(b, "sit_write"), r.sit(c)

    def canteen(i, scale=0.87):
        r = room(i, scale)
        r.put("CanteenTable", 2.55, 0.45, 90)
        return r, r.put("CanteenTable", 0.0, -0.05)

    r, t = canteen(7, 0.74)
    r.sit(t, "sit_idle", 3), r.sit(t, "sit_idle", 5)
    r.stand(-1.50, 0.15, 50)
    r.on(t, "BookPile_A", 0.55, 0.18, 14), r.on(t, "Mug", -0.45, 0.22, 0)

    # ---- secondary
    r = room(8)
    c = r.put("OfficeChair", 0.55, 0.35, 14)
    r.sit(c)
    r.put("BookPile_B", 1.25, 0.15, 20, 1.0), r.put("LaptopOpen", 0.55, 1.78, 180, 1.0, 0.74)

    def office(i, seated_clip="sit_type", other=(-0.80, -0.05, 46), piles=True, first_sits=True):
        r = room(i)
        d = r.put("OfficeDesk", 0.75, 0.0)
        c = r.chair(d, 0, "OfficeChair")
        steps = [lambda: r.sit(c, seated_clip), lambda: r.stand(*other)]
        for f in steps if first_sits else steps[::-1]:
            f()
        if piles:
            r.on(d, "BookPile_A", -0.52, 0.02, 12)
        r.on(d, "Mug", 0.58, 0.05, 30)
        return r, d

    r, d = office(9)
    r.on(d, "BookPile_B", -0.30, 0.14, -8), r.put("BookPile_B", 1.65, -0.35, 24, 1.0), r.put("BookPile_A", 1.95, -0.20, 60, 1.0)
    r.put("OfficeDesk", -2.3, 0.85, 62)

    r = room(10)
    r.put("Workbench", 0.55, 0.35, 90)
    r.stand(1.32, 0.35, -78, "think"), r.stand(-0.75, 0.0, 52)

    r = room(11)
    t, place = dining(r, [("Worksheets", 0.32, 0.14, 180), ("BookPile_B", -0.36, 0.06, 20)])
    c = place(3)
    place(2)
    r.stand(-1.35, 0.05, 58), r.sit(c)

    # ---- junior college
    def library(i, order, laptop=True, stander=(-1.42, 0.05, 48)):
        r = room(i)
        t = r.put("LibraryTable", 0.30, 0.0)
        chairs = {k: r.chair(t, k, "StudentChair") for k in (3, 4, 5)}
        for o in order:
            r.stand(*stander) if o == "stand" else r.sit(chairs[o[0]], o[1])
            if o != "stand":
                x = t.a["chairs"][o[0]][0]
                r.on(t, "LaptopOpen" if o[1] == "sit_type" else "Worksheets", x, 0.26, 180)
        r.on(t, "BookPile_B", -0.80, 0.05, 12)
        return r

    library(12, [(4, "sit_type"), "stand"])
    classroom(13, (-0.65, -0.10, 38), 0, "sit_idle", 0.87)
    r, t = deck(14)
    r.sit(t, "sit_write", 3), r.sit(t, "sit_idle", 5), r.stand(1.55, 0.25, -46)
    r.on(t, "BookPile_B", -0.72, 0.05, 8), r.on(t, "Mug", 0.45, 0.22, 0)

    # ---- polytechnic
    library(15, [(3, "sit_type"), (5, "sit_idle")])
    office(16)
    r, t = canteen(17)
    r.sit(t, "sit_idle", 3), r.sit(t, "sit_idle", 5), r.stand(-1.55, 0.15, 48)
    r.on(t, "Mug", 0.45, 0.22, 0), r.on(t, "Phone", -0.42, 0.30, 170)

    # ---- ITE
    r = room(18)
    r.put("Workbench", 0.60, 0.30, 90), r.put("Workbench", 2.55, 0.05, 90)
    r.stand(-0.80, 0.0, 50), r.stand(1.37, 0.30, -76)
    r = room(19)
    t, place = dining(r, [("BookPile_B", -0.02, 0.08, 14), ("Worksheets", -0.34, 0.18, 180), ("Mug", 0.42, 0.10, 0)])
    a, b = place(2), place("right")
    r.sit(a, "sit_write"), r.sit(b)
    r, t = canteen(20)
    r.sit(t, "sit_idle", 5), r.stand(-1.05, 0.25, 40)
    r.on(t, "Mug", 0.42, 0.24, 0), r.on(t, "Phone", 0.66, 0.28, 175)

    # ---- university
    r = room(21)
    p = r.put("Lectern", -1.15, 0.45, 20)
    x, y = p.at(0.0, 0.58)
    r.people.append([round(x, 3), round(y, 3), 20, "idle", -1])
    r.stand(0.45, -0.05, -14), r.stand(1.40, 0.10, -30)
    for sx in (-2.62, 2.62):
        r.put("LectureSeats_4", sx, -1.20, 180, 0.87, 0.16), r.put("LectureSeats_4", sx, -2.06, 180, 0.87, 0.32)
    office(22, "sit_idle")
    r, t = canteen(23)
    r.sit(t, "sit_idle", 3), r.sit(t, "sit_idle", 5)
    r.on(t, "Mug", -0.42, 0.24, 0), r.on(t, "Mug", 0.42, 0.24, 180)
    r = room(24)
    t, place = dining(r, [("LaptopOpen", 0.0, 0.14, 180), ("Mug", 0.36, 0.16, 0), ("BookPile_A", -0.46, 0.05, 20)])
    r.sit(place("middle"), "sit_type")

    # ---- research
    r = room(25)
    r.put("LabBench", 0.10, -0.15)
    r.stand(-0.55, 0.52, 14), r.stand(0.52, 0.52, -14)
    office(26, "sit_idle")
    library(27, [(4, "sit_type"), "stand"])

    # ---- alumni
    r = room(28)
    r.put("Workbench", 0.60, 0.30, 90)
    r.stand(1.37, 0.30, -76, "think"), r.stand(-0.80, 0.0, 50)
    office(29, "sit_idle")
    r, t = deck(30)
    r.sit(t, "sit_type", 4), r.stand(1.45, 0.20, -46)
    r.on(t, "LaptopOpen", 0.0, 0.30, 180), r.on(t, "Mug", -0.45, 0.10, 0)

    # ---- adult learners
    r = room(31)
    t, place = dining(r, [("Mug", -0.30, 0.18, 0), ("Mug", 0.42, 0.06, 90), ("LaptopOpen", 0.05, -0.12, 150)])
    a, b = place(2), place("right")
    r.sit(a), r.sit(b)
    classroom(32, (-0.60, -0.05, 40), 1, "sit_idle", 0.87)
    r = room(33)
    t = r.put("ClinicChair_Row", 0.12, 0.0)
    r.sit(t, "sit_type", 1), r.sit(t, "sit_idle", 0), r.sit(t, "sit_idle", 2)
    r.put("BookPile_A", -1.25, -0.15, 20, 1.0)
    return s


def main():
    ops = json.loads((ROOT / "Content" / "Data" / "opportunities.json").read_text(encoding="utf8"))
    who = {o["id"]: o["who"] for o in ops}
    done = scenes(who)
    out, bad = {}, 0
    for o in ops:
        r = done[o["id"]]
        if len(r.people) != len(o["who"]):
            print("PEOPLE DON'T MATCH", o["id"], len(r.people), o["who"])
            bad += 1
        for a in range(len(r.people)):
            for b in range(a):
                d = math.dist(r.people[a][:2], r.people[b][:2])
                if d < 0.42:
                    print("TOO CLOSE", o["id"], o["who"][a], o["who"][b], round(d, 2))
                    bad += 1
        out[o["id"]] = dict(props=r.props, people=r.people)
    (ROOT / "Content" / "Data" / "rooms.json").write_text(json.dumps(out, indent=None, separators=(",", ":")).replace('"op-', '\n"op-') + "\n", encoding="utf8", newline="\n")
    print(f"{len(out)} rooms, {sum(len(r['props']) for r in out.values())} pieces of furniture, {bad} problems")


if __name__ == "__main__":
    main()
