"""What every sound is called, what it is for, and how loud the game should play it.

volume is a starting point for the game's mixer (1 is as rendered).
"""

ABOUT = ("Music, ambience and effects for Lifelong Loop, made entirely in code by tools/audio (no samples, no third-party audio). "
         "volume is a suggested starting level, 1 being as rendered.")

FILES = {}


def _add(name, kind, loop, volume, note="", **more):
    FILES[name] = {"kind": kind, "loop": loop, "volume": volume, "note": note, **more}


def _music(name, bpm, key, bars, loop=True, volume=0.8, note="", beats=4):
    _add(name, "music", loop, volume, note, bpm=bpm, key=key, bars=bars, beats=beats)


_music("mus_title", 80, "D major", 32, note="The main theme: kalimba, then electric piano, then strings. The bus bell rings just before the loop point.")
_music("mus_ride", 96, "G major", 36, note="On the bus. Light bossa with a whistled tune.")
_music("mus_fly", 64, "D major", 24, volume=0.75, note="Flying in at dusk. The theme a phrase at a time, on instruments after Vietnam's and a gamelan's, with room for speech in between. The city's lights come at 60 s.")
_music("mus_preschool", 120, "A major", 32, note="Toy piano, pizzicato and glockenspiel.")
_music("mus_school", 128, "D major", 40, note="Primary and secondary: marimba and nylon guitar.")
_music("mus_campus", 84, "A major", 28, note="JC, polytechnic, ITE and university: electric piano and warm synth.")
_music("mus_research", 72, "D major", 24, volume=0.75, note="Quiet wonder. The theme at half speed on bronze bells.")
_music("mus_city", 72, "B minor to D major", 24, note="Alumni and adult learners: evening piano over a slow beat.")
_music("mus_notice", 64, "B minor", 16, volume=0.65, note="For watching a scene. Leaves plenty of room for sounds and speech.")
for _i, _n in enumerate(("Pulse: heartbeat kick and muted plucks.", "Adds bass and soft chords.", "Adds marimba, shaker and claps.", "Adds the main theme."), 1):
    _music(f"mus_loop_sim_{_i}", 100, "D major", 8, note=f"{_n} Start all four together and fade them in one by one; keep their volumes equal, they are already balanced.")
_music("mus_reward", 104, "D major", 3, loop=False, note="The end of the theme, coming home.")
_music("mus_finale", 107, "D major, G major, A major, D major", 43, loop=False, volume=0.85, note="The whole life in one piece. Its last note is the bus bell.")

for _n, _t in (("estate_day", "Housing estate by day: koel, mynas, children far off, a little traffic."), ("estate_night", "The same estate at night: crickets, geckos, a distant hum."),
               ("school", "Children's murmur, a far-off ball, chairs."), ("canteen", "Hawker-style canteen: talk, crockery, fans, a wok."),
               ("campus", "Open campus: breeze, a fountain, passing talk."), ("city", "Downtown: traffic wash and a crossing beeping far off."),
               ("park", "Cicadas, leaves and moving water."), ("rain", "Tropical rain on roofs, soft thunder."),
               ("bus_interior", "Upper deck: motor, air conditioning, road."), ("station", "Train platform: ventilation, escalators, footsteps, quiet talk."),
               ("arrivals", "Arrivals hall in the evening: a big soft room, talk a long way off, trolleys, an escalator, a chime across the hall."),
               ("runway", "A field by the runway at dusk: crickets, a warm breeze, an airfield far off."), ("lab", "Research lab: ventilation, a pump, small machines.")):
    _add(f"amb_{_n}", "ambience", True, 0.8, _t)

for _n, _v, _t in (
        ("ui_hover", 0.5, ""), ("ui_click", 0.7, ""), ("ui_back", 0.7, ""), ("ui_open", 0.7, ""), ("ui_close", 0.7, ""), ("ui_tab", 0.6, ""),
        ("ui_type_1", 0.4, "Pick one of the three at random."), ("ui_type_2", 0.4, ""), ("ui_type_3", 0.4, ""), ("ui_error", 0.7, "Soft: never a telling-off."), ("ui_toggle", 0.7, ""),
        ("bell_bus", 1.0, "The brass stop bell, the game's signature. D6, in tune with all the music."), ("door_open", 0.7, ""), ("door_close", 0.7, ""), ("horn", 0.7, ""),
        ("engine_idle_loop", 0.5, "Safe to pitch from 0.8 to 1.3."), ("engine_run_loop", 0.5, "Pitch with speed, 0.6 to 1.8; cross-fade from idle."),
        ("brake_air", 0.6, ""), ("indicator_loop", 0.4, ""), ("tap_card", 0.6, ""),
        *((f"step_{i}", 0.45, "") for i in range(1, 7)), ("whoosh_soft", 0.6, ""), ("notice_ping", 0.8, "Kaki spots something."), ("card_pick", 0.7, ""), ("card_place", 0.7, ""),
        ("loop_tick", 0.6, ""), ("loop_adjust", 0.7, ""), ("star_1", 0.8, "The three stars are the first three notes of the theme."), ("star_2", 0.8, ""), ("star_3", 0.8, ""),
        ("success", 0.8, ""), ("gentle_fail", 0.7, ""), ("page_turn", 0.6, ""), ("camera", 0.7, ""), ("train_pass", 0.6, ""), ("train_doors", 0.7, "Two soft notes and the doors of a train."),
        ("train_run_loop", 0.6, "Inside a train. Pitch with speed, 0.55 to 1.3."), ("train_tunnel_loop", 0.6, "What a tunnel adds to it."), ("thunder_far", 0.6, ""), ("splash_small", 0.6, ""),
        ("cheer_small", 0.7, ""), ("school_bell", 0.6, ""),
        ("bike_bell", 0.8, "Tring-tring, a fifth above the bus bell."), ("bike_bell_stuck", 0.8, "The same bell when it won't ring."), ("bike_roll_loop", 0.6, "Tyres on a path. Pitch with speed, 0.7 to 1.3."),
        ("bike_tick_loop", 0.6, "Freewheeling. Pitch with speed, 0.25 to 1.7."), ("bike_brake", 0.6, ""), ("bike_stand", 0.7, "The kickstand."),
        ("jet_cabin_loop", 0.6, "Inside a jet in the cruise. Pitch from 0.8 to 1.15."), ("jet_engine_loop", 0.6, "A big jet from about 40 m behind. Pitch with power, 0.5 to 1.4."),
        ("jet_pass", 0.6, "A plane coming in about 300 m off. Gentle enough to play in the background."), ("wheels_down", 0.7, "The landing gear, from the cabin. It locks at 2.7 and 3.2 s."),
        ("wheels_touch", 0.7, "Two chirps and a rumble that settles. Bring runway_roll_loop in under it."), ("runway_roll_loop", 0.6, "Inside, on the runway. Pitch with speed, 0.5 to 1.3."),
        ("thrust_reverse", 0.6, "Loudest at 1.9 s."), ("cabin_chime", 0.7, "A and D: the theme's first reach, coming home."), ("papi_good", 0.6, "On the right path."), ("gate_open", 0.7, ""),
        ("belt_loop", 0.6, "A luggage belt a few metres away."), ("case_down", 0.7, "Its wheels land at 0.44 s.")):
    _add(_n, "effect", _n.endswith("_loop"), _v, _t)

for _who in ("child", "teen", "woman", "man", "elder", "kaki"):
    for _i in range(12):
        _add(f"blip_{_who}_{_i:02d}", "voice", False, 0.6, "")
