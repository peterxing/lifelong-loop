#!/usr/bin/env python3
"""Keeps the family guide, the help lines and the schools on the map up to date. Made to run once a day.

    py tools\\fresh.py check                 visit every official page the game quotes, and list what needs a look
    py tools\\fresh.py check --only pre-03   just these
    py tools\\fresh.py places                fetch today's lists of preschools and schools, and put them on the map
    py tools\\fresh.py confirm pre-10        "I read the page myself today, and our words are right"
    py tools\\fresh.py save                  write the game's copy, with today's date on it
    py tools\\fresh.py ship                  send it to the site, check the live game, and commit it

  docs/research/pathways.json   the facts: the words players see, the official page, and the exact sentence on it.
                                new: the day a fact started saying something new. The game tags it for two weeks
  docs/research/evidence.json   the help lines, and the studies behind the 33 moments
  docs/research/dates.json      until: the last day something is right as worded. review: when to look for something newer.
                                skip: figures in our words that the page writes another way
  ..\\_ll-cache\\fresh             what each page said last time, today's report, and the news already seen

"Checked" means the page still has that exact sentence, and every figure in our words is on it too.
"""
import argparse
import csv
import hashlib
import html
import io
import json
import os
import pickle
import re
import subprocess
import sys
import threading
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from gather import guide, slug

ROOT = Path(__file__).resolve().parents[1]
RESEARCH, CACHE = ROOT / "docs" / "research", ROOT.parent / "_ll-cache"
FRESH, PAGES, TODAY = CACHE / "fresh", CACHE / "fresh" / "pages", CACHE / "fresh" / "today"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36", "Accept-Language": "en-SG,en;q=0.9", "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8"}
# Where new announcements appear. The path is what a real article's address starts with.
NEWS = [("MOE", "https://www.moe.gov.sg/news", "/news/"), ("ECDA", "https://www.ecda.gov.sg/news/press-releases", "/news/"), ("ECDA", "https://www.ecda.gov.sg/news/announcements", "/news/"), ("SEAB", "https://www.seab.gov.sg/newsroom/", "/newsroom/"),
        ("SWDA", "https://www.swda.gov.sg/home/newsroom", "/home/newsroom/"), ("ITE", "https://www.ite.edu.sg/about-ite/newsroom/news-releases-and-speeches/", "/about-ite/newsroom/"), ("MSF", "https://www.msf.gov.sg/media-room", "/media-room/")]
SETS = {"centres": "d_696c994c50745b079b3684f0e90ffc53", "schools": "d_688b934f82c1059ed0a6993d2a829089"}
EXITS = "d_b39d3a0871985372d7e1637193335da5"  # LTA MRT Station Exit
# What the bike rides teach, in the Land Transport Authority's own words.
RULES = "https://www.lta.gov.sg/content/ltagov/en/getting_around/active_mobility/rules_and_public_education/rules_and_code_of_conduct.html"
TAUGHT = ["Always give way to pedestrians", "Gently alert others before overtaking", "Keep left on paths unless overtaking", "Stop and look out for traffic before riding across the road", "Wear a helmet when cycling on roads",
          "Look out for the QR code located near the parking area and scan it to end your trip"]
LIMITS = ["Cycling Path Typically red (or dark grey), marked with 'Cyclist' logo MAX SPEED: 25KM/H", "Shared Path Paths marked with 'Cyclist' and Pedestrian' logos MAX SPEED: 25KM/H", "Footpath Unmarked paths beside roads and within HDB estates MAX SPEED: 10KM/H"]
FOR = {"parent", "student", "teacher", "adult", "researcher", "alumni"}
MONTHS = "January February March April May June July August September October November December".split()

load = lambda p, other=None: json.loads(Path(p).read_text(encoding="utf8")) if Path(p).exists() else other


def store(p, value, indent=1):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=indent) + "\n", encoding="utf8", newline="\n")


# ------------------------------------------------------------------ comparing words and figures
def plain(s):
    s = unicodedata.normalize("NFKC", s).replace("\u200b", "").replace("\ufeff", "").replace("\u00ad", "")
    return re.sub(r"\s+", " ", s).strip()


def bare(s):
    """Only letters and digits, so that spacing, quotation marks and dashes can't hide a match."""
    return re.sub(r"(?<!\d)\.|\.(?!\d)|[^a-z0-9.]", "", plain(s).lower().replace(",", ""))


NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def figures(s):
    """The figures worth checking: money, ages, marks, dates and phone numbers, but not years or anything below ten."""
    s = re.sub(r"\b[Aa]s of \d+ \w+ 20\d\d|\b(?:in|of|out of)(?: every)? 100\b", " ", plain(s))  # our own date, and "45 in every 100" for 45%
    out = []
    for m in NUMBER.finditer(s.replace("S$", " ").replace("$", " ")):
        n = m.group(0).replace(",", "").rstrip(".")
        if not re.fullmatch(r"20[0-4]\d", n) and ("." in n or int(n) >= 10) and n not in out:
            out.append(n)
    return out


def has_figure(n, page):
    if n in page["numbers"]:
        return True
    if "." in n:  # 2.30pm may be written 2:30pm, and 4.50 may be 4.5
        return n.replace(".", ":") in page["text"] or n.rstrip("0").rstrip(".") in page["numbers"]
    return n + ".00" in page["numbers"] or n + ".0" in page["numbers"]


def numbers(text):
    flat = plain(text).replace("$", " ")
    return {m.group(0).replace(",", "").rstrip(".") for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", flat)}


def closest(text, quote):
    """The part of a page most like the words we were looking for."""
    words, want = text.split(), {bare(w) for w in quote.split()} - {""}
    n = max(14, len(quote.split()))
    if not words or not want:
        return ""
    best = max(range(0, max(1, len(words) - n + 1), max(1, n // 4)), key=lambda i: len(want & {bare(w) for w in words[i:i + n]}))
    return " ".join(words[max(0, best - 12):best + n + 24])


# ------------------------------------------------------------------ fetching pages
locks, last = defaultdict(threading.Lock), {}


def fetch(url, quotes=()):
    """One page as text. Pages on the same site are asked for one at a time, with a pause between."""
    host, why, t0 = urlparse(url).netloc, "", time.time()
    for attempt in range(3):
        with locks[host]:
            time.sleep(max(0, 0.45 - (time.time() - last.get(host, 0))))
            try:
                r = requests.get(url, headers=UA, timeout=45)
                last[host] = time.time()
            except requests.RequestException as e:
                last[host], why = time.time(), type(e).__name__
                r = None
        if r is not None:
            if r.ok:
                p = page(url, r.status_code, words(r.content, r.headers.get("content-type", ""), url))
                if any(bare(q) not in p["bare"] for q in quotes) and "html" in r.headers.get("content-type", "html"):
                    # Some answers sit in the page's code until someone presses a button.
                    code = html.unescape(html.unescape(r.text.replace("\\\\", "\\").replace("\\u003c", "<").replace("\\u003e", ">").replace("\\u0026", "&").replace('\\"', '"').replace("\\n", " ")))
                    code = re.sub(r"<[^>]{0,3000}>", " ", code)
                    if any(bare(q) in bare(code) and bare(q) not in p["bare"] for q in quotes):
                        p = page(url, r.status_code, code, how="its code", lines=p["lines"])
                return dict(p, took=time.time() - t0)
            why = str(r.status_code)
            if r.status_code in (404, 410):
                break
        time.sleep(1.5 * (attempt + 1))
    return dict(page(url, int(why) if why.isdigit() else 0, "", why), took=time.time() - t0)


def words(body, kind, url):
    if "pdf" in kind or body[:5] == b"%PDF-":
        import pymupdf
        with pymupdf.open(stream=body, filetype="pdf") as d:
            return "\n".join(p.get_text() for p in d)
    soup = BeautifulSoup(body, "lxml")
    for t in soup(["script", "style", "noscript", "svg", "template"]):
        t.decompose()
    return soup.get_text("\n", strip=True)


def page(url, status, text, why="", how="fetched", lines=None):
    return dict(url=url, status=status, text=plain(text), lines=lines or [q for q in (plain(x) for x in text.split("\n")) if q], bare=bare(text), numbers=numbers(text), why=why, how=how, took=0)


def browse(urls):
    """The same pages through a hidden browser, for the ones that need one."""
    if not urls:
        return {}
    try:
        r = subprocess.run(["node", "tools/page.mjs"], cwd=ROOT / "web", input=json.dumps(urls), capture_output=True, text=True, encoding="utf8", timeout=120 + 25 * len(urls))
        got = json.loads(r.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as e:
        print("  the hidden browser didn't answer:", type(e).__name__)
        return {}
    return {u: page(u, v["status"], v["text"], v.get("why", ""), "browser") for u, v in got.items()}


# ------------------------------------------------------------------ what the game says
def links(s):
    return [u.rstrip(".,;)") if u.count("(") < u.count(")") or u[-1] in ".,;" else u for u in re.findall(r"https?://[^\s\"'<>]+", s or "")]


def items(paths, proof):
    for s in paths["stages"]:
        for f in s["facts"]:
            yield dict(id=f["id"], kind="fact", stage=s["id"], title=f["title"], text=f["text"], quote=f.get("quote", ""), url=f["url"], also=links(f.get("note")))
        for c in s["checklist"]:
            yield dict(id=f"{s['id']}:{slug(c['text'])}", kind="list", stage=s["id"], title="Checklist", text=c["text"], quote="", url=c.get("url", ""), also=[])
        for i, c in enumerate(s["changes"]):
            yield dict(id=f"{s['id']}:{slug(c)}", kind="change", stage=s["id"], title="What's changing", text=c, quote="", url=(s.get("changesSources") or [""] * 9)[i], also=[])
    for h in proof["help_services"]:
        yield dict(id=f"help:{slug(h['name'])}", kind="help", stage="help", title=h["name"], text=h["contact"], quote="", url=h["url"], also=[u for u in links(h["contact"]) if u.rstrip("/") != h["url"].rstrip("/")])


def print_of(it):
    return hashlib.sha1("|".join((it["text"], it["quote"], it["url"])).encode("utf8")).hexdigest()[:12]


def last_date(s):
    """The latest date mentioned in some words, or None. A bare year counts as its last day."""
    out = []
    for m in re.finditer(r"(?:(\d{1,2}) )?(" + "|".join(MONTHS) + r")?,? ?(20[0-4]\d)", s):
        d, mon, y = m.groups()
        month = MONTHS.index(mon) + 1 if mon else 12
        end = (date(int(y) + (month == 12), month % 12 + 1, 1) - timedelta(days=1)).day
        out.append(date(int(y), month, min(int(d), end) if d and mon else end))
    return max(out).isoformat() if out else None


def judge(it, pages):
    """ok, or what's wrong with it, given the pages it rests on."""
    p = pages.get(it["url"]) or page(it["url"], 0, "", "no page given")
    if not p["text"]:
        return ("missing" if p["status"] in (404, 410) else "down"), p["why"], ""
    if it["quote"] and bare(it["quote"]) not in p["bare"]:
        parts = [q for q in re.split(r"\s*(?:\.\.\.|…)\s*", it["quote"]) if len(q) > 12]
        if not (len(parts) > 1 and all(bare(q) in p["bare"] for q in parts)):
            return "gone", "its sentence isn't on the page any more", closest(p["text"], it["quote"])
    if it["kind"] == "help":  # phone numbers, however they're spaced: "6493-6500 / 6501" is two
        digits = re.sub(r"\D", "", p["text"])
        lost = [n for n in re.findall(r"(?:Call|WhatsApp|CareText|Ambulance|Police|or|Central|East|West) ([\d][\d -]{2,})", it["text"]) if (d := re.sub(r"\D", "", n)) not in digits and not (len(d) == 8 and d[:4] in digits and re.search(r"/ ?" + d[4:], p["text"]))]
        return ("figures", "not on the page: " + ", ".join(lost), "") if lost else ("ok", "", "")
    if it["kind"] == "fact":
        whole = [p] + [pages[u] for u in it["also"] if u in pages and pages[u]["text"]]
        lost = [n for n in figures(it["text"]) if n not in it["skip"] and not any(has_figure(n, q) for q in whole)]
        if lost:
            return "figures", "not on the page: " + ", ".join(lost), ""
    return "ok", "", ""


# ------------------------------------------------------------------ check
def check(day, only=None, weekly=False):
    paths, proof, dates = load(RESEARCH / "pathways.json"), load(RESEARCH / "evidence.json"), load(RESEARCH / "dates.json", {})
    todo = [dict(it, skip=dates.get(it["id"], {}).get("skip", [])) for it in items(paths, proof)]
    if only:
        todo = [it for it in todo if it["id"] in only]
    pages_of = lambda it: [u for u in [it["url"], *(it["also"] if it["kind"] == "fact" else [])] if u.startswith("http")]
    want = {u: None for it in todo for u in pages_of(it)}
    quotes = {u: [it["quote"] for it in todo if it["url"] == u and it["quote"]] for u in want}
    t0 = time.time()
    with ThreadPoolExecutor(12) as pool:
        for p in pool.map(lambda u: fetch(u, quotes[u]), want):
            want[p["url"]] = p
    # Whatever didn't match gets a second look through a browser.
    again = list(dict.fromkeys(u for it in todo if judge(it, want)[0] in ("gone", "figures", "down") for u in pages_of(it) if not u.lower().split("?")[0].endswith(".pdf")))
    for u, p in browse(again).items():
        if p["text"]:
            want[u] = page(u, p["status"], want[u]["text"] + "\n" + p["text"], how="browser", lines=want[u]["lines"] or p["lines"])
    results = {} if not only else load(TODAY / "results.json", {})
    for it in todo:
        state, why, near = judge(it, want)
        results[it["id"]] = dict(state=state, why=why, near=near, print=print_of(it), day=day)
    # What's new on each page, compared with the last run that finished.
    changed = []
    TODAY.mkdir(parents=True, exist_ok=True)
    for u, p in want.items():
        if not p["text"]:
            continue
        name = hashlib.sha1(u.encode()).hexdigest()[:16] + ".txt"
        (TODAY / name).write_text(u + "\n" + "\n".join(p["lines"]), encoding="utf8", newline="\n")
        if (PAGES / name).exists():
            old = {bare(x) for x in (PAGES / name).read_text(encoding="utf8").split("\n")}
            new = [x for x in dict.fromkeys(p["lines"]) if re.search(r"\d", x) and 12 < len(x) < 600 and bare(x) not in old]
            if new:
                changed.append((u, new, [it["id"] for it in todo if it["url"] == u or u in it["also"]]))
    store(TODAY / "results.json", results)
    if only:
        for k in only:
            r = results.get(k)
            print(f"{k}: {r['state']} {r['why']}{chr(10) + '    nearest: ' + r['near'] if r['near'] else ''}" if r else f"{k}: no such id")
        return results
    dead = []
    if weekly:
        studies = list(dict.fromkeys([o["proof"]["url"] for o in [*load(ROOT / "Content/Data/opportunities.json"), *load(ROOT / "web" / "src" / "overseas.json", {}).get("scenes", [])]]))
        with ThreadPoolExecutor(8) as pool:
            dead = [p["url"] for p in pool.map(fetch, studies) if p["status"] in (404, 410)]
    fresh_news, first = news()
    report(day, todo, results, dates, changed, fresh_news, first, dead, want, time.time() - t0)
    slow = sorted(want.values(), key=lambda p: -p["took"])[:4]
    print("Slowest:", ", ".join(f"{urlparse(p['url']).netloc} {p['took']:.0f} s" for p in slow))
    return results


def news():
    """Headlines on the official news pages that weren't there last time."""
    seen, out, now = load(FRESH / "news-seen.json"), [], {}
    for who, url, path in NEWS:
        try:
            r = requests.get(url, headers=UA, timeout=45)
            soup = BeautifulSoup(r.content, "lxml")
        except requests.RequestException as e:
            print("  news page not reached:", url, type(e).__name__)
            continue
        for a in soup.find_all("a", href=True):
            u, t = urljoin(url, a["href"]).split("#")[0], plain(a.get_text(" ", strip=True))
            q = urlparse(u)
            if q.netloc.endswith("gov.sg") or q.netloc.endswith("edu.sg"):
                if path in q.path and len(q.path.rstrip("/")) > len(urlparse(url).path.rstrip("/")) + 6 and len(t) > 18 and u not in now:
                    now[u] = t[:220]
                    if seen is not None and u not in seen:
                        out.append((who, t[:220], u))
    for n in stations():
        u = f"https://data.gov.sg/datasets/{EXITS}/view#{slug(n)}"
        now[u] = n
        if seen is not None and u not in seen:
            out.append(("LTA", f"{n} is on LTA's list of station exits, and the game's MRT doesn't have it yet", u))
    for said, u in cycling():
        now[u] = said
        if seen is not None and u not in seen:
            out.append(("Bike", said, u))
    for said, u in arriving():
        now[u] = said
        if seen is not None and u not in seen:
            out.append(("Plane", said, u))
    store(TODAY / "news.json", now)
    return out, seen is None


def arriving():
    """What the arrivals hall teaches about immigration, and the official words behind it: whatever isn't on its page any more, with a link."""
    out = []
    for step in load(ROOT / "web" / "src" / "overseas.json", {}).get("arrivals", {}).get("steps", []):
        for r in step.get("fact", {}).get("rests", []):
            p = fetch(r["url"], [r["quote"]])
            if p["status"] in (404, 410) or (p["text"] and bare(r["quote"]) not in p["bare"]):
                out.append((f"The page behind the fact in the arrivals hall no longer says \"{r['quote']}\". The game says: \"{step['fact']['text']}\"", r["url"] + "#" + slug(r["quote"])[:60]))
    return out


def cycling():
    """What the bike rides teach, and the official words behind it: whatever isn't on its page any more, with a link."""
    out, page_, sheet = [], fetch(RULES), None
    if page_["text"]:
        out += [(f"LTA's rules no longer say \"{q}\", and the game's bike rides teach it", f"{RULES}#{slug(q)}") for q in TAUGHT if bare(q) not in page_["bare"]]
        try:  # the speed limits are on a sheet that gets a new name each time it's updated
            a = BeautifulSoup(requests.get(RULES, headers=UA, timeout=45).content, "lxml").find("a", href=re.compile(r"where_devices_are_allowed"))
            sheet = fetch(urljoin(RULES, a["href"])) if a else None
        except requests.RequestException:
            pass
        if sheet and sheet["text"]:
            out += [(f"LTA's sheet of speed limits no longer says \"{q}\", and the game's bike rides teach it", f"{RULES}#{slug(q)}") for q in LIMITS if bare(q) not in sheet["bare"]]
        else:
            print("  LTA's sheet of speed limits not reached")
    else:
        print("  LTA's rules for cyclists not reached:", page_["why"])
    known = load(ROOT / "web" / "src" / "bike-facts.json", {})
    facts = [*known.get("rides", {}).values(), *known.get("paths", {}).values(), *([known["connector"]] if known else [])]
    quotes = defaultdict(list)
    for f in facts:
        quotes[f["url"]].append(f["quote"])
    with ThreadPoolExecutor(8) as pool:
        pages = dict(zip(quotes, pool.map(lambda u: fetch(u, quotes[u]), quotes)))
    told = set()
    for f in facts:
        p = pages[f["url"]]
        if f["card"] not in told and (p["status"] in (404, 410) or (p["text"] and bare(f["quote"]) not in p["bare"])):
            told.add(f["card"])
            out.append((f"The page behind a bike ride's fact has changed. The game says: \"{f['card']}\"", f["url"] + "#" + slug(f["card"])[:60]))
    return out


def stations():
    """Stations LTA lists that the game's MRT doesn't have. OpenStreetMap shows new lines long before they open, so it can't tell."""
    have = load(ROOT / "web" / "public" / "a" / "map" / "rail.json")
    if not have:
        return []
    short = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"\b(mrt|lrt|station)\b", "", s.lower()))
    known = {short(x) for s in have["stations"] for x in (s["n"], *s["c"])} | {"marinasouth"}  # built, but not open
    try:
        for _ in range(6):
            d = requests.get(f"https://api-open.data.gov.sg/v1/public/api/datasets/{EXITS}/poll-download", headers=UA, timeout=45).json().get("data") or {}
            if d.get("url"):
                break
            time.sleep(5)
        names = {f["properties"]["STATION_NA"] for f in requests.get(d["url"], timeout=90).json()["features"]}
    except (requests.RequestException, KeyError, ValueError) as e:
        print("  LTA's list of stations not reached:", type(e).__name__)
        return []
    return sorted(n if re.match(r"[A-Z]{2}\d", n) else re.sub(r" (MRT|LRT) STATION$", "", n).title() for n in names if not {short(x) for x in n.split("/")} & known)


def due(it, dates, day):
    """past: it was only right until a day that's gone. review: time to look for something newer. soon: its last day is within a week."""
    d = dates.get(it["id"], {})
    if d.get("until"):
        if d["until"] < day:
            return "past", f"right only until {d['until']}"
        if d["until"] <= (date.fromisoformat(day) + timedelta(days=7)).isoformat():
            return "soon", f"right until {d['until']}"
    if d.get("review") and d["review"] <= day:
        return "review", f"its review date was {d['review']}"
    if not d and it["kind"] != "help" and (last_date(it["text"]) or "9") < day and re.search(r"\b[Ii]n 20\d\d\b|\(20\d\d\)|\b[Ii]n (?:academic year|AY) ?20\d\d", it["text"]):
        return "review", "it names a year that's over, and has no date in dates.json"
    return "", ""


def report(day, todo, results, dates, changed, fresh_news, first, dead, pages, took):
    """A short list on the screen, and everything needed to act on it in report.md."""
    out, rows = [f"# What needs a look, {day}", ""], defaultdict(list)
    for it in todo:
        r, (when, why) = results[it["id"]], due(it, dates, day)
        if r["state"] != "ok":
            rows["broken"].append((it, f"{r['state']}: {r['why']}"))
        if when:
            rows[when].append((it, why))

    def show(it, why):
        d, r = dates.get(it["id"], {}), results[it["id"]]
        out.extend([f"## {it['id']}  {it['title']}", f"- {why}" + ("" if why.startswith(r["state"]) else f". The page today: {r['state']} {r['why']}"), f"- our words: {it['text']}", *([f"- rests on: \"{it['quote']}\""] if it["quote"] else []), *([f"- nearest words on the page: {r['near']}"] if r["near"] else []), f"- page: {it['url']}",
                    *([f"- also: {' '.join(it['also'])}"] if it["also"] else []), *([f"- dates: {json.dumps(d)}"] if d else [])])
        # What the page already says about the time after.
        year = (date.fromisoformat(d["until"]) + timedelta(days=1)).year if d.get("until") else int(day[:4])
        new = [x for u in dict.fromkeys([it["url"], *it["also"]]) if pages.get(u) for x in pages[u]["lines"] if str(year) in x and len(x) > 24 and bare(x) not in bare(it["quote"])]
        out.extend([f"- its page mentions {year}: {x[:360]}" for x in list(dict.fromkeys(new))[:6]] + [""])

    for name, head in (("past", "1. Past their last day. The game marks these until they're reworded"), ("broken", "2. The page no longer backs our words"), ("soon", "3. Last day within a week. Reword now if the page already says what comes next"), ("review", "4. Time to look for something newer")):
        if rows[name]:
            out += [f"# {head}", ""]
            for it, why in rows[name]:
                show(it, why)
    if fresh_news:
        out += ["# 5. New announcements", ""] + [f"- [{who}] {t}  {u}" for who, t, u in fresh_news] + [""]
    if changed:
        out += ["# 6. New lines with figures or dates, on pages we use", ""]
        for u, new, ids in changed:
            out += [f"## {u}  ({', '.join(ids[:6])})"] + [f"- {x[:400]}" for x in new[:10]] + ([f"- and {len(new) - 10} more"] if len(new) > 10 else []) + [""]
    if dead:
        out += ["# 7. Studies whose page has gone", ""] + [f"- {u}" for u in dead] + [""]
    (FRESH / "report.md").write_text("\n".join(out) + "\n", encoding="utf8", newline="\n")
    count, how = Counter(r["state"] for r in results.values()), Counter(p["how"] for p in pages.values())
    print(f"{len(pages)} pages in {took:.0f} s ({how['its code']} read from their code, {how['browser']} with a browser). " + ", ".join(f"{n} {k}" for k, n in count.most_common()))
    print(f"PAST={len(rows['past'])} BROKEN={len(rows['broken'])} SOON={len(rows['soon'])} REVIEW={len(rows['review'])} NEWS={len(fresh_news)}{' (first run: noted, not listed)' if first else ''} CHANGED={len(changed)} DEAD_STUDIES={len(dead)}")
    for name in ("past", "broken", "soon", "review"):
        for it, why in rows[name]:
            print(f"  {name:<8}{it['id']:<44} {why}")
    print("Full report:", FRESH / "report.md")


def grab(url):
    """A download that tries four times."""
    for k in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=120)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if k == 3:
                sys.exit(f"STOP: {urlparse(url).netloc} isn't answering ({type(e).__name__}). The schools on the map stay as they were.")
            time.sleep(8 * (k + 1))


# ------------------------------------------------------------------ preschools and schools
def places(day, folder=None):
    """Today's official lists, placed on the map the same way as when it was made."""
    sys.path.insert(0, str(ROOT / "tools" / "osm"))
    import pyproj
    from export_world import centres, key, moe_schools
    TODAY.mkdir(parents=True, exist_ok=True)
    for name, code in SETS.items():
        f = TODAY / f"{name}.csv"
        if folder:
            f.write_bytes((Path(folder) / f"{name}.csv").read_bytes())
            continue
        for _ in range(12):
            d = grab(f"https://api-open.data.gov.sg/v1/public/api/datasets/{code}/poll-download").json().get("data", {})
            if d.get("url"):
                break
            time.sleep(5)
        else:
            sys.exit(f"STOP: data.gov.sg didn't give out the {name} list. The schools on the map stay as they were.")
        f.write_bytes(grab(d["url"]).content)
        rows = list(csv.DictReader(io.StringIO(f.read_text(encoding="utf-8-sig"))))
        need = {"centres": {"centre_name", "centre_code", "centre_address", "postal_code", "estimated_commencement_quarter"}, "schools": {"school_name", "mainlevel_code", "url_address", "dgp_code"}}[name]
        if len(rows) < {"centres": 1500, "schools": 300}[name] or not need <= set(rows[0]):
            sys.exit(f"STOP: the {name} list looks wrong: {len(rows)} rows, columns {list(rows[0])[:8] if rows else 'none'}")
    w = pickle.load(open(CACHE / "osm" / "tiles" / "world.pkl", "rb"))
    old = load(ROOT / "Content" / "World" / "places.json")
    schools = moe_schools(TODAY / "schools.csv", w)
    small = centres(TODAY / "centres.csv", CACHE / "osm" / "preschools.geojson", w["addresses"], {key(p["n"]): p for p in schools}, pyproj.Transformer.from_crs(4326, 3414, always_xy=True))
    new = [tidy(p) for p in schools + small] + [p for p in old if p["s"] != "preschool" and "t" not in p]
    name = lambda p: (p["s"], p["n"], p.get("t", ""))
    a, b = {name(p) for p in old}, {name(p) for p in new}
    gone, come = sorted(a - b), sorted(b - a)
    print(f"PLACES preschools {sum(p['s'] == 'preschool' for p in new)}, schools {len(schools)}, all {len(new)}; {len(come)} new or renamed, {len(gone)} gone")
    for mark, rows in (("+", come), ("-", gone)):
        for s, n, t in rows[:15]:
            print(f"  {mark} {n}, {t} ({s})")
    if len(gone) > 60 or len(new) < len(old) * 0.97:
        sys.exit("STOP: too many places have gone at once. Nothing was changed. Look at the lists before trying again.")
    if new != old:
        text = json.dumps(new, ensure_ascii=False, separators=(",", ":"))
        (ROOT / "Content" / "World" / "places.json").write_text(text, encoding="utf8", newline="\n")
        web = ROOT / "web" / "public" / "a" / "map"
        if web.exists():
            (web / "places.json").write_text(text, encoding="utf8", newline="\n")
    store(TODAY / "places.json", dict(day=day))


def tidy(p):
    p = dict(p, x=round(p["x"], 1), y=round(p["y"], 1))
    return {k: v for k, v in p.items() if v or k in ("x", "y")}


# ------------------------------------------------------------------ save
def problems(paths, proof, dates):
    """Mistakes that would show in the game."""
    out, seen = [], set()
    official = lambda u: re.search(r"(^|\.)(gov|edu)\.sg$", urlparse(u).netloc) or urlparse(u).netloc in ("www.myfirstskool.com", "pcfsparkletots.org.sg", "kidstart.sg", "aisingapore.org", "www.itealumni.org.sg", "www.sos.org.sg", "www.tinklefriend.sg", "www.mindline.sg", "www.touch.org.sg", "www.aic.sg", "www.nhghealth.com.sg", "olive.moe.edu.sg")
    for s in paths["stages"]:
        if not 8 <= len(s["facts"]) <= 16:
            out.append(f"{s['id']}: {len(s['facts'])} facts (keep it between 8 and 16)")
        for f in s["facts"]:
            i = f.get("id", "?")
            if i in seen:
                out.append(f"{i}: used twice")
            seen.add(i)
            for k in ("title", "text", "source", "url", "quote", "published", "for"):
                if not f.get(k):
                    out.append(f"{i}: no {k}")
            if len(f.get("text", "")) > 290 or len(f.get("title", "")) > 62:
                out.append(f"{i}: too long ({len(f['text'])} of 290 letters, title {len(f['title'])} of 62)")
            if not official(f.get("url", "")):
                out.append(f"{i}: {urlparse(f.get('url', '')).netloc} isn't an official site")
            if not re.fullmatch(r"unknown|20\d\d(-\d\d(-\d\d)?)?", f.get("published", "")):
                out.append(f"{i}: published should be 2026-12-28, 2026-12 or unknown")
            if not re.fullmatch(r"20\d\d-\d\d-\d\d", f.get("new", "2026-12-28")):
                out.append(f"{i}: new should be a day, like 2026-12-28")
            if not set(f.get("for", [])) <= FOR:
                out.append(f"{i}: for has something unknown: {f['for']}")
        if len(s["changes"]) != len(s.get("changesSources", [])):
            out.append(f"{s['id']}: changes and changesSources have different lengths")
    ids = [it["id"] for it in items(paths, proof)]
    known = set(ids)
    out += [f"{i}: two lines start with the same six words" for i in known if ids.count(i) > 1]
    for k, v in dates.items():
        if k not in known:
            out.append(f"dates.json: {k} doesn't exist (any more)")
        for f in ("until", "review"):
            if v.get(f) and not re.fullmatch(r"20\d\d-\d\d-\d\d", v[f]):
                out.append(f"dates.json: {k} {f} should look like 2026-12-31")
    return out


def save(day):
    paths, proof, dates = load(RESEARCH / "pathways.json"), load(RESEARCH / "evidence.json"), load(RESEARCH / "dates.json", {})
    wrong = problems(paths, proof, dates)
    if wrong:
        sys.exit("STOP: nothing was saved.\n  " + "\n  ".join(wrong))
    results = load(TODAY / "results.json", {})
    todo = list(items(paths, proof))
    if sum(r["day"] == day for r in results.values()) < len(todo) * 0.5:
        sys.exit("STOP: run the check first.")
    edited = [it["id"] for it in todo if results.get(it["id"], {}).get("print") != print_of(it) or results[it["id"]]["day"] != day]
    if edited:
        print("Changed since the check, so checking again:", ", ".join(edited))
        results = check(day, only=set(edited))
    ok = set(load(TODAY / "confirmed.json", {}).get(day, []))
    was, need = load(RESEARCH / "checked.json", {}), [it for it in todo if it["kind"] in ("fact", "help")]
    unsure = [it["id"] for it in need if results[it["id"]]["state"] != "ok" and it["id"] not in ok]
    if len(unsure) > len(need) * 0.2:
        sys.exit(f"STOP: {len(unsure)} of {len(need)} couldn't be checked today, so the date stays at {was.get('asOf')}. Is the internet connection all right?")
    before = lambda i: was.get("late", {}).get(i) or was.get("asOf") or paths["asOf"]
    fetched = load(TODAY / "places.json", {}).get("day")
    now = dict(asOf=day, places=fetched if fetched == day else was.get("places", paths["asOf"]), late={i: before(i) for i in unsure})
    store(RESEARCH / "checked.json", now)
    guide()
    # Only now does today become "last time".
    PAGES.mkdir(parents=True, exist_ok=True)
    for f in TODAY.glob("*.txt"):
        f.replace(PAGES / f.name)
    seen = load(FRESH / "news-seen.json", {})
    store(FRESH / "news-seen.json", {**seen, **{u: day for u in load(TODAY / "news.json", {}) if u not in seen}})
    left = [it["id"] for it in todo if dates.get(it["id"], {}).get("until", "9") < day]
    print(f"SAVED {day}: {len(need) - len(unsure)} of {len(need)} facts and help lines checked today" + (f"; still unsure: {', '.join(unsure)}" if unsure else "") + (f"; past their date and marked so in the game: {', '.join(left)}" if left else ""))


def ship():
    """Sends today's files to the site, checks the live game, and keeps them in the repository."""
    day, kept = load(RESEARCH / "checked.json")["asOf"], ["Content/Data/guide.json", "Content/World/places.json", *(f"docs/research/{n}.json" for n in ("pathways", "evidence", "dates", "checked"))]
    sent = subprocess.run(["node", "tools/publish.mjs", "--data"], cwd=ROOT / "web").returncode
    if sent == 1:
        sys.exit("STOP: the live game wasn't right with today's files. The old ones are back on the site, and nothing was committed.")
    git = lambda *a, **k: subprocess.run(["git", *a], cwd=ROOT, check=True, text=True, encoding="utf8", **k)
    git("add", "--", *kept)
    if git("diff", "--cached", "--name-only", "--", *kept, capture_output=True).stdout.strip():
        trailers = os.environ.get("LL_TRAILERS", "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>")
        git("commit", "--quiet", "-m", f"Facts and schools checked on {day}", "-m", trailers, "--", *kept)
    auth = os.environ.get("LL_GIT_AUTH")
    for k in range(4):
        try:
            git(*(["-c", "credential.helper=", "-c", f"credential.helper={auth}"] if auth else []), "push", "--quiet", "origin", "HEAD:main")
            break
        except subprocess.CalledProcessError:
            if k == 3:
                sys.exit("STOP: the site is up to date, but GitHub wouldn't take the commit. Try git push again later.")
            time.sleep(12 * (k + 1))
    print("SHIPPED", day, "and saved to GitHub." if sent == 0 else "and saved to GitHub, but the site hadn't shown it yet after 15 minutes. Run ship again later.")
    sys.exit(sent)


def main():
    sys.stdout.reconfigure(encoding="utf8", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["check", "places", "confirm", "save", "ship"])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--today", default=datetime.now().date().isoformat(), help="pretend it's another day")
    ap.add_argument("--weekly", action="store_true", help="also look at the studies' pages (done by itself on Mondays)")
    ap.add_argument("--from", dest="folder", help="places: use centres.csv and schools.csv from this folder")
    a = ap.parse_args()
    if a.what == "check":
        check(a.today, set(a.only or a.ids) or None, a.weekly or date.fromisoformat(a.today).weekday() == 0)
    elif a.what == "places":
        places(a.today, a.folder)
    elif a.what == "confirm":
        known = {it["id"] for it in items(load(RESEARCH / "pathways.json"), load(RESEARCH / "evidence.json"))}
        if not a.ids or not set(a.ids) <= known:
            sys.exit(f"no such id: {sorted(set(a.ids) - known)}")
        c = load(TODAY / "confirmed.json", {})
        store(TODAY / "confirmed.json", {a.today: sorted(set(c.get(a.today, [])) | set(a.ids))})
        print("noted:", ", ".join(a.ids))
    elif a.what == "ship":
        ship()
    else:
        save(a.today)


if __name__ == "__main__":
    main()
