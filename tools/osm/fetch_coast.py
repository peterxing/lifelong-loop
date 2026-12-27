"""Fetch the few shoreline pieces the city extract cuts off at its eastern edge."""
import json
import sys
import time
import urllib.parse
import urllib.request

QUERY = '[out:json][timeout:60];way["natural"="coastline"](1.29,103.97,1.46,104.12);out geom;'
SERVERS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]

for attempt in range(6):
    url = SERVERS[attempt % len(SERVERS)]
    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": QUERY}).encode(), headers={"User-Agent": "lifelong-loop-build/1.0 (github.com/peterxing)"})
        d = json.loads(urllib.request.urlopen(req, timeout=90).read())
        ways = [{"id": w["id"], "pts": [(p["lon"], p["lat"]) for p in w["geometry"]]} for w in d["elements"] if w["type"] == "way"]
        json.dump(ways, open(sys.argv[1], "w"))
        print(url, len(ways), "ways,", sum(len(w["pts"]) for w in ways), "points")
        break
    except Exception as e:
        print(url, "failed:", str(e)[:120])
        time.sleep(8)
else:
    sys.exit("No Overpass server answered.")
