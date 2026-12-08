import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
history = json.loads((ROOT / "data/history.json").read_text())
schedule = json.loads((ROOT / "data/games.json").read_text())
ids = {str(g[k]["id"]) for g in schedule["games"] for k in ("home", "away")}
from datetime import datetime, timedelta, timezone
cutoff = datetime.now(timezone.utc) - timedelta(days=2)
out = ROOT / "data/players.json"
old = json.loads(out.read_text()) if out.exists() else {}
cache = {str(g["game_id"]): g for g in old.get("games", [])} if old.get("season") == history["season"] else {}
games = [g for g in history["games"] if (any(str(g[k]["id"]) in ids for k in ("home", "away")) or datetime.fromisoformat(g["date_utc"].replace("Z","+00:00")) >= cutoff) and str(g["id"]) not in cache]
print("Priority teams:", sorted(ids), "Missing games:", len(games), flush=True)
results = list(cache.values())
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
                    categories = [p, r, a, int(stats.get("STL", 0)), int(stats.get("BLK", 0))]
                    stats.update(DD=int(sum(v >= 10 for v in categories) >= 2), TD=int(sum(v >= 10 for v in categories) >= 3))
                players.append({"id": key, "name": athlete["displayName"],
                    "team_id": str(team["team"]["id"]), "starter": row.get("starter"),
                    "did_not_play": dnp, "stats": stats})
    if not players or any(not any(p["team_id"] == t and not p["did_not_play"] for p in players) for t in expected):
        raise ValueError("Missing active players")
    for k in ("home", "away"):
        t = game[k]
        points = sum(int(p["stats"]["PTS"]) for p in players if p["team_id"] == str(t["id"]) and not p["did_not_play"])
        if points != t["score"]:
            raise ValueError(f"Points mismatch {game['id']} {t['id']}: {points} != {t['score']}")
    results.append({"game_id": game["id"], "date_utc": game["date_utc"], "players": players})
    print(game["id"], len(players), "players;", sum(not p["did_not_play"] for p in players), "played", flush=True)
    time.sleep(1)
out.write_text(json.dumps({"version": "0.6.0", "season": history["season"], "total_games": len(results), "games": results}, ensure_ascii=False, indent=2), encoding="utf-8")
print("Validated", len(results), "games")
