import json
import time
from datetime import datetime, timedelta, date
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/history.json"
now = datetime.now(ZoneInfo("Europe/Paris"))
season = now.year + (now.month >= 10)
start = date(season - 1, 10, 1)
old = json.loads(OUT.read_text()) if OUT.exists() else {}
if old.get("season") != season:
    old = {}
games = {g["id"]: g for g in old.get("games", [])}
covered = set(old.get("covered_dates", []))
def fetch(day):
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={day:%Y%m%d}"
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "NBA-Analytics/0.4.0"}), timeout=30) as response:
                data = json.load(response)
            if not isinstance(data.get("events"), list):
                raise ValueError("Invalid events response")
            return data["events"]
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
def team(c):
    return {"id": c["team"]["id"], "name": c["team"]["displayName"], "score": int(c["score"]),
            "periods": [p.get("value") for p in c.get("linescores", [])]}
day = start
failed = []
while day <= now.date():
    key = day.isoformat()
    if key not in covered or day >= now.date() - timedelta(days=3):
        try:
            batch = {}
            for e in fetch(day):
                if e["season"]["year"] != season or e["season"]["type"] != 2 or not e["status"]["type"]["completed"]:
                    continue
                c = e["competitions"][0]
                h = team(next(t for t in c["competitors"] if t["homeAway"] == "home"))
                a = team(next(t for t in c["competitors"] if t["homeAway"] == "away"))
                batch[e["id"]] = {"id": e["id"], "date_utc": e["date"], "home": h, "away": a,
                                  "total_points": h["score"] + a["score"], "margin": h["score"] - a["score"]}
            games.update(batch)
            covered.add(key)
            print(key, len(batch), flush=True)
        except Exception as exc:
            failed.append(key)
            print(f"WARNING {key}: {exc}", flush=True)
        time.sleep(0.5)
    day += timedelta(days=1)
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(json.dumps({"version":"0.4.0","season":season,"source":"ESPN","updated_at":now.isoformat(),
    "covered_dates":sorted(covered),"failed_dates":failed,"total_games":len(games),
    "games":sorted(games.values(),key=lambda g:g["date_utc"])},ensure_ascii=False,indent=2),encoding="utf-8")
print(f"{len(games)} matches; {len(failed)} failed dates")
