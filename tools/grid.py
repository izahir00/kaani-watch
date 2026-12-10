#!/usr/bin/env python3
"""Fetch the pressure, rain and wind forecast grid around the Maldives once, so every visitor shares one copy."""
import datetime as dt, json, sys, time, urllib.request

STEP = 0.5
lats = [round(-1 + i * STEP, 2) for i in range(int(8.5 / STEP) + 1)]     # -1 .. 7.5
lons = [round(67 + i * STEP, 2) for i in range(int(12 / STEP) + 1)]      # 67 .. 79
pairs = [(a, o) for a in lats for o in lons]
VARS = ["pressure_msl", "precipitation", "wind_speed_10m", "wind_direction_10m"]
pts = []
for i in range(0, len(pairs), 100):
    chunk = pairs[i:i + 100]
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(str(a) for a, _ in chunk) +
           "&longitude=" + ",".join(str(o) for _, o in chunk) +
           "&hourly=" + ",".join(VARS) + "&forecast_days=3&timezone=Indian%2FMaldives")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.load(r)
            break
        except Exception:
            if attempt == 2: raise
            time.sleep(20)
    pts += data if isinstance(data, list) else [data]
    time.sleep(1)
assert len(pts) == len(pairs)
times = pts[0]["hourly"]["time"]
# Keep six hours back and about two days ahead: enough for the page, and a smaller file.
now_mvt = (dt.datetime.utcnow() + dt.timedelta(hours=5)).strftime("%Y-%m-%dT%H:00")
start = max(0, (times.index(now_mvt) if now_mvt in times else 0) - 6)
hours = range(start, min(len(times), start + 58))
col = lambda name, scale: [[None if x["hourly"][name][h] is None else round(x["hourly"][name][h] * scale) for x in pts] for h in hours]
out = {
    "at": int(time.time() * 1000), "time0": times[start], "hours": len(hours),
    "lat0": lats[0], "lon0": lons[0], "step": STEP, "rows": len(lats), "cols": len(lons),
    "p": col("pressure_msl", 10), "r": [[v or 0 for v in row] for row in col("precipitation", 10)],
    "ws": [[v or 0 for v in row] for row in col("wind_speed_10m", 1)], "wd": [[v or 0 for v in row] for row in col("wind_direction_10m", 1)],
}
json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
print("grid", len(pts), "points", len(hours), "hours from", times[start])
