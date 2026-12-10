#!/usr/bin/env python3
"""Read the Maldives Meteorological Service's public alert feed (CAP) and save the alerts in force."""
import calendar, datetime as dt, json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET

RSS = "https://cap.meteorology.gov.mv/rss/alerts"
UA = {"User-Agent": "Mozilla/5.0 (compatible; kaani-watch storm page)"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45).read().decode("utf-8", "replace")

def strip(tag):
    return tag.split("}", 1)[-1]

def to_ms(s):
    if not s: return None
    try: return int(dt.datetime.fromisoformat(s.strip().replace("Z", "+00:00")).timestamp() * 1000)
    except Exception: return None

def parse(xml, url):
    root = ET.fromstring(xml)
    top = {strip(c.tag): (c.text or "").strip() for c in root}
    if top.get("status") != "Actual" or top.get("msgType") == "Cancel": return None
    infos = [i for i in root if strip(i.tag) == "info"]
    if not infos: return None
    def fields(i): return {strip(c.tag): (c.text or "").strip() for c in i}
    info = next((i for i in infos if fields(i).get("language", "").startswith("en")), infos[0])
    f = fields(info)
    sent = to_ms(top.get("sent")); expires = to_ms(f.get("expires")) or ((sent or 0) + 24 * 3600000)
    if expires < time.time() * 1000 - 12 * 3600000: return None      # keep just-ended alerts so the page can say when the last one ended
    headline = f.get("headline", "")
    m = re.search(r"\b(red|orange|yellow|white)\b", (headline + " " + f.get("event", "")).lower())
    areas = [ (c.text or "").strip() for a in info if strip(a.tag) == "area" for c in a if strip(c.tag) == "areaDesc" ]
    return {"id": top.get("identifier"), "level": m.group(1) if m else "white", "event": f.get("event", ""), "headline": headline,
            "description": re.sub(r"\s+", " ", f.get("description", "")).strip(), "area": ", ".join(a for a in areas if a),
            "issued": sent, "expires": expires, "link": f.get("web") if re.match(r"^https?://", f.get("web", "")) else url}

if __name__ == "__main__":
    rss = get(RSS)
    links = re.findall(r"<link>(https://cap\.meteorology\.gov\.mv/rss/alerts/\d+)</link>", rss)[:10]
    if not links and "<channel>" not in rss: raise SystemExit("alert feed unreadable")
    alerts, failed = [], 0
    for u in links:
        try:
            a = parse(get(u), u)
            if a: alerts.append(a)
        except Exception as e:
            failed += 1; print("skip", u, e)
    if links and failed == len(links): raise SystemExit("no alert could be read")
    seen = {}
    for a in alerts: seen.setdefault(a["id"], a)
    json.dump({"at": int(time.time() * 1000), "alerts": sorted(seen.values(), key=lambda a: -(a["issued"] or 0))}, open(sys.argv[1], "w"), separators=(",", ":"))
    print("alerts", len(seen), [a["headline"] for a in seen.values()])
