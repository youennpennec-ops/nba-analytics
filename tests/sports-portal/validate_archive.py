"""Release gate: all players in the imported season snapshot must have validated archive rows."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
src=Path(sys.argv[1] if len(sys.argv)>1 else 'data/players.json')
out=Path(sys.argv[2] if len(sys.argv)>2 else 'data/nba_h2h_archive.json')
players=json.loads(src.read_text())
archive=json.loads(out.read_text())
assert archive["schema"]==1 and archive["scope"]=="regular-season", "Wrong archive schema"
assert archive["season"]==players["season"], "Season mismatch"
active={str(p["id"]):p["name"] for g in players["games"] for p in g["players"] if not p.get("did_not_play")}
assert archive["active_total"]==len(active), "Roster coverage count mismatch"
missing=set(active)-set(archive["players"])
assert not missing, f"Missing players ({len(missing)}): {sorted(missing)}"
partial=[]
for pid,name in active.items():
    record=archive["players"][pid]
    assert record["years"], f"No verified year: {name}"
    assert record["opponents"], f"No verified match: {name}"
    assert len(record["years"])==len(set(record["years"])), f"Duplicate season: {name}"
    seen=set()
    for opp,rows in record["opponents"].items():
        assert opp.isdigit() and 0<len(rows)<=10, f"Invalid matchup: {name}"
        dates=[]
        for r in rows:
            assert len(r)==8 and str(r[0]).isdigit() and str(r[0]) not in seen, f"Duplicate/invalid event: {name}"
            seen.add(str(r[0]))
            date=datetime.fromisoformat(r[1])
            assert date.tzinfo and date<=datetime.now(timezone.utc), f"Invalid event date: {name}"
            dates.append(date)
            assert all(type(v) is int and v>=0 for v in r[2:]), f"Invalid statistic: {name}"
        assert dates==sorted(dates,reverse=True), f"Unsorted dates: {name}"
    if pid in archive.get("failed",{}) or record.get("missing_years"):
        partial.append(name)
print(f"Verified {len(active)}/{len(active)} players; {len(partial)} partial season histories, labelled in UI.")
if partial: print("Partial histories:",", ".join(partial))
