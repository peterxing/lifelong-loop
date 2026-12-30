# Build it yourself

Everything in Lifelong Loop is made by scripts. This page goes from an empty folder to a packaged game for Windows, and then to the browser version.

## What you need

- Windows 11, 32 GB of memory and about 40 GB of free disk
- [Unreal Engine 5.9](https://www.unrealengine.com/download)
- [Blender 5.3](https://www.blender.org/download/), only if you want to change models
- Python 3.12, with `pip install -r tools/requirements.txt`
- A C++ compiler: Visual Studio 2022 with "Game development with C++". If you'd rather not install Visual Studio, `py tools\setup\get_compiler.py` fetches Microsoft's compiler and Windows SDK into a folder beside the project. Running it means you accept [Microsoft's licence terms](https://visualstudio.microsoft.com/license-terms/) for them.

Keep `lifelong-loop` in a folder of its own: the scripts use `..\_ll-cache` for downloads and logs.

## Just open the project

The release has a `city-content.zip` with the finished city meshes, which are too big for the repository. Unzip it into the project's `Content` folder, so that you have `Content\City`, then:

```powershell
tools\unreal\compile.ps1            # the game's C++
```

Open `LifelongLoop.uproject`, and press Play in the `Singapore` level. The level looks empty in the editor: the city's 270 map tiles arrive while the game runs, nearest first.

## Make the city again

```powershell
$o = "..\_ll-cache\osm"
# Download Singapore.osm.pbf from https://download.bbbike.org/osm/bbbike/Singapore/ into $o, then:
py tools\osm\fetch_coast.py --help                  # the eastern shoreline, which that file cuts off
py tools\osm\extract.py --pbf $o\Singapore.osm.pbf --border $o\border.geojson --coast $o\coast-east.json --out $o\sg.pkl
py tools\osm\terrain.py --sg $o\sg.pkl --cache $o\dem --out $o\terrain.npz
py tools\osm\prepare.py --sg $o\sg.pkl --terrain $o\terrain.npz --hdb $o\hdb.csv --landmarks Art\landmarks\landmarks.json --out $o\tiles
py tools\osm\facades.py --out Art\textures
py tools\osm\clouds.py --out Art\textures
py tools\osm\build_city.py --tiles $o\tiles --terrain $o\terrain.npz --out $o\city
py tools\osm\export_world.py --tiles $o\tiles --terrain $o\terrain.npz --preschools $o\centres.csv --older $o\preschools.geojson --schools $o\schools.csv --city $o\city --out Content\World
py tools\osm\island_map.py --sg $o\sg.pkl --out Art\textures
```

`hdb.csv`, `schools.csv`, `centres.csv` and `preschools.geojson` are the four data.gov.sg datasets listed in [CREDITS.md](CREDITS.md). Run each script with `--help` to see its options. The city takes about half an hour with four workers.

## Make the models, people and sounds again

```powershell
# Models and characters: each script says at the top how to run it
blender -b --factory-startup --python tools\blender\landmarks.py -- marina_bay_sands
# Music, voices and effects
py tools\audio\render.py
```

[ART.md](ART.md) is the guide the models follow: scale, colours, materials and naming.

## Bring it all into Unreal

```powershell
py tools\gather.py                                   # small data files the game reads
py tools\stage_rooms.py                              # furniture and people in the 33 rooms
py tools\unreal\glb2llm.py --out ..\_ll-cache\kit    # Blender models to simple mesh files

tools\unreal\import.ps1 -Arguments "-Textures=$pwd\Art\textures"
tools\unreal\headless.ps1 -Python tools\unreal\materials.py
tools\unreal\import.ps1 -Arguments "-City=$pwd\..\_ll-cache\osm\city"
tools\unreal\import.ps1 -Arguments "-Kit=$pwd\..\_ll-cache\kit"
tools\unreal\import.ps1 -Python tools\unreal\people.py
tools\unreal\import.ps1 -Python tools\unreal\audio.py
tools\unreal\import.ps1 -Python tools\unreal\level.py
```

The first run compiles thousands of shaders and can take an hour. After that they're cached.

## Test it

A robot can play the whole game through the same commands a person uses, taking pictures as it goes:

```powershell
tools\unreal\play.ps1 -Robot 'preschool' -Out shots          # one stop, choosing well
tools\unreal\play.ps1 -Robot 'primary,bad' -Out shots        # one stop, choosing badly
tools\unreal\play.ps1 -Robot 'ite,drive' -Out shots          # drive there first
tools\unreal\play.ps1 -Robot 'panels,explore' -Out shots     # menus and exploring
tools\unreal\play.ps1 -Robot 'keys' -Out shots               # one stop with real key presses
tools\unreal\play.ps1 -Shots my-cameras.json -Out shots      # pictures from cameras you list
py tools\simulate.py                                         # the learning simulation on its own
py tools\osm\drive_routes.py                                 # drives all ten routes without the game, and names any building in the way
```

On a PC with little memory to spare, add `-More '-LLReach=4000'` to bring in only the city within 4 km.

## Package it

```powershell
tools\unreal\package.ps1            # makes ..\_ll-package\Windows\LifelongLoop.exe
```

The first time takes about an hour. After that only what changed is done again, and `-SkipCook` skips the content when you've only changed code. `py tools\release.py --help` turns the result into zips for a release.

## The browser version

It lives in `web`, uses [three.js](https://threejs.org), and reads the same story, choices, guide and rooms from `Content/Data`. You need [Node.js](https://nodejs.org) 22 or later. It doesn't need Unreal.

```powershell
cd web
npm install

# Shrink what the steps above made. The results go in web\public\a, which isn't in the repository.
npm run assets                      # models and passengers (from Art) and sound (from Art\audio, after render.py)
py ..\tools\osm\fetch_rail.py       # today's MRT and LRT lines, stations and exits, into ..\_ll-cache\osm
py tools\rail.py                    # lays the railway: heights, tunnels, platforms and timetables
py tools\air.py                     # the airport: runways, taxiways, paint, lights, stands, and a way in and out for 18 flights
py tools\map.py                     # the island as 951 squares, 1 km each (from ..\_ll-cache\osm and Content\World)
node tools\flights.mjs              # a timetable in which no two planes ever meet
py tools\bike.py                    # finds the cycling paths and lays the eleven rides by bike
py tools\pictures.py                # textures, fonts and icons

npm run dev                         # play it at http://localhost:5731
npm run cover                       # the loading picture, share card and icons (needs the dev server and Edge)
npm run build                       # the finished site, in web\dist
npm run preview                     # play the finished site at http://localhost:5732/lifelong-loop/
node tools\publish.mjs              # build it and put it on GitHub Pages
```

Just want to change the code or the words? The finished `a` folder is on the `gh-pages` branch. Copy it to `web\public\a` and skip the shrinking.

When a new station or line opens, run `fetch_rail.py` and `rail.py` again, then `py tools\map.py --rail`, which only redraws the squares the railway crosses. `py tools\rail.py --plot <folder>` draws the height of every line. The ten story rides are at the end of `rail.py`, and what people say on them is in `web\src\mrt.json`.

The rides by bike start with `RIDES` in `bike.py`. `py tools\bike.py --plot <folder>` draws each one from above, and `--only jc` tries just one without saving it. What people say on the way is in `web\src\bike.json`, and the facts about each path are in `web\src\bike-facts.json`, each with the sentence it rests on. `ramps.py`, which `map.py` and `bike.py` both use, brings a road down where a path crosses it and lifts a bridge where a path goes under it. Run it by itself to see how many places that changes. If you change it, run `map.py` and then `bike.py`.

The stop for students from overseas isn't in `Content/Data`, because only this version has it. Everything said there is in `web\src\overseas.json`: the flight in, the arrivals hall, and a stage with four scenes in the same form as the other ten. The studies behind those scenes, with their limits, are in `docs\research\overseas.json`. The planes and the airport's own models come from `tools\blender\kit_planes.py` and `kit_airport.py`, which also write the measurements in `web\src\planes.json` and `arrivals.json`. Run `node tools\flights.mjs` again whenever `planes.json`, `web\src\flights.js` or `air.py` changes. `py tools\air.py --plot <folder>` draws the airport from above, and `py tools\map.py --rides` lays only the rides by bus again.

A robot tests this version too. It needs Microsoft Edge, and the dev server running:

```powershell
node tools\robot.mjs shots tour                          # a picture of every screen
node tools\robot.mjs shots stops                         # every stop, room and the ending
node tools\robot.mjs shots play                          # the whole journey with the keyboard
node tools\robot.mjs shots touch --size=390x844 --dpr=2  # the first stop with fingers
node tools\robot.mjs shots mrt                           # every story ride by train, and two free ones
node tools\robot.mjs shots bike                          # every story ride by bike, and some free ones
node tools\robot.mjs shots air                           # from overseas, start to finish, and flying in Explore
node tools\robot.mjs shots paths --q=0 --size=640x360    # the start of all 120 named cycling paths (25 minutes)
node tools\robot.mjs shots speed --smooth                # how long frames take
node tools\robust.mjs                                    # sound, saving, dropped connections, no 3D (needs the preview server)
node tools\slow.mjs                                      # how long a first visit takes on slow connections (the same)
node tools\gpu.mjs                                       # where the graphics card's time goes
node tools\live.mjs                                      # the game on the web, as a visitor meets it
node tools\check.mjs; node tools\check-sim.mjs           # the map squares, and that both versions give the same stars
```

## Keep the facts up to date

Fees, dates and rules change, so the family guide and the lists of schools are checked once a day:

```powershell
py tools\fresh.py check                 # visits every official page the guide quotes, and writes a report of what needs a look
py tools\fresh.py places                # puts today's lists of preschools and schools on the map
py tools\fresh.py save                  # writes the guide with today's date on it
py tools\fresh.py ship                  # sends only those files to the site, checks the live game, and commits them
```

A fact counts as checked when its page still has the exact sentence we rest on, and every figure in our words. The facts are in `docs\research\pathways.json`. `docs\research\dates.json` says when each one runs out, or is due for another look. Once a fact is past its last day, the game says so by itself. A fact marked `"new": "2026-12-28"` gets a tag for two weeks. If the live game isn't right with the new files, `ship` puts the old ones back.

`places` needs `world.pkl` and `preschools.geojson` from the map steps, and `ship` needs GitHub's command line tool, `gh`. The check also says when the Land Transport Authority lists a station the game's MRT doesn't have, when it changes a cycling rule the game teaches, when a page behind one of the cycling facts no longer says so, and when the Immigration & Checkpoints Authority changes what the arrivals hall teaches. Streets, buildings, railways and the Windows version only change when you make them again.

## Make the promo video again

The promo is filmed from the game itself, frame by frame, so it can be made again whenever the game changes. It needs Microsoft Edge and the dev server running, and takes about 10 minutes for each shape:

```powershell
py tools\audio\promo.py                       # the music and effects
cd web
node tools\film.mjs shoot wide --draft        # a few small stills of each scene, to check a change quickly
node tools\film.mjs shoot wide                # the footage. Name scenes to film only those: shoot wide city grow
node tools\film.mjs words wide                # the captions
node tools\film.mjs cut wide                  # joins them into ..\..\_ll-cache\film\wide\lifelong-loop-wide.mp4
node tools\film.mjs cover wide                # the picture people see before they press play
```

Use `tall` instead of `wide` for the vertical one. What happens in each scene, and every word, is in `web\tools\film-script.mjs`. It's cut to the beat, so if you change how long a scene is, change `tools\audio\promo.py` to match.

## If something goes wrong

- **Unreal says a module is missing or out of date:** run `tools\unreal\compile.ps1` with the editor closed.
- **It runs out of memory:** `tools\slot.py` makes heavy programs take turns. Lower the shader workers with `$env:LL_SHADER_JOBS = 3`.
- **Everything is pink or grey:** the materials step hasn't run yet.
