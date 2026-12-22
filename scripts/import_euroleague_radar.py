import os,json,urllib.request,urllib.error,urllib.parse,gzip,collections,datetime,re,unicodedata,time,statistics
from pathlib import Path
from zoneinfo import ZoneInfo
def norm(s):
    return " ".join(re.findall(r"[a-z0-9]+",unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()))
def name_signature(s):
    # Full-name token equivalence only: accents, order and punctuation.
    tokens=norm(s).split()
    if len(tokens)<2:return None
    return tuple(sorted(tokens))
def name_compact(s):
    return "".join(norm(s).split())
def resolve_player(name,candidates):
    if not isinstance(name,str) or not name.strip():return None,"missing_name"
    exact=candidates.get(norm(name),set())
    if exact:return (next(iter(exact)),"exact") if len(exact)==1 else (None,"ambiguous")
    # No guesses based on initials, partial surnames or edit distance.
    sig=name_signature(name)
    compact=name_compact(name)
    found=set()
    for candidate,ids in candidates.items():
        if compact==name_compact(candidate) or (sig is not None and sig==name_signature(candidate)):
            found.update(ids)
    if len(found)==1:return next(iter(found)),"normalized"
    if found:return None,"ambiguous"
    # Verified alternate spellings from the official EuroLeague player pages:
    # Dan Oturu 012788 (Daniel per Israeli league); Tyty Washington Jr 015162; O'Shae J Brissett 014127.
    aliases={"daniel oturu":{"dan oturu"},"tyty washington":{"tyty washington jr","washington jr tyty"},"oshae brissett":{"o shae j brissett","oshae j brissett","o shae brissett"}}
    allowed=aliases.get(norm(name),set())
    for candidate,ids in candidates.items():
        if candidate in allowed or (allowed and name_signature(candidate) in {name_signature(a) for a in allowed}):
            found.update(ids)
    if len(found)==1:return next(iter(found)),"official_alias"
    return None,"ambiguous" if found else "unmatched"
def request(url,headers):
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as r:
        raw=r.read(15_000_000)
        if r.headers.get("Content-Encoding")=="gzip": raw=gzip.decompress(raw)
        return json.loads(raw)
calls=0
def stats(path):
    global calls
    if calls>=160: raise RuntimeError("Request limit")
    calls+=1
    d=request("https://sportapi.ai/api/basketball"+path,{"X-Api-Key":os.environ["SPORTAPI_API_KEY"],"Accept":"application/json"})
    if not d.get("success"): raise ValueError("SportAPI response unsuccessful")
    time.sleep(.15)
    return d["data"]
now=datetime.datetime.now(datetime.timezone.utc)
day=now.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()
season=f"{now.year if now.month>=7 else now.year-1}-{(now.year+1 if now.month>=7 else now.year)%100:02d}"
OUT=Path("data/euroleague_radar.json")
CACHE=Path(".euro-cache/boxes.json")
cache=json.loads(CACHE.read_text()) if CACHE.exists() else {}
def save(obj):
    OUT.parent.mkdir(exist_ok=True)
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n")
    tmp.replace(OUT)
sched=stats("/leagues/euroleague/games?season="+season+"&limit=200&status=scheduled")
today_games=[g for g in sched if datetime.datetime.fromisoformat(g["start"].replace("Z","+00:00")).astimezone(ZoneInfo("Europe/Paris")).date().isoformat()==day]
def preserve_today():
    if not OUT.exists():return False
    try:old=json.loads(OUT.read_text())
    except (ValueError,OSError):return False
    return old.get("date_fr")==day and bool(old.get("matches"))
if not today_games:
    if preserve_today():print("No remaining scheduled games; same-day snapshot preserved",flush=True)
    else:save({"schema_version":1,"as_of":now.isoformat(),"date_fr":day,"season":season,"state":"no_scheduled_games","matches":[]})
    raise SystemExit(0)
