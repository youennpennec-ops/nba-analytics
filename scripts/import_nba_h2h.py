"""Independent NBA matchup archive. ESPN player game logs, regular season only."""
import argparse, json, os, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API = "https://site.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/gamelog?season={year}"
FIELDS = ("PTS","REB","AST","3PT","STL","BLK","MIN")
def load(path):
    return json.loads(path.read_text(encoding="utf-8"))
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    os.replace(tmp,path)
def fetch(pid,year):
    for attempt in range(3):
        try:
            with urlopen(Request(API.format(pid=pid,year=year),headers={"User-Agent":"YoupiStats NBA historical statistics"}),timeout=30) as r:
                return json.load(r)
        except Exception:
            if attempt==2: raise
            time.sleep(2**(attempt+1))
        finally:
            time.sleep(.65)

def seasons(raw,year):
    f=next((x for x in raw.get("filters",[]) if x.get("name")=="season"),None)
    if not f or str(f.get("value"))!=str(year): raise ValueError("ESPN season selection not verified")
    return sorted({int(x["value"]) for x in f["options"] if str(x.get("value","")).isdigit() and int(x["value"])<=year},reverse=True)
def integer(x):
    if not re.fullmatch(r"\d+",str(x)): raise ValueError("Invalid statistic")
    return int(x)
def parse(raw,year):
    seasons(raw,year)
    labels=raw.get("labels",[])
    events=raw.get("events",{})
    if not isinstance(events,dict) or not isinstance(raw.get("seasonTypes"),list): raise ValueError("Invalid gamelog")
    rows={}
    for part in raw["seasonTypes"]:
        if not part.get("displayName","").endswith("Regular Season"): continue
        if not set(FIELDS).issubset(labels): raise ValueError("Missing labels")
        for cat in part.get("categories",[]):
            for game in cat.get("events",[]):
                eid=str(game["eventId"]);event=events.get(eid)
                if not event: raise ValueError("Missing event metadata")
                if event.get("leagueAbbreviation")!="NBA" or event.get("opponent",{}).get("isAllStar"): continue
                opponent=str(event.get("opponent",{}).get("id",""))
                if not opponent.isdigit(): raise ValueError("Missing opponent")
                date=datetime.fromisoformat(event["gameDate"].replace("Z","+00:00")).astimezone(timezone.utc)
                if date.year not in (year-1,year): raise ValueError("Wrong season date")
                if not re.fullmatch(r"\d+-\d+",str(event.get("score",""))) or event.get("gameResult") not in ("W","L"): continue
                vals=game.get("stats",[])
                if not vals or all(v in ("--","-","","DNP",None) for v in vals): continue
                if len(vals)!=len(labels): raise ValueError("Invalid statistics row")
                st=dict(zip(labels,vals))
                if not re.fullmatch(r"\d+-\d+",str(st["3PT"])): raise ValueError("Invalid threes")
                pts,reb,ast,stl,blk=(integer(st[k]) for k in ("PTS","REB","AST","STL","BLK"))
                threes=integer(st["3PT"].split("-")[0])
                # Metadata timestamps and unique event IDs are retained for deduplication.
                rows[eid]=(opponent,[eid,date.isoformat(),pts,reb,ast,threes,stl,blk])
    return rows

def collect(pid,current,old):
    # Reuse completed seasons, refresh the current year, and retry failed years.
    previous=set(old.get("years",[])); allrows={str(r[0]):(opp,r) for opp,rs in old.get("opponents",{}).items() for r in rs}
    current_raw=fetch(pid,current)
    offered=seasons(current_raw,current)
    if current not in offered: raise ValueError("Current season unavailable")
    missing={}
    for year in offered:
        if year!=current and year in previous and year!=old.get("current_season"): continue
        try:
            data=current_raw if year==current else fetch(pid,year)
            imported=parse(data,year)
            allrows.update(imported)
            previous.add(year)
        except Exception as exc:
            missing[str(year)]=str(exc)
    by={}
    for opp,row in allrows.values(): by.setdefault(opp,[]).append(row)
    for opp,rs in by.items():
        by[opp]=sorted(rs,key=lambda r:r[1],reverse=True)[:10]
    return {"years":sorted(previous,reverse=True),"current_season":current,"missing_years":missing,"opponents":by}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--players-file",type=Path,default=ROOT/"data/players.json")
    parser.add_argument("--output",type=Path,default=ROOT/"data/nba_h2h_archive.json")
    parser.add_argument("--player",action="append",default=[])
    parser.add_argument("--max-players",type=int,default=0,help="0 = all current players; otherwise prioritize not yet imported")
    args=parser.parse_args()
    source=load(args.players_file);year=int(source["season"])
    candidates={str(p["id"]):p["name"] for g in source["games"] for p in g["players"] if not p.get("did_not_play")}
    if args.player and any(p not in candidates for p in args.player): raise ValueError("Unknown player ID")
    old=load(args.output) if args.output.exists() else {}
    archive=old.get("players",{}) if old.get("schema")==1 and old.get("scope")=="regular-season" else {}
    requested=args.player or sorted(candidates,key=lambda p:(p in archive,p))
    if args.max_players<0: raise ValueError("max_players must be nonnegative")
    if args.max_players: requested=requested[:args.max_players]
    failures=dict(old.get("failed",{})) if old.get("schema")==1 else {}
    current_failures=set()
    for pid in requested:
        try:
            archive[pid]=collect(pid,year,archive.get(pid,{}))
            failures.pop(pid,None)
            if archive[pid]["missing_years"]:
                failures[pid]="Unverified seasons: "+",".join(archive[pid]["missing_years"]);current_failures.add(pid)
            print("OK",candidates[pid],len(archive[pid]["years"]),"seasons",flush=True)
        except Exception as exc:
            failures[pid]=str(exc);current_failures.add(pid);print("ERROR",candidates[pid],exc,flush=True)
        # Atomic checkpoint: successful players are never lost.
        save(args.output,{"schema":1,"scope":"regular-season","source":"ESPN player gamelogs","season":year,"updated_at":datetime.now(timezone.utc).isoformat(),"active_total":len(candidates),"players":archive,"failed":failures})
    print(f"{len(archive)} archived; {len(failures)} errors out of {len(requested)} requested")
    if current_failures: raise SystemExit(1)
if __name__=="__main__": main()
