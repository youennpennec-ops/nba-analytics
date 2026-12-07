import json
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
now = datetime.now(ZoneInfo("Europe/Paris"))
season = now.year + (now.month >= 10)
url = f"https://site.api.espn.com/apis/v2/sports/basketball/nba/standings?season={season}"
with urlopen(Request(url, headers={"User-Agent": "NBA-Analytics/0.3.0"}), timeout=30) as response:
    raw = json.load(response)
teams = []
for group in raw["children"]:
    standings = group["standings"]
    if standings["season"] != season or standings["seasonType"] != 2:
        raise ValueError("Unexpected season")
    for entry in standings["entries"]:
        t = entry["team"]
        s = {x["name"]: x for x in entry["stats"]}
        def val(key):
            return s[key]["value"]
        def display(key):
            return s[key]["displayValue"]
        teams.append(dict(id=t["id"], name=t["displayName"], abbreviation=t["abbreviation"],
            logo=next((x["href"] for x in t.get("logos", []) if x.get("href")), None),
            conference=group["name"], conference_rank=int(val("playoffSeed")),
            wins=int(val("wins")), losses=int(val("losses")), win_pct=val("winPercent"),
            points_for=val("avgPointsFor"), points_against=val("avgPointsAgainst"),
            differential=val("differential"), home=display("Home"), away=display("Road"),
            last10=display("Last Ten Games"), streak=display("streak")))
if len(teams) != 30 or len({t["id"] for t in teams}) != 30:
    raise ValueError("Incomplete standings")
for field, rank, reverse in [("points_for","offense_rank",True),("points_against","defense_rank",False),("differential","differential_rank",True),("win_pct","overall_rank",True)]:
    ordered = sorted(teams, key=lambda t: t[field], reverse=reverse)
    for i,t in enumerate(ordered):
        t[rank] = ordered[i-1][rank] if i and t[field] == ordered[i-1][field] else i+1
output = ROOT / "data" / "standings.json"
output.parent.mkdir(exist_ok=True)
output.write_text(json.dumps(dict(version="0.3.0",source="ESPN",season=season,updated_at=now.isoformat(),teams=teams),ensure_ascii=False,indent=2),encoding="utf-8")
print(f"{len(teams)} teams imported")
