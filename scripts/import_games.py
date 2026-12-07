import json
from datetime import datetime, timedelta, time
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

VERSION = "0.1.0"
API_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba/scoreboard"
)

PARIS = ZoneInfo("Europe/Paris")
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "games.json"


def fetch_games(day):
    url = f"{API_URL}?dates={day:%Y%m%d}"
    request = Request(
        url,
        headers={"User-Agent": "NBA-Analytics/0.1.0"}
    )

    with urlopen(request, timeout=30) as response:
        data = json.load(response)

    if not isinstance(data.get("events"), list):
        raise ValueError("Réponse ESPN invalide")

    return data["events"]


def extract_team(competitor):
    team = competitor["team"]

    return {
        "id": team["id"],
        "name": team["displayName"],
        "abbreviation": team["abbreviation"],
        "logo": team.get("logo"),
        "color": team.get("color"),
        "score": competitor.get("score")
    }


def main():
    now = datetime.now(PARIS)
    today = now.date() - timedelta(days=1) if now.hour < 12 else now.date()
    tomorrow = today + timedelta(days=1)

    start = datetime.combine(
        today, time(18, 0), tzinfo=PARIS
    )
    end = datetime.combine(
        tomorrow, time(12, 0), tzinfo=PARIS
    )

    games = {}

    for day in (today - timedelta(days=1), today, tomorrow):
        for event in fetch_games(day):

            date_utc = datetime.fromisoformat(
                event["date"].replace("Z", "+00:00")
            )
            date_fr = date_utc.astimezone(PARIS)

            if not start <= date_fr < end:
                continue

            competition = event["competitions"][0]
            competitors = competition["competitors"]

            home = next(
                c for c in competitors
                if c["homeAway"] == "home"
            )
            away = next(
                c for c in competitors
                if c["homeAway"] == "away"
            )

            status = event["status"]["type"]

            games[event["id"]] = {
                "id": event["id"],
                "date_utc": date_utc.isoformat(),
                "date_fr": date_fr.isoformat(),
                "time_fr": date_fr.strftime("%H:%M"),
                "home": extract_team(home),
                "away": extract_team(away),
                "status": status["name"],
                "completed": status["completed"],
                "venue": competition.get(
                    "venue", {}
                ).get("fullName")
            }

    results = sorted(
        games.values(),
        key=lambda game: game["date_utc"]
    )

    output = {
        "version": VERSION,
        "source": "ESPN",
        "timezone": "Europe/Paris",
        "updated_at": now.isoformat(),
        "night": today.isoformat(),
        "total_games": len(results),
        "games": results
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"{len(results)} rencontres importées.")

    for game in results:
        print(
            f"{game['time_fr']} - "
            f"{game['away']['name']} @ "
            f"{game['home']['name']}"
        )


if __name__ == "__main__":
    main()

