import json
import time
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
POSITIONS = ("pg", "sg", "sf", "pf", "c")

def fetch(path):
    for attempt in range(3):
        try:
            with urlopen(Request(BASE + path, headers={"User-Agent": "NBA-Analytics"}), timeout=30) as response:
                return json.load(response)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

def normalize(status):
    return str(status or "").strip().lower()

def select(positions):
    # Find five distinct players minimizing total depth rank.
    best = None
    def visit(i, used, chosen, cost):
        nonlocal best
        if best is not None and cost >= best[0]:
            return
        if i == len(POSITIONS):
            best = (cost, chosen[:])
            return
        for p in positions[POSITIONS[i]]:
            if p["id"] not in used and normalize(p["status"]) != "out":
                visit(i+1, used | {p["id"]}, chosen+[p], cost+p["rank"])
    visit(0, set(), [], 0)
    return best[1] if best else []

def main():
    games = json.loads((ROOT / "data/games.json").read_text())["games"]
    ids = {str(g[k]["id"]) for g in games for k in ("home", "away")}
    injuries = fetch("/injuries")["injuries"]
    reports = {}
    for team in injuries:
        for item in team["injuries"]:
            a = item["athlete"]
            pid = a.get("id")
            if not pid:
                for link in a.get("links", []):
                    if "/id/" in link.get("href", ""):
                        pid = link["href"].split("/id/")[1].split("/")[0]
                        break
            if pid:
                reports[(str(team["id"]), str(pid))] = item
    teams = []
    for tid in sorted(ids):
        raw = fetch(f"/teams/{tid}/depthcharts")
        chart = raw["depthchart"][0]["positions"]
        positions = {}
        for pos in POSITIONS:
            positions[pos] = []
            for rank, a in enumerate(chart[pos]["athletes"], 1):
                pid = str(a["id"])
                candidates = list(a.get("injuries") or [])
                if (tid, pid) in reports:
                    candidates.append(reports[(tid, pid)])
                report = max(candidates, key=lambda x: x.get("date") or "") if candidates else {}
                positions[pos].append(dict(id=pid, name=a["displayName"], position=pos.upper(),
                    rank=rank, status=report.get("status"), injury_updated_at=report.get("date")))
        lineup = select(positions)
        teams.append(dict(id=tid, positions=positions, lineup=lineup,
            status="estimated" if len(lineup)==5 else "incomplete"))
        print(tid, ", ".join(p["name"] for p in lineup) or "No complete lineup")
        time.sleep(0.3)
    out = ROOT / "data/lineups.json"
    payload = dict(version="0.8.0", source="ESPN Depth Chart + Injuries",
        updated_at=datetime.now(ZoneInfo("Europe/Paris")).isoformat(), teams=teams)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(out)

if __name__ == "__main__":
    main()
