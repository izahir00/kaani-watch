#!/usr/bin/env python3
"""Read the official storm track: the JTWC warning (forecast positions, winds, gale radius) and IMD's past positions via WMO."""
import calendar, json, re, sys, time, urllib.request

NAME = "KAANI"
UA = {"User-Agent": "Mozilla/5.0 (compatible; kaani-watch storm page)"}
RSS = "https://www.metoc.navy.mil/jtwc/rss/jtwc.rss"
WMO = "https://severeweather.wmo.int/json/"
NM = 1.852

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45).read().decode("utf-8", "replace")

def coord(tok):  # "028N" -> 2.8, "0791E" -> 79.1
    v = int(tok[:-1]) / 10
    return -v if tok[-1] in "SW" else v

def ms(y, m, d, h):
    return calendar.timegm((y, m, d, h, 0, 0)) * 1000

def jtwc():
    rss = get(RSS)
    block = next((b for b in rss.split("<item>") if "(%s)" % NAME in b.upper()), None)
    if not block: raise RuntimeError("storm not in JTWC feed")
    url = re.search(r"https://www\.metoc\.navy\.mil/[^\"<>\s]+\.tcw", block).group(0)
    raw = get(url)
    lines = [l.strip() for l in raw.splitlines()]
    head = next(l for l in lines if re.match(r"^\d{10}\s+\w+\s+%s\b" % NAME, l, re.I))
    f = head.split()
    base = ms(int(f[0][:4]), int(f[0][4:6]), int(f[0][6:8]), int(f[0][8:10]))
    points, radii = [], []
    for l in lines:
        m = re.match(r"^T(\d{3})\s+(\d{3}[NS])\s+(\d{4}[EW])\s+(\d{3})(.*)$", l)
        if m:
            t = base + int(m.group(1)) * 3600000
            points.append({"ms": t, "lat": coord(m.group(2)), "lon": coord(m.group(3)), "windKt": int(m.group(4)), "kind": "current" if m.group(1) == "000" else "forecast"})
            r = re.search(r"R0?34\s+(\d{3})\s+NE QD\s+(\d{3})\s+SE QD\s+(\d{3})\s+SW QD\s+(\d{3})\s+NW QD", m.group(5))
            if r:
                q = [int(x) * NM for x in r.groups()]
                if sum(q) > 0: radii.append({"ms": t, "ne": round(q[0]), "se": round(q[1]), "sw": round(q[2]), "nw": round(q[3])})
            continue
        m = re.match(r"^\d{4}(\d{2})(\d{2})(\d{2})(\d{2})\s+(\d+)([NS])\s+(\d+)([EW])\s+(\d+)$", l)   # earlier positions
        if m:
            t = ms(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))
            lat = int(m.group(5)) / 10 * (-1 if m.group(6) == "S" else 1); lon = int(m.group(7)) / 10 * (-1 if m.group(8) == "W" else 1)
            if t < base: points.append({"ms": t, "lat": lat, "lon": lon, "windKt": int(m.group(9)), "kind": "past"})
    if not any(p["kind"] == "forecast" for p in points): raise RuntimeError("no forecast points parsed")
    return {"source": "JTWC warning %d" % int(f[3]), "issued": base, "url": url.replace(".tcw", "web.txt"), "points": points, "radii": radii, "raw": raw[:2500]}

def imd_past():
    idx = json.loads(get(WMO + "tc_inforce.json"))
    fields = idx["fields"]; n, s = fields.index("name"), fields.index("sysid")
    row = next(r for r in idx["inforce"] if (r[n] or "").upper() == NAME)
    out = []
    for fx in json.loads(get(WMO + "tc_%s.json" % row[s]))["track"]:
        d = fx["analysis_time"].replace("T", " ")
        y, mo, dd = map(int, d[:10].split("-")); hh = int(d[11:13])
        w = fx.get("max_wind_speed")
        out.append({"ms": ms(y, mo, dd, hh), "lat": float(fx["lat"]), "lon": float(fx["lng"]), "windKt": float(w) if w not in (None, "") else None, "kind": "past"})
    return out

old = {}
if len(sys.argv) > 2:
    try: old = json.load(open(sys.argv[2]))
    except Exception: old = {}
res = {"at": int(time.time() * 1000), "name": "Kaani", "notes": []}
try:
    res.update(jtwc())
except Exception as e:
    res["notes"].append("JTWC: %s" % e)
    for k in ("source", "issued", "url", "points", "radii"):
        if k in old: res[k] = old[k]
if res.get("points"):
    start = min(p["ms"] for p in res["points"] if p["kind"] != "past")
    past = {p["ms"]: p for p in old.get("points", []) if p["ms"] < start}
    past.update({p["ms"]: dict(p, kind="past") for p in res["points"] if p["ms"] < start})
    try:
        for p in imd_past():
            if p["ms"] < start: past.setdefault(p["ms"], p)
    except Exception as e:
        res["notes"].append("IMD: %s" % e)
    for p in past.values(): p["kind"] = "past"
    res["points"] = sorted(list(past.values()) + [p for p in res["points"] if p["ms"] >= start], key=lambda p: p["ms"])
json.dump(res, open(sys.argv[1], "w"), separators=(",", ":"))
print("storm", res.get("source"), len(res.get("points", [])), "points", res["notes"])