snap=request("https://api.pulsescore.net/api/betclic/basketball/leagues/Euroligue/events?limit=30",{"X-Secret":os.environ["PULSESCORE_API_KEY"],"Accept-Encoding":"gzip"})
odds=[]
def walk(x):
    if isinstance(x,dict):
        if isinstance(x.get("markets"),list) and ("home" in x or "eventId" in x):
            dt=datetime.datetime.fromisoformat(x["startTime"].replace("Z","+00:00"))
            if dt.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()==day and dt>now: odds.append(x)
            return
        for v in x.values(): walk(v)
    elif isinstance(x,list):
        for v in x: walk(v)
walk(snap)
keys={"PLAYER_POINTS":("pts",),"PLAYER_REBOUNDS":("reb",),"PLAYER_ASSISTS":("ast",),"PLAYER_POINTS_REBOUNDS":("pts","reb"),"PLAYER_POINTS_ASSISTS":("pts","ast"),"PLAYER_THREES_MADE":("tpm",),"PLAYER_REBOUNDS_ASSISTS":("reb","ast"),"PLAYER_POINTS_REBOUNDS_ASSISTS":("pts","reb","ast"),"PLAYER_STEALS":("stl",),"PLAYER_BLOCKS":("blk",),"PLAYER_STEALS_BLOCKS":("stl","blk"),"PLAYER_TURNOVERS":("tov",),"PLAYER_DOUBLE_DOUBLE":("dd",),"PLAYER_TRIPLE_DOUBLE":("td",)}
binary={"PLAYER_DOUBLE_DOUBLE","PLAYER_TRIPLE_DOUBLE"}
def valid_selection(t):
    return t.get("isActive") is True and t.get("suspended") is False and isinstance(t.get("odds"),(int,float)) and t["odds"]>1
def active_market(m):
    return m.get("period")=="FULL_TIME" and m.get("isActive") is True and m.get("suspended") is False
def parse_selection(m,t):
    market=m.get("canonicalMarket")
    raw=str(t.get("rawName","")).strip()
    outcome=t.get("canonicalOutcome")
    if market in binary:
        # Fixed yes/no event, represented internally as 0/1 and threshold 0.5.
        if outcome=="YES":return .5,True
        if outcome=="NO":return .5,False
        if norm(raw)=="oui":return .5,True
        if norm(raw)=="non":return .5,False
        return None
    hit=re.search(r"([+-])\s*de\s*(\d+(?:[,.]\d+)?)\s*$",raw,re.I)
    if hit:
        line=float(hit.group(2).replace(",","."));plus=hit.group(1)=="+"
        return (line,plus) if line%1==.5 else None
    # Explicit N+ selection or an unambiguous canonical half-line. Never guess integer pushes.
    hit=re.fullmatch(r"(\d+)\s*\+",raw)
    if hit and int(hit.group(1))>=1 and outcome in (None,"OTHER","OVER","YES"):
        return int(hit.group(1))-.5,True
    line=t.get("line")
    if line is None:line=m.get("line")
    if isinstance(line,(int,float)) and line>=0 and line%1==.5 and outcome in ("OVER","UNDER"):
        return float(line),outcome=="OVER"
    return None
# Betclic can group a yes-only double-double market under OTHER. The exact
# label defines the event and the selection names identify individual players.
# Do not convert team/player combos or infer a NO selection.
grouped_count=0
for e in odds:
    extra=[]
    for m in e["markets"]:
        label=norm(m.get("rawName",""))
        if m.get("canonicalMarket")!="OTHER" or not active_market(m) or label not in ("joueur realisant un double double","joueur realisant un triple double"):continue
        for t in m.get("selections",[]):
            if not valid_selection(t):continue
            if t.get("canonicalOutcome") not in (None,"OTHER","YES"):continue
            name=(t.get("context") or {}).get("player") or (t.get("moreInfo") or {}).get("player") or t.get("rawName")
            if not isinstance(name,str) or len(norm(name).split())<2:continue
            extra.append({**m,"canonicalMarket":"PLAYER_DOUBLE_DOUBLE" if "double double" in label else "PLAYER_TRIPLE_DOUBLE","moreInfo":{**(m.get("moreInfo") or {}),"player":name},"selections":[{**t,"canonicalOutcome":"YES"}]})
            grouped_count+=1
    e["markets"].extend(extra)
