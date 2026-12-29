#!/usr/bin/env python3
"""Fetches Singapore's railway as it is today: every line's route, tracks, stops, stations and exits.

    py tools\\osm\\fetch_rail.py [--out ..\\_ll-cache\\osm]

rail.json            from OpenStreetMap (c) OpenStreetMap contributors, Open Database Licence. The big map file is refreshed less
                     often than new stations open, so the railway is asked for on its own (about 2 MB).
exits.geojson        LTA MRT Station Exit, Land Transport Authority, Singapore Open Data Licence
station-names.json   the stations' names in Chinese, from LTA's Train Station Codes and Chinese Names, and in Tamil, from Wikidata (CC0)
"""
import argparse
import io
import json
import re
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UA = {"User-Agent": "lifelong-loop/1.0 (https://github.com/peterxing/lifelong-loop)"}
SERVERS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter")
BOX = "1.15,103.55,1.50,104.15"
QUERY = f"""[out:json][timeout:180];
relation["type"="route"]["route"~"^(subway|light_rail|monorail)$"]({BOX})->.r;
.r out body;
way(r.r); out body geom;
node(r.r); out body;
node["railway"~"^(station|halt|stop|subway_entrance)$"]({BOX}); out body;
way["railway"~"^(station|platform)$"]({BOX}); out body geom;
relation["public_transport"="stop_area"]["name"]({BOX}); out body;
"""
EXITS = "d_b39d3a0871985372d7e1637193335da5"
CHINESE = "https://datamall.lta.gov.sg/content/dam/datamall/datasets/Geospatial/Train%20Station%20Codes%20and%20Chinese%20Names.zip"
TAMIL = """SELECT DISTINCT ?en ?ta WHERE {
  ?s wdt:P17 wd:Q334 ; wdt:P31/wdt:P279* wd:Q55488 ; rdfs:label ?en, ?ta FILTER(LANG(?en) = "en" && LANG(?ta) = "ta") }"""


def get(url, data=None, wait=240, **more):
    return urllib.request.urlopen(urllib.request.Request(url, data, {**UA, **more}), timeout=wait).read()


def tracks(out):
    body = urllib.parse.urlencode({"data": QUERY}).encode()
    for k in range(6):
        url = SERVERS[k % len(SERVERS)]
        try:
            d = json.loads(get(url, body))
            if len(d["elements"]) > 1000:
                break
            print("only", len(d["elements"]), "things from", url, d.get("remark", ""))
        except Exception as e:  # noqa: BLE001 - try the next server
            print(url, e)
        time.sleep(8 * (k + 1))
    else:
        raise SystemExit("OpenStreetMap's servers didn't answer.")
    out.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    kinds = {}
    for e in d["elements"]:
        kinds[e["type"]] = kinds.get(e["type"], 0) + 1
    print(out, d["osm3s"]["timestamp_osm_base"], kinds)


def exits(out):
    for k in range(8):
        r = json.loads(get(f"https://api-open.data.gov.sg/v1/public/api/datasets/{EXITS}/poll-download", wait=60))
        if r.get("data", {}).get("url"):
            break
        time.sleep(5)
    raw = get(r["data"]["url"], wait=90)
    out.write_bytes(raw)
    print(out, len(json.loads(raw)["features"]), "exits")


def names(out):
    import xlrd  # LTA's list is in the old Excel format
    pack = zipfile.ZipFile(io.BytesIO(get(CHINESE, wait=90)))
    sheet = xlrd.open_workbook(file_contents=pack.read(pack.namelist()[0])).sheet_by_index(0)
    zh = {str(sheet.cell_value(r, 0)).strip(): re.sub(r"\s+|站\s*$", "", str(sheet.cell_value(r, 2))) for r in range(1, sheet.nrows)}
    rows = json.loads(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(TAMIL), wait=120, Accept="application/sparql-results+json"))["results"]["bindings"]
    ta = {b["en"]["value"]: b["ta"]["value"] for b in rows}
    out.write_text(json.dumps(dict(zh=zh, ta=ta), ensure_ascii=False, indent=0), encoding="utf8")
    print(out, len(zh), "in Chinese,", len(ta), "in Tamil")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT.parent / "_ll-cache" / "osm")
    a = ap.parse_args()
    tracks(a.out / "rail.json")
    exits(a.out / "exits.geojson")
    names(a.out / "station-names.json")


if __name__ == "__main__":
    main()
