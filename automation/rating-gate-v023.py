"""Read-only rating gate. No network, no active pack changes."""
import argparse,json,statistics,sys
from pathlib import Path
from bisect import bisect_right
ROOT=Path(__file__).resolve().parent
ANCHORS=list(zip([815,905,995,1085,1170,1255,1340,1380,1420,1460,1500,1540,1580,1620,1655,1690,1730,1765,1800,1835,1870,1900,1935,1965,1995,2055,2110,2165,2215,2260,2300,2340,2375,2405,2430],[1290,1360,1425,1490,1555,1615,1680,1710,1740,1765,1795,1825,1850,1880,1905,1935,1960,1990,2015,2040,2065,2090,2115,2140,2165,2215,2260,2310,2355,2400,2445,2490,2530,2575,2615]))
BINS=[0,200,400,600,800,1000,1200,1400,1600,1800,2000,2200,2500]
def convert(r):
    if not ANCHORS[0][0]<=r<=ANCHORS[-1][0]:return None
    i=min(bisect_right([x for x,y in ANCHORS],r)-1,len(ANCHORS)-2)
    x,y=ANCHORS[i];xx,yy=ANCHORS[i+1]
    return y+(r-x)*(yy-y)/(xx-x)
def decide(current,estimate,margin=50):
    if current not in BINS:raise ValueError("Unsupported current bin")
    if estimate is None:return current
    i=BINS.index(current)
    if i+1<len(BINS) and estimate>=BINS[i+1]+margin:
        return max(b for b in BINS if b<=estimate-margin)
    if i>0 and estimate<current-margin:
        return max(b for b in BINS if b<=estimate+margin)
    return current
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--report',type=Path,default=ROOT/'personal-game-report-v022.json')
    p.add_argument('--pack',type=Path,default=ROOT/'utility-v020-pack.json')
    p.add_argument('--margin',type=float,default=50)
    p.add_argument('--band',type=int,choices=BINS)
    a=p.parse_args()
    r=json.loads(a.report.read_text(encoding='utf-8-sig'))
    pack=json.loads(a.pack.read_text(encoding='utf-8-sig'))
    if not r.get('complete') or r.get('time_control')!='600+0' or pack.get('partial') or pack.get('time_control')!='600+0':raise ValueError('Incomplete or incompatible report/pack')
    if not 0<=a.margin<100:raise ValueError('Invalid margin')
    games=sorted(r['games'],key=lambda g:g['end_time'])[-10:]
    ratings=[g['rating'] for g in games if isinstance(g.get('rating'),int)]
    mean=statistics.mean(ratings) if len(ratings)==10 else None
    estimate=convert(mean) if mean is not None else None
    current=pack['lichess_bin'];target=a.band if a.band is not None else decide(current,estimate,a.margin)
    print(json.dumps(dict(current_band=current,target_band=target,latest_rapid=r.get('rapid_rating'),recent_10_10plus0_rating_mean=mean,provisional_blitz_mapping=estimate,manual_override=a.band is not None,change=target!=current,action='keep active pack' if target==current else 'stage new band; do not replace active pack'),indent=2))
if __name__=='__main__':main()