print("GROUPED_BINARY_SELECTIONS",grouped_count,flush=True)
available=collections.Counter()
for e in odds:
    for m in e["markets"]:
        if active_market(m):
            available[str(m.get("canonicalMarket"))]+=sum(valid_selection(t) for t in m.get("selections",[]))
print("AVAILABLE_MARKETS",json.dumps(dict(available),sort_keys=True),flush=True)
unknown_labels=collections.Counter()
for e in odds:
    for m in e["markets"]:
        if active_market(m) and m.get("canonicalMarket") not in keys and ((m.get("moreInfo") or {}).get("player") or str(m.get("canonicalMarket","")).startswith("PLAYER_")):
            unknown_labels[str(m.get("canonicalMarket"))+" | "+str(m.get("rawName",""))[:100]]+=1
print("UNKNOWN_PLAYER_MARKETS",json.dumps(unknown_labels.most_common(30),ensure_ascii=False),flush=True)
other_labels=collections.Counter()
for e in odds:
    for m in e["markets"]:
        if active_market(m) and m.get("canonicalMarket")=="OTHER":
            other_labels[str(m.get("rawName",""))[:100]]+=sum(valid_selection(t) for t in m.get("selections",[]))
print("OTHER_MARKET_LABELS",json.dumps(other_labels.most_common(80),ensure_ascii=False),flush=True)
need_extended=any(available[k] for k in ("PLAYER_STEALS","PLAYER_BLOCKS","PLAYER_STEALS_BLOCKS","PLAYER_TURNOVERS","PLAYER_DOUBLE_DOUBLE","PLAYER_TRIPLE_DOUBLE"))
print("ODDS_SNAPSHOT",now.isoformat(),"EVENTS",len(odds),flush=True)
cal=stats("/leagues/euroleague/games?season="+season+"&limit=200")
finals=[g for g in cal if g.get("status") in ("FT","AOT") and datetime.datetime.fromisoformat(g["start"].replace("Z","+00:00"))<now]
finals=sorted(finals,key=lambda g:g["start"],reverse=True)
print("CALENDAR",len(cal),"COMPLETED",len(finals),"SCHEDULED",len(sched),flush=True)
aliases=[("hapoel",),("zalgiris",),("lyon","asvel","villeurbanne"),("dubai",),("fenerbah",),("maccabi",),("real madrid",),("valence","valencia"),("efes",),("milan","milano"),("bayern",),("panathinaikos",),("barcelon",),("virtus","bologne","bologna"),("baskonia","vitoria"),("paris basketball",),("etoile rouge","crvena zvezda","red star"),("besiktas",),("olympiacos","olympiakos"),("partizan",),("monaco",),("london lions",)]
def team_key(s):
    s=norm(s)
    ks=[i for i,words in enumerate(aliases) if any(w in s for w in words)]
    return ks[0] if len(ks)==1 else None
pairs=[]
for e in odds:
    dt=datetime.datetime.fromisoformat(e["startTime"].replace("Z","+00:00"))
    matches=[g for g in sched if abs((datetime.datetime.fromisoformat(g["start"].replace("Z","+00:00"))-dt).total_seconds())<=3600 and all((norm(e[side])==norm(g[side]["name"]) or (team_key(e[side]) is not None and team_key(e[side])==team_key(g[side]["name"]))) for side in ("home","away"))]
    print("MATCH_MAP",e["home"],e["away"],len(matches),flush=True)
    if len(matches)==1:pairs.append((e,matches[0]))
