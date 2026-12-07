"""Read-only Chess.com public archive analysis; no changes to repertoire or FSRS."""
import argparse, datetime as dt, io, json, math, re, time, urllib.request, urllib.error, os, tempfile
from pathlib import Path
from collections import Counter, defaultdict
ROOT=Path(__file__).resolve().parent
API="https://api.chess.com/pub/player/"
def atomic(path,obj):
    path=Path(path)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        json.dump(obj,f,ensure_ascii=False,indent=2)
    try: os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)
def get(url,user):
    if not url.startswith(API): raise ValueError("Unexpected API URL")
    for attempt in range(4):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":f"PersonalOpeningTrainer/0.22 (username: {user})","Accept":"application/json"})
            with urllib.request.urlopen(req,timeout=45) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429,500,502,503,504) or attempt==3: raise
            delay=e.headers.get("Retry-After","")
            time.sleep(max(60 if e.code==429 else 5*(attempt+1),int(delay) if delay.isdigit() else 0))
        except (TimeoutError,urllib.error.URLError):
            if attempt==3: raise
            time.sleep(5*(attempt+1))
def eligible(g):
    return g.get("rated") is True and g.get("rules")=="chess" and g.get("time_class")=="rapid" and g.get("time_control") in ("600","600+0")
def fen4(b):return " ".join(b.fen().split()[:4])
def fen5(b):return " ".join(b.fen().split()[:5])
def pack_index(pack):
    index={}
    for color in ("white","black"):
        def walk(node,ply):
            if ply%2==(1 if color=="white" else 0):
                for e in node["moves"]:
                    k=(color,ply," ".join(node["fen"].split()[:5]))
                    if k in index and index[k]!=e["uci"]:raise ValueError(f"Conflicting pack recommendations: {k}: {index[k]} vs {e['uci']}")
                    index[k]=e["uci"]
            for e in node["moves"]:walk(e["position"],ply+1)
        walk(pack[color],1)
    return index
def elapsed(prev,now):
    if prev is None or now is None or not 0<=now<=prev<=600:return None
    return prev-now
