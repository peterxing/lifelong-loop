# Credits and licences

The code, models, textures, music, sounds and writing in this repository were made for it and are under the [MIT licence](../LICENSE). Everything below belongs to someone else and keeps its own terms.

## Map and data

| What | From | Terms |
|---|---|---|
| Streets, buildings, land use, bus stops, stations, traffic lights | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Singapore extract from BBBike | [Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The map files in `Content/World` are made from it, so they are under the same licence: credit OpenStreetMap, and share changes to the data alike |
| MRT and LRT lines: tracks, tunnels, viaducts, platforms and their letters | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), fetched on 28 December 2026 through the Overpass API | Open Database Licence 1.0, and so are `rail.json` and `rail.z`, which are made from it |
| Cycling paths and shared paths, and their names | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), from the same extract as the streets | Open Database Licence 1.0, and so are `bike.json` and `cycle.z`, which are made from it |
| Runways, taxiways, aprons, stands and gates | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), from the same extract as the streets | Open Database Licence 1.0, and so are `air.json` and `air.z`, which are made from it |
| Station exits | [LTA MRT Station Exit](https://data.gov.sg/datasets/d_b39d3a0871985372d7e1637193335da5/view), Land Transport Authority, data.gov.sg, accessed on 28 December 2026 | Open Data Licence |
| Station codes and Chinese names | Train Station Codes and Chinese Names, Land Transport Authority, [LTA DataMall](https://datamall.lta.gov.sg/content/datamall/en/static-data.html), accessed on 28 December 2026 | Open Data Licence |
| Tamil names of stations | [Wikidata](https://www.wikidata.org) | CC0 |
| Height of the land | [Mapzen terrain tiles](https://registry.opendata.aws/terrain-tiles/) on AWS, made from SRTM and other public sources | See the [attribution list](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) |
| HDB block heights and ages | [HDB Property Information](https://data.gov.sg/datasets/d_17f5382f26140b1fdae0ba2ef6239d2f/view), data.gov.sg | [Open Data Licence](https://data.gov.sg/open-data-licence) |
| Schools | [General Information of Schools](https://data.gov.sg/datasets/d_688b934f82c1059ed0a6993d2a829089/view), Ministry of Education, data.gov.sg | Open Data Licence |
| Preschools | [Listing of Centres](https://data.gov.sg/datasets/d_696c994c50745b079b3684f0e90ffc53/view), ECDA, data.gov.sg. Placed on the map by address; for about one in eight, by ECDA's older [Pre-Schools Location](https://data.gov.sg/datasets/d_61eefab99958fd70e6aab17320a71f1c/view) | Open Data Licence |

The map was downloaded on 27 December 2026. The browser version fetches the lists of schools and preschools again every day. The map has gaps and mistakes, as all maps do. Many building heights are estimates. Where the map has one outline for a building with a road through it, or only a tower's upper floors, the scripts open a gap or add the floors below. A few preschools sit a door or two from their real address, and eight couldn't be placed. Three stations have no Tamil name in Wikidata: Cashew, King Albert Park and Shenton Way. The railway's heights, depths, speeds and timetable are estimates. Near bridges, the browser version moves some road heights a little so that people on paths can cross or go under. Where the game says you may ride, and how fast, follows the map's tags and the Land Transport Authority's [rules](https://www.lta.gov.sg/content/ltagov/en/getting_around/active_mobility/rules_and_public_education/rules_and_code_of_conduct.html) as they were on 29 December 2026. The signs on the path are what count.

## Fonts

| Font | By | Terms |
|---|---|---|
| Lexend | The Lexend Project Authors | [SIL Open Font Licence 1.1](https://openfontlicense.org/) |
| Young Serif | The Young Serif Project Authors | SIL Open Font Licence 1.1 |
| Material Icons Round | Google | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |

## Tools

- **Unreal Engine 5.9.** Lifelong Loop uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere. Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved. The downloadable game includes Unreal Engine code, under [Epic's licence](https://www.unrealengine.com/eula); players use it under the [player licence](PLAYER-LICENCE.txt). No engine source is in this repository.
- **Blender 5.3** for every model and animation, driven by the scripts in `tools/blender`.
- **Python**, with NumPy, SciPy, Shapely, Pillow, pyosmium, pyproj and mapbox-earcut.

## In the browser version

It contains no Unreal Engine code. These libraries are inside it, and their notices are in [licences.txt](https://peterxing.github.io/lifelong-loop/licences.txt) beside the game:

| Library | By | Terms |
|---|---|---|
| [three.js](https://threejs.org) | three.js authors | MIT |
| [meshoptimizer](https://github.com/zeux/meshoptimizer) | Arseny Kapoulkine | MIT |
| [fflate](https://github.com/101arrowz/fflate) | Arjun Barrett | MIT |
| [earcut](https://github.com/mapbox/earcut) | Mapbox | ISC |

Its map squares, on the `gh-pages` branch in `a/map`, are made from OpenStreetMap too, so they are also under the Open Database Licence.

## Ideas

- [Bus Driver SG](https://busdriver.sg/) by zeyu2001 inspired driving a bus on real Singapore streets, the yellow box, the doors and the chatty passengers. No code or art was copied from it.
- [Singapore's MRT in 3D](https://sg-mrt-3d.vercel.app/) by [Satvik Sinha](https://github.com/satviksinha/sg-mrt) inspired seeing the whole network in 3D and riding it. No code or art was copied from it.
- [Ride Around Singapore](https://singaride.com/) by Rajiv Cheriyan inspired cycling through the real city, looking over the handlebars. No code, map data or art was copied from it.
- [Tiny Changi](https://www.tinychangi.com/) by Shaowen inspired a whole small airport with its planes coming and going, and seats by the window. No code or art was copied from it.
- [Humanoit](https://github.com/azakhary/humanoit) by azakhary was the suggested source for characters. Its code is MIT, but its people are built on Epic's MetaHuman files, which can't be republished in a public repository. The people here were modelled from scratch instead.

## People and places

Every person and story in the game is made up. Real places appear because they are on the map. No school, campus, company or agency took part in this project or endorses it. That includes the Land Transport Authority, NParks, SMRT, SBS Transit, Changi Airport and the Immigration & Checkpoints Authority: the trains, stations, bikes, planes and signs are the game's own designs, and carry none of their logos. The airlines and their flights are made up too. The cities they fly to are real, and so is how far away they are.

The onboarding guide quotes public information from official websites. In the browser version it's checked every day, and the guide shows the date. Each fact links to its source. Dates, fees and rules change, so follow the link before you decide anything.