if not pairs:
    if not odds and preserve_today():
        print("No remaining pre-match odds; same-day snapshot preserved",flush=True)
        raise SystemExit(0)
    raise SystemExit("No verified matches or no pre-match odds; previous snapshot preserved")
def has_team(g,tid): return any(str(g[s]["id"])==tid for s in ("home","away"))
desired={}
needed={}
h2h_games={}
for e,g in sorted(pairs,key=lambda q:q[0]["startTime"]):
    ids=[str(g[s]["id"]) for s in ("home","away")]
    for tid in ids:
        last=[h for h in finals if has_team(h,tid)][:20]
        if len(last)<20:
            team_games=stats("/teams/"+tid+"/games?season="+season+"&league=euroleague&limit=30")
            last=sorted({str(h["id"]):h for h in last+[h for h in team_games if h["status"] in ("FT","AOT") and h.get("league",{}).get("slug")=="euroleague" and has_team(h,tid) and datetime.datetime.fromisoformat(h["start"].replace("Z","+00:00"))<now]}.values(),key=lambda h:h["start"],reverse=True)[:20]
        desired[tid]=last
        for h in last:needed[str(h["id"])]=h
    try:
        direct=stats("/games/h2h/"+ids[0]+"/"+ids[1]+"?limit=12")
        direct=[h for h in direct if h.get("league",{}).get("slug")=="euroleague" and h.get("status") in ("FT","AOT") and datetime.datetime.fromisoformat(h["start"].replace("Z","+00:00"))<now and all(has_team(h,t) for t in ids)][:5]
    except Exception as x:
        print("H2H_UNAVAILABLE",ids,type(x).__name__)
        direct=[]
        if getattr(x,"code",None) in (401,403,429):raise
    direct=sorted({str(h["id"]):h for h in direct+[h for h in finals if all(has_team(h,t) for t in ids)]}.values(),key=lambda h:h["start"],reverse=True)[:5]
    h2h_games[str(g["id"])]=direct
    for h in direct:needed[str(h["id"])]=h
print("NEEDED_BOXES",len(needed),flush=True)
boxes={}
failed=[]
# Refresh older cache versions only if the optional enrichment fits the request budget.
refresh_context=(calls+len(needed)<=160)
for h in needed.values():
    gid=str(h["id"])
    try:
        signature=[h["home"]["score"],h["away"]["score"],h["home"].get("periods"),h["away"].get("periods")]
        if gid in cache and cache[gid].get("signature")==signature and (not need_extended or cache[gid].get("extended")==1) and (not refresh_context or cache[gid].get("offense_version")==1):
            boxes[gid]=cache[gid]["rows"]
            continue
        box=stats("/games/"+gid+"/players")
        rows=[]
        for side,other in (("home","away"),("away","home")):
            played=[r for r in box[side] if r.get("dnp") in (False,None) and isinstance(r.get("minutes"),(int,float)) and r["minutes"]>0]
            if any(not all(isinstance(r.get(k),(int,float)) for k in ("pts","reb","ast")) for r in played):raise ValueError("Missing essential stats")
            if sum(r["pts"] for r in played)!=h[side]["score"]:raise ValueError("Points mismatch")
            if abs(sum(r["minutes"] for r in played)-(200+25*(len(h[side]["periods"])-4)))>.5:raise ValueError("Minutes mismatch")
            if len({r["player"]["id"] for r in played})!=len(played):raise ValueError("Duplicate player")
            for r in box[side]:
                dnp=r.get("dnp")
                explicit=(dnp is True or (isinstance(dnp,str) and bool(dnp.strip()) and dnp.strip().lower() not in ("false","none","null","0")))
                if r not in played and not explicit:continue
                if r in played and explicit:raise ValueError("Inconsistent DNP")
                fields={k:r.get(k) for k in ("minutes","pts","reb","ast","tpm","stl","blk","tov","starter","fga","fta")}
                rows.append(dict(fields,player=r["player"],played=r in played,team_id=str(h[side]["id"]),opp_id=str(h[other]["id"]),side=side,date=h["start"],gid=gid))
        boxes[gid]=rows
        cache[gid]={"signature":signature,"rows":rows,"extended":1,"offense_version":1}
    except Exception as x:
        failed.append(gid);print("BOX_REJECTED",gid,type(x).__name__,getattr(x,"code",""),flush=True)
        if getattr(x,"code",None) in (401,403,429):break
