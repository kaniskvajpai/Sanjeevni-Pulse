"""Time-ordered, one-day ahead shift forecast with distinct calibration holdout."""
import json
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor,RandomForestRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from .data import ROOT,SHIFTS,load
LAGS=[1,7,14,21,28]
FEATURES=[*[f'lag{x}' for x in LAGS],'mean7','mean28','sameweekday4','weekday_sin','weekday_cos','year_sin','year_cos',*[f'is_{s}' for s in SHIFTS]]
def features(long):
    # Reindex separately through exact calendar day numbers: no bridge over excluded pandemic days.
    wide=long.pivot(index='day',columns='shift',values='arrivals')
    wide=wide.reindex(range(wide.index.min(),wide.index.max()+1))
    f=wide.stack(future_stack=True).rename('arrivals').rename_axis(['day','shift']).reset_index().sort_values(['shift','day'])
    by=f.groupby('shift').arrivals
    for l in LAGS: f[f'lag{l}']=by.shift(l)
    for n in [7,28]: f[f'mean{n}']=by.transform(lambda v:v.shift(1).rolling(n,min_periods=n).mean())
    f['sameweekday4']=f[[f'lag{n}' for n in [7,14,21,28]]].mean(axis=1,skipna=False)
    f=f.merge(long[['day','shift','date','source_split']],on=['day','shift'],how='inner')
    week=f.date.dt.dayofweek; year=f.date.dt.dayofyear
    f['weekday_sin']=np.sin(2*np.pi*week/7);f['weekday_cos']=np.cos(2*np.pi*week/7)
    f['year_sin']=np.sin(2*np.pi*year/365.25);f['year_cos']=np.cos(2*np.pi*year/365.25)
    for s in SHIFTS:f[f'is_{s}']=f['shift'].eq(s).astype(int)
    return f.dropna(subset=FEATURES).sort_values(['day','shift']).reset_index(drop=True)
def make_model(name):
    if name=='ridge':return make_pipeline(StandardScaler(),Ridge(alpha=8))
    if name=='hist_gradient_boost':return HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=12,learning_rate=.05,l2_regularization=2,early_stopping=False,random_state=42)
    if name=='random_forest':return RandomForestRegressor(n_estimators=150,max_depth=9,min_samples_leaf=8,n_jobs=2,random_state=42)
    return None
def fit(name,data):
    m=make_model(name)
    return m.fit(data[FEATURES],data.arrivals) if m is not None else None
def predict(name,model,data):
    if name=='last_week':p=data.lag7
    elif name=='weekday_mean4':p=data.sameweekday4
    else:p=model.predict(data[FEATURES])
    return np.maximum(0,np.asarray(p))
def metrics(y,p,upper=None):
    y=np.asarray(y);p=np.asarray(p)
    r={'mae':float(np.mean(abs(p-y))),'rmse':float(np.sqrt(np.mean((p-y)**2))),'wape_pct':float(100*np.sum(abs(p-y))/np.sum(y)),'bias':float(np.mean(p-y)),'n':len(y)}
    if upper is not None:r['upper_coverage_pct']=float(100*np.mean(y<=upper))
    return r
def run():
    hist,audit=load(); f=features(hist)
    tr=f[f.source_split.eq('train')]
    va=f[f.source_split.eq('validation')]; split=int(va.day.max())-119
    sel=va[va.day<split];cal=va[va.day>=split]
    te=f[f.source_split.eq('test')];post=f[f.source_split.eq('post')]
    assert tr.day.max()<sel.day.min()<=sel.day.max()<cal.day.min()<te.day.min()<post.day.min()
    candidates=['last_week','weekday_mean4','ridge','hist_gradient_boost','random_forest']
    result={name:metrics(sel.arrivals,predict(name,fit(name,tr),sel)) for name in candidates}
    winner=min(result,key=lambda n:result[n]['mae'])
    dev=pd.concat([tr,sel]); m=fit(winner,dev)
    ca=cal.copy();ca['residual']=ca.arrivals-predict(winner,m,ca)
    # One-sided empirical 90th percentile per shift; not a guaranteed probabilistic interval.
    padding=ca.groupby('shift').residual.quantile(.90,interpolation='higher').clip(lower=0).to_dict()
    def evalset(rows,label):
        p=rows[['day','date','shift','arrivals']].copy().rename(columns={'arrivals':'actual'})
        p['period']=label
        p['baseline']=predict('last_week',None,rows)
        p['forecast']=predict(winner,m,rows)
        p['upper']=p.forecast+p['shift'].map(padding)
        return p
    pre=evalset(te,'pre-pandemic holdout');after=evalset(post,'2022 stress test')
    rep={'data_audit':audit,'selected':winner,'selection_metrics':result,'calibration_padding':padding,'splits':{n:{'days':int(d.day.nunique()),'first_index':int(d.day.min()),'last_index':int(d.day.max()),'rows':len(d)} for n,d in [('train',tr),('selection',sel),('calibration',cal),('test',te),('post',post)]},'periods':{}}
    for p in [pre,after]:
        label=p.period.iloc[0]
        rep['periods'][label]={'model':metrics(p.actual,p.forecast,p.upper),'baseline':metrics(p.actual,p.baseline),'by_shift':{s:metrics(g.actual,g.forecast,g.upper) for s,g in p.groupby('shift')}}
    out=ROOT/'artifacts_v1';out.mkdir(exist_ok=True)
    hist.to_csv(out/'history.csv',index=False)
    pd.concat([pre,after]).to_csv(out/'predictions.csv',index=False)
    (out/'report.json').write_text(json.dumps(rep,indent=2))
    return rep
if __name__=='__main__':print(json.dumps(run(),indent=2))
