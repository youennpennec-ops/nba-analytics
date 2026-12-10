import os,json,time,datetime,pathlib,urllib.request,collections
from zoneinfo import ZoneInfo
BASE="https://sportapi.ai/api/basketball"
KEY=os.environ["SPORTAPI_API_KEY"]
OUT=pathlib.Path("data/euroleague")
OUT.mkdir(parents=True,exist_ok=True)
calls=0
def get(path):
    global calls
    if calls>=int(os.environ.get("SPORTAPI_REQUEST_LIMIT","100")): raise RuntimeError("Request safety limit")
    calls+=1
    with urllib.request.urlopen(urllib.request.Request(BASE+path,headers={"X-Api-Key":KEY,"Accept":"application/json"}),timeout=20) as r:
        d=json.load(r)
    if not d.get("success"): raise ValueError("API failure")
    time.sleep(.25)
    return d["data"]
def save(name,data):
    p=OUT/(name+".json")
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2))
def team(t):
    return {"id":str(t["id"]),"name":t["name"],"abbreviation":t.get("abbreviation"),"logo":t.get("logo_url"),"score":t.get("score"),"periods":t.get("periods")}
def game(g):
    dt=datetime.datetime.fromisoformat(g["start"].replace("Z","+00:00")).astimezone(ZoneInfo("Europe/Paris"))
    return {"id":str(g["id"]),"date_utc":g["start"],"date_fr":dt.date().isoformat(),"time_fr":dt.strftime("%H:%M"),"home":team(g["home"]),"away":team(g["away"]),"status":g["status"],"completed":g["status"] in ("FT","AOT"),"venue":g.get("venue"),"round":g.get("round")}
path="/leagues/euroleague/games?season=2026-27&limit=500"
raw=get(path)
scheduled=get(path+"&status=scheduled")
finals=[g for g in raw if g["status"] in ("FT","AOT")]
if not finals or len({g["id"] for g in finals})!=len(finals): raise ValueError("Invalid calendar")
def load_cache(name):
    p=OUT/(name+".json")
    if not p.exists(): return []
    d=json.loads(p.read_text())
    if d.get("season")!="2026-27" or d.get("competition")!="euroleague": raise ValueError("Invalid cache metadata")
    return d["games"]
oldh=load_cache("history"); oldp=load_cache("players")
cached_h={g["id"]:g for g in oldh}
cached_p={g["game_id"]:g for g in oldp}
if len(cached_h)!=len(oldh) or len(cached_p)!=len(oldp) or cached_h.keys()!=cached_p.keys(): raise ValueError("Inconsistent cache")
if not cached_h.keys() <= {str(g["id"]) for g in finals}: raise ValueError("Calendar coverage regressed")
history=[]; players=[]; failures=[]; uncertain=0; reused=0
table=collections.defaultdict(lambda:{"wins":0,"losses":0,"pf":0,"pa":0})
mapping={"pts":"PTS","reb":"REB","ast":"AST","stl":"STL","blk":"BLK","tpm":"3PM","tov":"TO","oreb":"OREB","dreb":"DREB","pf":"PF"}
for g in finals:
    try:
        gid=str(g["id"])
        if gid in cached_h and all(cached_h[gid][side]["score"]==g[side]["score"] and cached_h[gid][side]["periods"]==g[side].get("periods") for side in ("home","away")):
            history.append(cached_h[gid]); players.append(cached_p[gid])
            uncertain+=sum(r.get("participation")=="unknown" for r in cached_p[gid]["players"])
            reused+=1
            continue
        data=get("/games/"+gid+"/players")
        batch=[]; seen=set(); local_unknown=0
        for side in ("home","away"):
            rows=data[side]; pts=0; minutes=0
            for r in rows:
                p=r["player"]; pid=str(p["id"])
                if pid in seen: raise ValueError("Duplicate player")
                seen.add(pid)
                m=r.get("minutes")
                played=r.get("dnp") in (None,False) and isinstance(m,(int,float)) and m>0
                state="played" if played else "dnp" if r.get("dnp") is True else "unknown"
                stats={}
                if played:
                    for k,v in mapping.items():
                        if isinstance(r.get(k),(int,float)): stats[v]=r[k]
                    if not all(k in stats for k in ("PTS","REB","AST")): raise ValueError("Missing essential stats")
                    a,b,c=(stats[k] for k in ("PTS","REB","AST"))
                    stats.update(MIN=m,PRA=a+b+c,PR=a+b,PA=a+c,RA=b+c)
                    dd=sum(stats[k]>=10 for k in ("PTS","REB","AST","STL","BLK") if k in stats)
                    if all(k in stats for k in ("STL","BLK")): stats.update(DD=int(dd>=2),TD=int(dd>=3))
                    pts+=a; minutes+=m
                elif state=="unknown": local_unknown+=1
                batch.append({"id":pid,"name":p["name"],"team_id":str(g[side]["id"]),"starter":r.get("starter"),"participation":state,"did_not_play":True if state=="dnp" else False if played else None,"stats":stats})
            if pts!=g[side]["score"]: raise ValueError("Score mismatch "+side)
            periods=g[side].get("periods")
            if not isinstance(periods,list) or len(periods)<4 or sum(periods)!=pts: raise ValueError("Period score mismatch")
            expected=200+25*(len(periods)-4)
            if abs(minutes-expected)>.5: raise ValueError("Minutes mismatch "+side)
        h=game(g); h.update(total_points=g["home"]["score"]+g["away"]["score"],margin=abs(g["home"]["score"]-g["away"]["score"]))
        history.append(h); players.append({"game_id":h["id"],"date_utc":h["date_utc"],"players":batch}); uncertain+=local_unknown
    except Exception as e:
        failures.append({"game_id":g["id"],"error":type(e).__name__+": "+str(e)[:150]})
        print("Rejected",g["id"],type(e).__name__)
meta={"season":"2026-27","source":"SportAPI","updated_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"competition":"euroleague"}
standings=[]
for g in history:
    for side,other in (("home","away"),("away","home")):
        t=g[side]; o=g[other]; row=table[str(t["id"])]
        row.update(id=str(t["id"]),name=t["name"])
        row["wins"]+=int(t["score"]>o["score"]); row["losses"]+=int(t["score"]<o["score"]); row["pf"]+=t["score"]; row["pa"]+=o["score"]
for row in table.values():
    n=row["wins"]+row["losses"]
    standings.append(dict(row,win_pct=row["wins"]/n,points_for=row["pf"]/n,points_against=row["pa"]/n))
standings.sort(key=lambda r:(r["win_pct"],r["points_for"]-r["points_against"]),reverse=True)
future={str(g["id"]):game(g) for g in scheduled if g["status"]=="NS"}
if not failures:
    save("games",dict(meta,games=sorted(future.values(),key=lambda g:g["date_utc"]),total_games=len(future)))
    save("history",dict(meta,games=history,total_games=len(history)))
    save("players",dict(meta,games=players,total_games=len(players)))
    save("standings",dict(meta,teams=standings,ranking_method="derived from validated games; not official tiebreakers"))
audit=dict(meta,requests=calls,reused=reused,downloaded=len(history)-reused,calendar_completed=len(finals),validated=len(history),scheduled=len(future),player_rows=sum(len(g["players"]) for g in players),uncertain=uncertain,failures=failures)
save("audit",audit)
print(json.dumps({k:v for k,v in audit.items() if k!="failures"}))
if failures: raise SystemExit("Some games rejected; inspect audit artifact")