print("BOX_COVERAGE",len(boxes),len(needed),"REQUESTS",calls,flush=True)
CACHE.parent.mkdir(exist_ok=True)
CACHE.write_text(json.dumps(cache,ensure_ascii=False,separators=(",",":")))
required={str(h["id"]) for hs in desired.values() for h in hs}
if not required <= boxes.keys():raise SystemExit("Incomplete recent boxscore validation; previous snapshot preserved")
def val(r,ks):
    if ks in (("dd",),("td",)):
        stats=[r.get(k) for k in ("pts","reb","ast","stl","blk")]
        target=2 if ks==("dd",) else 3
        known=sum(isinstance(v,(int,float)) and v>=10 for v in stats)
        unknown=sum(not isinstance(v,(int,float)) for v in stats)
        if known>=target:return 1
        if known+unknown<target:return 0
        return None
    return sum(r[k] for k in ks) if all(isinstance(r.get(k),(int,float)) and r[k]>=0 for k in ks) else None
def sample(rows,ks):return [(val(r,ks),r) for r in rows if val(r,ks) is not None]
def count(vals,line,plus):return sum(v>line if plus else v<line for v,r in vals)
def position(r):
    p=norm(r["player"].get("position",""))
    if p in ("g","pg","sg","guard","point guard","shooting guard"):return "G"
    if p in ("f","sf","pf","forward","small forward","power forward"):return "F"
    if p in ("c","center","centre"):return "C"
    return None
def defense(tid,pos,ks):
    if not pos or ks in (("dd",),("td",)):return None
    samples=[]
    for h in desired[tid][:10]:
        batch=[r for r in boxes.get(str(h["id"]),[]) if r.get("played") and r["team_id"]!=tid and position(r)==pos and val(r,ks) is not None]
        if batch:samples.append(batch)
    rows=[r for batch in samples for r in batch]
    if not rows:return None
    return {"games":len(samples),"player_games":len(rows),"per36":round(sum(val(r,ks) for r in rows)*36/sum(r["minutes"] for r in rows),1)}
