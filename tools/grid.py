#!/usr/bin/env python3
"""Fetch the pressure and rain forecast grid around the Maldives once, so every visitor shares one copy."""
import json, sys, time, urllib.request

STEP = 0.5
lats = [round(-1 + i * STEP, 2) for i in range(int(8.5 / STEP) + 1)]     # -1 .. 7.5
lons = [round(67 + i * STEP, 2) for i in range(int(12 / STEP) + 1)]      # 67 .. 79
pairs = [(a, o) for a in lats for o in lons]
pts = []
for i in range(0, len(pairs), 100):
    chunk = pairs[i:i + 100]
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(str(a) for a, _ in chunk) +
           "&longitude=" + ",".join(str(o) for _, o in chunk) +
           "&hourly=pressure_msl,precipitation&forecast_days=3&timezone=Indian%2FMaldives")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.load(r)
            break
        except Exception as e:  # brief retry, then give up so the old file is kept
            if attempt == 2: raise
            time.sleep(20)
    pts += data if isinstance(data, list) else [data]
    time.sleep(1)
times = pts[0]["hourly"]["time"]
out = {
    "at": int(time.time() * 1000), "time0": times[0], "hours": len(times),
    "lat0": lats[0], "lon0": lons[0], "step": STEP, "rows": len(lats), "cols": len(lons),
    "p": [[None if x["hourly"]["pressure_msl"][h] is None else round(x["hourly"]["pressure_msl"][h] * 10) for x in pts] for h in range(len(times))],
    "r": [[round((x["hourly"]["precipitation"][h] or 0) * 10) for x in pts] for h in range(len(times))],
}
assert len(pts) == len(pairs)
json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
print("grid", len(pts), "points", len(times), "hours")