def game_start(headers,end):
    # Only explicitly UTC-labelled PGN timestamps; never infer from end time.
    try:
        date=headers.get("UTCDate","")
        clock=headers.get("UTCTime","")
        if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}",date) or not re.fullmatch(r"\d{2}:\d{2}:\d{2}",clock):
            return None
        start=dt.datetime.strptime(date+" "+clock,"%Y.%m.%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
        return int(start) if 0<=end-start<=86400 else None
    except (ValueError,TypeError,OverflowError):
        return None
def analyze(g,user,index,chess):
    game=chess.pgn.read_game(io.StringIO(g["pgn"]))
    if game is None or game.errors or game.board().fen()!=chess.Board().fen():raise ValueError("Invalid or nonstandard PGN")
    color="white" if g["white"]["username"].lower()==user else "black" if g["black"]["username"].lower()==user else None
    if color is None:raise ValueError("Account absent")
    if game.headers.get("White" if color=="white" else "Black","").lower()!=user:raise ValueError("PGN player mismatch")
    b=game.board();clocks={"white":600.,"black":600.};own=0;first=None;prefix=True;last_clock={};rows=[]
    for ply,node in enumerate(game.mainline(),1):
        if ply>30:break
        mover="white" if b.turn else "black";u=node.move.uci();fen=fen4(b);clock=node.clock()
        valid=clock if clock is not None and 0<=clock<=600 else None
        seconds=elapsed(clocks[mover],valid);clocks[mover]=valid
        rec=index.get((color,ply,fen5(b))) if mover==color else None
        if mover==color:
            own+=1
            if own==1:seconds=None # first move excluded, comparable to population clock study
            if prefix and (rec is None or rec!=u):
                first={"ply":ply,"reason":"outside_pack" if rec is None else "different_move"};prefix=False
            if own in (5,10,15):last_clock[str(own)]=valid
        rows.append(dict(ply=ply,fen=fen,fen5=fen5(b),mover=mover,own=mover==color,uci=u,recommended=rec,match=(u==rec if rec is not None else None),seconds=seconds,clock=valid))
        b.push(node.move)
    return dict(id=g.get("uuid") or g["url"],url=g.get("url"),end_time=g["end_time"],start_time=game_start(game.headers,g["end_time"]),color=color,rating=g[color].get("rating"),result=g[color].get("result"),first_own_deviation=first,remaining_clock=last_clock,moves=rows)
def summarize(games,now):
    recent=[g for g in games if now-30*86400<=g["end_time"]<=now]
    own=[m for g in games for m in g["moves"] if m["own"]]
    matched=[m for m in own if m["match"] is not None]
    def stats(xs):
        v=[m["seconds"] for m in xs if m["seconds"] is not None]
        return dict(n=len(v),mean_seconds=sum(v)/len(v) if v else None)
    opp=defaultdict(Counter)
    for g in games:
        for m in g["moves"]:
            if not m["own"]:opp[(g["color"],m["ply"],m["fen"])][m["uci"]]+=1
    return dict(games=len(games),games_last_30_days=len(recent),observed_games_per_day=len(recent)/30,
        recommendation_observations=len(matched),recommendation_matches=sum(m["match"] for m in matched),
        recommendation_match_rate=sum(m["match"] for m in matched)/len(matched) if matched else None,
        matching_clock=stats([m for m in matched if m["match"]]),different_clock=stats([m for m in matched if not m["match"]]),
        outside_pack_clock=stats([m for m in own if m["match"] is None]),
        own_clock_observations=sum(m["seconds"] is not None for m in own),
        remaining_clock={str(i):dict(n=len(v),mean_seconds=sum(v)/len(v) if v else None) for i in (5,10,15) for v in [[g["remaining_clock"][str(i)] for g in games if g["remaining_clock"].get(str(i)) is not None]]},
        results=dict(Counter(g["result"] for g in games)),
        opponent_positions=[dict(color=c,ply=p,fen=f,n=sum(v.values()),counts=dict(v)) for (c,p,f),v in sorted(opp.items())])
def main():
    import chess, chess.pgn
    p=argparse.ArgumentParser();p.add_argument("--username",required=True);p.add_argument("--months",type=int,default=12);p.add_argument("--pack",type=Path,default=ROOT/"utility-v020-pack.json");a=p.parse_args()
    user=a.username.lower()
    if not re.fullmatch(r"[a-z0-9_-]+",user) or not 2<=a.months<=120:raise ValueError("Invalid username or months (2–120)")
    pack=json.loads(a.pack.read_text(encoding="utf-8-sig"))
    if pack.get("pack_version")!=20 or pack.get("time_control")!="600+0":raise ValueError("Expected v0.20 10+0 pack")
    index=pack_index(pack);base=API+user
    now=time.time();current=dt.datetime.fromtimestamp(now,dt.timezone.utc);month_index=current.year*12+current.month-1
    allowed={f"{(month_index-i)//12:04d}/{(month_index-i)%12+1:02d}" for i in range(a.months)}
    archives=get(base+"/games/archives",user)["archives"];time.sleep(1)
    urls=sorted({u for u in archives if u.startswith(base+"/games/") and u[-7:] in allowed})
    games=[];errors=[];seen=set();counts=Counter()
    for url in urls:
        print("Reading",url,flush=True)
        for g in get(url,user)["games"]:
            counts["archive_games"]+=1
            if not eligible(g):continue
            ident=g.get("uuid") or g.get("url")
            if not ident:errors.append({"error":"missing game ID"});continue
            if ident in seen:continue
            seen.add(ident);counts["eligible_unique"]+=1
            try:games.append(analyze(g,user,index,chess))
            except (ValueError,KeyError,TypeError,AttributeError) as e:errors.append({"id":ident,"error":str(e)})
        time.sleep(1)
    stats=get(base+"/stats",user)
    games.sort(key=lambda g:g["end_time"])
    report=dict(schema=1,analyzer_version="0.22",recommendation_key="color,ply,fen5",username=user,time_control="600+0",generated_at=dt.datetime.now(dt.timezone.utc).isoformat(),
      months=a.months,archives=urls,complete=not errors,counts=dict(counts),errors=errors,
      rapid_rating=stats.get("chess_rapid",{}).get("last",{}).get("rating"),
      summary=summarize(games,now),games=games,
      limitations=["Start time is explicit PGN UTCDate/UTCTime only; missing timestamps remain null.","Recommendation match is not proof of recall; no historical FSRS state is joined.","Clock observations are not causal effects; first own move excluded, absent or increasing clocks excluded.","First deviation measures own move only; pack recommendation matching uses FEN5 and ply, opponent statistics retain FEN4.","Recent frequency can be underestimated by API cache delay or parse errors. No rating changes or automatic learning updates."])
    target=ROOT/"personal-game-report-v022.json";atomic(target,report)
    print("Saved",target,"games:",len(games),"errors:",len(errors),flush=True)
if __name__=="__main__":main()