reports_path=Path("data/euroleague_absences.json")
absence_doc=json.loads(reports_path.read_text()) if reports_path.exists() else {}
if absence_doc.get("date_fr")!=day:absence_doc={}
def offense_sample(rows):
    vals={"fga":[],"fta":[],"usg":[]}
    def finite(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and v>=0
    def attempts(r):
        a,b,c=(r.get(k) for k in ("fga","fta","tov"))
        return a+.44*b+c if all(map(finite,(a,b,c))) else None
    for r in rows:
        for k in ("fga","fta"):
            if finite(r.get(k)):vals[k].append(r[k])
        mates=[q for q in boxes.get(r["gid"],[]) if q["team_id"]==r["team_id"] and q.get("played")]
        aa=[attempts(q) for q in mates];mm=[q.get("minutes") for q in mates];a=attempts(r)
        if aa and all(map(finite,aa+mm)) and sum(aa)>0 and finite(a) and r.get("minutes",0)>0:
            vals["usg"].append(100*a*sum(mm)/(5*r["minutes"]*sum(aa)))
    return {k:{"n":len(v),"value":round(statistics.mean(v),1) if v else None} for k,v in vals.items()}
def total_line(event):
    candidates=[]
    for m in event["markets"]:
        if m.get("canonicalMarket")!="OVER_UNDER" or norm(m.get("rawName"))!="nombre total de points" or not active_market(m) or not isinstance(m.get("line"),(int,float)):continue
        sides={t.get("canonicalOutcome"):t["odds"] for t in m.get("selections",[]) if valid_selection(t)}
        if "OVER" in sides and "UNDER" in sides:candidates.append((abs(1/sides["OVER"]-1/sides["UNDER"]),m["line"]))
    return min(candidates)[1] if candidates else None
def grouped_absences(history,tid,reported,pos):
    known={}
    for r in history:
        for q in boxes.get(r["gid"],[]):
            if q["team_id"]==tid and position(q):known.setdefault(norm(q["player"]["name"]),set()).add(position(q))
    out=[]
    for item in reported:
        if norm(item["player"])==norm(history[0]["player"]["name"]):continue
        roles=known.get(norm(item["player"]),set())
        role=next(iter(roles)) if len(roles)==1 else item.get("position_group")
        out.append({**item,"group":role if role in ("G","F","C") else None})
    return out
def joint_buckets(history,tid,availability,pos):
    targets=[norm(a["player"]) for a in availability if pos and a.get("group")==pos and norm(a.get("status")) in ("absent","out","forfait")]
    if len(targets)<2:return None
    buckets={"with":[],"without":[]}
    for r in history:
        mates=[[q for q in boxes.get(r["gid"],[]) if q["team_id"]==tid and norm(q["player"]["name"])==a] for a in targets]
        if all(len(m)==1 for m in mates):
            if all(m[0]["played"] for m in mates):buckets["with"].append(r)
            elif all(not m[0]["played"] for m in mates):buckets["without"].append(r)
    return {"players":[a["player"] for a in availability if norm(a["player"]) in targets],"buckets":buckets}
def impact(history,tid,ks,reported):
    result=[]
    myid=str(history[0]["player"]["id"])
    for item in reported:
        target=norm(item["player"])
        if target==norm(history[0]["player"]["name"]):continue
        buckets={"with":[],"without":[]}
        for r in history:
            mates=[q for q in boxes.get(r["gid"],[]) if q["team_id"]==tid and norm(q["player"]["name"])==target and str(q["player"]["id"])!=myid]
            if len(mates)!=1:continue
            if val(r,ks) is not None:buckets["with" if mates[0]["played"] else "without"].append(r)
        entry=dict(item)
        for k,b in buckets.items():
            entry[k]={"n":len(b),"minutes":round(statistics.mean(r["minutes"] for r in b),1) if b else None,"stat":round(statistics.mean(val(r,ks) for r in b),1) if b else None,"offense":offense_sample(b)}
        a,b=entry["with"],entry["without"]
        entry["delta_minutes"]=round(b["minutes"]-a["minutes"],1) if min(a["n"],b["n"])>=2 else None
        result.append(entry)
    return result
chart_games = {}
report=[]
for e,g in sorted(pairs,key=lambda q:q[0]["startTime"]):
    ids=[str(g[s]["id"]) for s in ("home","away")]
    past=collections.defaultdict(list)
    candidates=collections.defaultdict(set)
    for tid in ids:
        for h in desired[tid]:
            for r in boxes.get(str(h["id"]),[]):
                if r["team_id"]==tid and r.get("played"):
                    pid=str(r["player"]["id"])
                    candidates[norm(r["player"]["name"])].add((tid,pid))
                    past[tid,pid].append(r)
    rows=[]
    reasons=collections.Counter()
    unmatched=collections.Counter()
    matched_methods=collections.Counter()
    for m in e["markets"]:
        ks=keys.get(m.get("canonicalMarket"))
        if not ks:continue
        if m.get("period")!="FULL_TIME" or m.get("isActive") is not True or m.get("suspended") is not False:continue
        name=(m.get("moreInfo") or {}).get("player")
        identity,match_method=resolve_player(name,candidates)
        selections_count=sum(valid_selection(t) for t in m.get("selections",[]))
        if identity is None:
            reasons["unmatched_player"]+=selections_count
            unmatched[(str(name),match_method)]+=selections_count
            continue
        tid,pid=identity
        matched_methods[match_method]+=selections_count
        history=sorted(past[tid,pid],key=lambda r:r["date"],reverse=True)
        long_data=sample(history,ks)[:20]
        data=long_data[:10]
        if not data:
            reasons["missing_stat:"+m["canonicalMarket"]]+=selections_count;continue
        opp=ids[1] if tid==ids[0] else ids[0]
        side="home" if tid==ids[0] else "away"
        h2h=sample([r for h in h2h_games[str(g["id"])] for r in boxes.get(str(h["id"]),[]) if r.get("played") and r["team_id"]==tid and str(r["player"]["id"])==pid],ks)
        chart_recent = [r["gid"] for _, r in long_data]
        chart_h2h = [[r["gid"], round(r["minutes"], 3)] for _, r in h2h]
        for gid in chart_recent + [gid for gid, _ in chart_h2h]:
            if gid not in chart_games:
                game = needed[gid]
                chart_games[gid] = {"date": game["start"], "home": game["home"]["name"], "away": game["away"]["name"]}
        pos=position(history[0])
        defn=defense(opp,pos,ks)
        reported=[x for x in absence_doc.get("players",[]) if norm(x["team"])==norm(g[side]["name"])]
        availability=grouped_absences(history,tid,reported,pos)
        impacts=impact(history,tid,ks,availability)
        joint=joint_buckets(history,tid,availability,pos)
        offense={"l5":offense_sample(history[:5]),"l10":offense_sample(history[:10]),"l20":offense_sample(history[:20])}
        joint_impact=None
        if joint:
            joint_impact={"players":joint["players"],**{k:{"n":len(b),"offense":offense_sample(b),"minutes":round(statistics.mean(r["minutes"] for r in b),1) if b else None} for k,b in joint["buckets"].items()}}
        same=[(v,r) for v,r in data if r["side"]==side]
        for t in m.get("selections",[]):
            if not valid_selection(t):continue
            parsed=parse_selection(m,t)
            if parsed is None:
                reasons["unparsed_line:"+m["canonicalMarket"]]+=1;continue
            line,plus=parsed
            n=len(data); k=count(data,line,plus); l5=data[:5]; k5=count(l5,line,plus)
            venue_samples={}
            for window in (5,10,20):
                window_data=long_data[:window]
                venue_samples[str(window)]={}
                for loc in ("home","away"):
                    subset=[(v,r) for v,r in window_data if r["side"]==loc]
                    venue_samples[str(window)][loc]=[count(subset,line,plus),len(subset)]
            absence_samples=[]
            for a in impacts:
                if norm(a.get("status","")) not in ("absent","out","forfait"):continue
                target=norm(a["player"])
                buckets={"with":[],"without":[]}
                for v,r in long_data:
                    mates=[q for q in boxes.get(r["gid"],[]) if q["team_id"]==tid and norm(q["player"]["name"])==target]
                    if len(mates)==1:buckets["with" if mates[0]["played"] else "without"].append((v,r))
                if min(map(len,buckets.values()))>=5:
                    absence_samples.append([count(buckets["without"],line,plus),len(buckets["without"])])
            if joint and min(len(sample(b,ks)) for b in joint["buckets"].values())>=5:
                group_without=sample(joint["buckets"]["without"],ks)
                absence_samples=[[count(group_without,line,plus),len(group_without)]]
            row_context={"offense":offense,"joint_impact":joint_impact,"l20_values":[v for v,r in long_data],"l20_minutes":[round(r["minutes"],3) for v,r in long_data],"l20_starters":[r.get("starter") if type(r.get("starter")) is bool else None for v,r in long_data],"l20":[count(long_data,line,plus),len(long_data)],"l20_mean_min":round(statistics.mean(r["minutes"] for v,r in long_data),1),"l20_per36":round(sum(v for v,r in long_data)*36/sum(r["minutes"] for v,r in long_data),1),"venue_samples":venue_samples,"side":side,"absence_index_samples":absence_samples}
            row={"player":name,"team":g[side]["name"],"market":m["canonicalMarket"],"line":line,"direction":"over" if plus else "under","odds":t["odds"],"n":n,"hits":k,"l5":[k5,len(l5)],"values":[v for v,r in data],"mean_min":round(statistics.mean(r["minutes"] for v,r in data),1),"last_min":[round(r["minutes"],1) for v,r in l5],"per36":round(sum(v for v,r in data)*36/sum(r["minutes"] for v,r in data),1),"h2h":[v for v,r in h2h],"same_venue":[count(same,line,plus),len(same)],"gap":round(100*(k/n-1/t["odds"]),1),"position":pos,"defense":defn,"absences":impacts,"availability":next((x["status"] for x in reported if norm(x["player"])==norm(name)),None),"home":[count(sample([r for r in history if r["side"]=="home"],ks),line,plus),len([r for r in history if r["side"]=="home" and val(r,ks) is not None])],"away":[count(sample([r for r in history if r["side"]=="away"],ks),line,plus),len([r for r in history if r["side"]=="away" and val(r,ks) is not None])],"h2h_dates":[r["date"][:10] for v,r in h2h]}
            row.update(row_context)
            row["chart_recent"] = chart_recent
            row["chart_h2h"] = chart_h2h
            row["matched_player"]=history[0]["player"]["name"]
            row["player_match_method"]=match_method
            if m["canonicalMarket"] in binary:
                row["per36"]=None;row["l20_per36"]=None
            row["home"]=venue_samples["10"]["home"];row["away"]=venue_samples["10"]["away"]
            rows.append(row)
    # Deduplicate identical record only; avoid conflicting prices for same selection.
    dedup={}
    for r in rows:
        k=(r["player"],r["market"],r["line"],r["direction"])
        dedup.setdefault(k,[]).append(r)
    reasons["duplicate_or_conflicting"]=sum(len(v)-1 if len({r["odds"] for r in v})==1 else len(v) for v in dedup.values())
    rows=[v[0] for v in dedup.values() if len({r["odds"] for r in v})==1]
    print("UNMATCHED_NAMES",e["home"],e["away"],json.dumps([[name,reason,n] for (name,reason),n in unmatched.items()],ensure_ascii=False),flush=True)
    print("MATCH_METHODS",dict(matched_methods),flush=True)
    result={"match":[e["home"],e["away"]],"time":e["startTime"],"box_count":{g[s]["name"]:sum(str(h["id"]) in boxes for h in desired[str(g[s]["id"])]) for s in ("home","away")},"total_line":total_line(e),"matched":len(rows),"match_methods":dict(matched_methods),"skipped":dict(reasons),"h2h_games":sum(str(h["id"]) in boxes for h in h2h_games[str(g["id"])]),"h2h_requested":len(h2h_games[str(g["id"])]),"rows":rows}
    report.append(result)
    print("MATCH_SUMMARY",json.dumps({k:v for k,v in result.items() if k!="rows"},ensure_ascii=False),flush=True)
if not any(r["matched"] for r in report):raise SystemExit("No usable matched lines")
save({"schema_version":1,"l20_version":1,"market_version":3,"offense_version":1,"market_availability":{k:available[k] for k in keys},"market_unrecognized":{k:v for k,v in available.items() if k.startswith("PLAYER_") and k not in keys},"as_of":now.isoformat(),"date_fr":day,"season":season,"state":"imported","source":"PulseScore / Betclic + SportAPI","stats_requests":calls,"validated_boxes":len(boxes),"needed_boxes":len(needed),"chart_games":chart_games,"matches":report,"scheduled_count":len(today_games),"absence_source":absence_doc.get("source"),"absence_date":absence_doc.get("date_fr")})
