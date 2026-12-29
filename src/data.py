"""Load published aggregate ED shift counts; validate and expose source gaps."""
from pathlib import Path
import hashlib
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/raw'
SHIFTS=['morning','afternoon','night']
HOURS={'morning':7,'afternoon':6,'night':11}
ORIGIN=pd.Timestamp('2015-12-26')
FILES={'train':'Y_train.csv','validation':'Y_validation.csv','test':'Y_test.csv','post':'Y_post-covid.csv'}
def load():
    frames=[]
    for split,name in FILES.items():
        p=RAW/name
        d=pd.read_csv(p)
        assert d.day.is_unique and d.day.diff().dropna().eq(1).all()
        cols=['total_'+s for s in SHIFTS]
        assert d[cols].notna().all().all() and d[cols].ge(0).all().all()
        d['source_split']=split
        d['consistent']=True
        for s in SHIFTS:
            d['consistent'] &= (d['total_'+s]>0)&(d['total_'+s]==sum(d[r+'_'+s] for r in ['low','medium','high']))
        d['consistent'] &= d[cols].sum(axis=1).eq(d[['total_low','total_medium','total_high']].sum(axis=1))
        frames.append(d[['day','source_split','consistent']+cols])
    days=pd.concat(frames,ignore_index=True)
    assert days.day.is_unique and days.day.is_monotonic_increasing
    last_bad=int(days.loc[~days.consistent,'day'].max())
    days['accepted']=days.consistent & (days.day>last_bad)
    days['date']=ORIGIN+pd.to_timedelta(days.day,unit='D')
    clean=days[days.accepted].copy()
    long=clean.melt(id_vars=['day','date','source_split'],value_vars=['total_'+s for s in SHIFTS],var_name='shift',value_name='arrivals')
    long['shift']=long['shift'].str.replace('total_','',regex=False)
    long['hours']=long['shift'].map(HOURS)
    long['arrivals_per_hour']=long.arrivals/long.hours
    long=long.sort_values(['date','shift']).reset_index(drop=True)
    audit={'source_days':len(days),'inconsistent_days':int((~days.consistent).sum()),'discarded_early_days':int((~days.accepted).sum()),'last_inconsistent_day_index':last_bad,'accepted_days':len(clean),'accepted_arrivals':int(long.arrivals.sum()),'source_sha256':{n:hashlib.sha256((RAW/n).read_bytes()).hexdigest() for n in FILES.values()},'pre_days':int(clean.source_split.ne('post').sum()),'post_days':int(clean.source_split.eq('post').sum())}
    return long,audit
