import json
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
OUT = Path(__file__).resolve().parents[1] / "data/injuries.json"
with urlopen(Request(URL, headers={"User-Agent": "NBA-Analytics"}), timeout=30) as response:
    raw = json.load(response)
groups = raw["injuries"]
if not isinstance(groups, list) or not groups:
    raise ValueError("Invalid or empty injury response")
teams = []
for group in groups:
    players = []
    for item in group["injuries"]:
        athlete = item["athlete"]
        details = item.get("details") or {}
        player_id = athlete.get("id")
        if not player_id:
            for link in athlete.get("links", []):
                if "/id/" in link.get("href", ""):
                    player_id = link["href"].split("/id/")[1].split("/")[0]
                    break
        players.append(dict(id=player_id, name=athlete["displayName"],
            status=item.get("status"), updated_at=item.get("date"),
            injury=details.get("type"), side=details.get("side"),
            return_date=details.get("returnDate"),
            comment=item.get("shortComment"), details=item.get("longComment")))
    teams.append(dict(id=group["id"], name=group["displayName"], players=players))
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(json.dumps(dict(source="ESPN", updated_at=datetime.now(ZoneInfo("Europe/Paris")).isoformat(),
    teams=teams), ensure_ascii=False, indent=2), encoding="utf-8")
print(f"{len(teams)} teams; {sum(len(t['players']) for t in teams)} injuries")
