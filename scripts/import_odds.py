import os, json, gzip, urllib.request
from datetime import datetime, timezone
from pathlib import Path

url = "https://api.pulsescore.net/api/betclic/basketball/leagues/NBA/events?limit=30"
req = urllib.request.Request(url, headers={"X-Secret": os.environ["PULSESCORE_API_KEY"], "Accept-Encoding": "gzip"})
with urllib.request.urlopen(req, timeout=40) as response:
    raw = response.read()
    if response.headers.get("Content-Encoding") == "gzip":
        raw = gzip.decompress(raw)
    data = json.loads(raw)

events = []
def walk(value):
    if isinstance(value, dict):
        if isinstance(value.get("markets"), list) and ("home" in value or "eventId" in value):
            events.append(value)
            return
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)
walk(data)
if not events:
    raise SystemExit("No recognized events; previous snapshot preserved")
output = []
for event in events:
    item = {k: event[k] for k in ("eventId", "home", "away", "startTime") if k in event}
    item["markets"] = []
    for market in event["markets"]:
        selections = [s for s in market.get("selections", []) if s.get("isActive") is True and s.get("suspended") is False]
        if selections:
            item["markets"].append({**market, "selections": selections})
    output.append(item)
count = sum(len(m["selections"]) for e in output for m in e["markets"])
if not count:
    raise SystemExit("No active selections; previous snapshot preserved")
snapshot = {"schema_version": 1, "source": "PulseScore", "bookmaker": "Betclic", "updated_at": datetime.now(timezone.utc).isoformat(), "status": "imported", "event_count": len(output), "selection_count": count, "events": output}
path = Path("data/odds.json")
tmp = path.with_suffix(".tmp")
tmp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
tmp.replace(path)
print(f"Imported {len(output)} events and {count} active selections")
