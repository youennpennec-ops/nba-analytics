import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
history = json.loads((ROOT / "data/history.json").read_text())
games = sorted(history["games"], key=lambda g: g["date_utc"], reverse=True)[:10]
if len(games) != 10:
    raise ValueError("Ten completed games required")
results = []
for game in games:
    url = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=" + str(game["id"])
    with urlopen(Request(url, headers={"User-Agent": "NBA-Analytics/0.6.0"}), timeout=30) as response:
        raw = json.load(response)
    teams = raw["boxscore"]["players"]
    expected = {str(game[k]["id"]) for k in ("home", "away")}
    if len(teams) != 2 or {str(t["team"]["id"]) for t in teams} != expected:
        raise ValueError("Unexpected teams: " + str(game["id"]))
    players = []
    seen = set()
    for team in teams:
        for group in team["statistics"]:
            labels = group["labels"]
            for row in group["athletes"]:
                athlete = row["athlete"]
                key = str(athlete["id"])
                if key in seen:
                    raise ValueError("Duplicate player: " + key)
                seen.add(key)
                dnp = bool(row.get("didNotPlay", False))
                values = row.get("stats", [])
                if not dnp and (len(values) != len(labels) or not {"PTS", "REB", "AST", "MIN"}.issubset(labels)):
                    raise ValueError("Incomplete statistics: " + key)
                stats = dict(zip(labels, values)) if not dnp else {}
                if not dnp:
                    p, r, a = (int(stats[k]) for k in ("PTS", "REB", "AST"))
                    stats.update(PRA=p+r+a, PR=p+r, PA=p+a, RA=r+a)
                players.append({"id": key, "name": athlete["displayName"],
                    "team_id": str(team["team"]["id"]), "starter": row.get("starter"),
                    "did_not_play": dnp, "stats": stats})
    if not players or any(not any(p["team_id"] == t and not p["did_not_play"] for p in players) for t in expected):
        raise ValueError("Missing active players")
    results.append({"game_id": game["id"], "date_utc": game["date_utc"], "players": players})
    print(game["id"], len(players), "players;", sum(not p["did_not_play"] for p in players), "played", flush=True)
    time.sleep(1)
out = ROOT / "data/players_test.json"
out.write_text(json.dumps({"version": "0.6.0-test", "season": history["season"], "total_games": len(results), "games": results}, ensure_ascii=False, indent=2), encoding="utf-8")
print("Validated", len(results), "games")
