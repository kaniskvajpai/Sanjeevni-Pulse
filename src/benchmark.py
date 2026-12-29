"""Version 2 benchmark: rolling development folds, fixed evaluation, quantile intervals."""
import json,platform
import numpy as np
import pandas as pd
import sklearn
import joblib
from lightgbm import LGBMRegressor
import lightgbm
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_pinball_loss
from .data import ROOT,SHIFTS,load
from .forecast import features,FEATURES,fit as old_fit,predict as old_predict,metrics
from .ingest import run as ingest
CANDIDATES=["last_week","weekday_mean4","ridge","hist_gradient_boost","random_forest","lightgbm"]
def fit(name,d):
    if name=="lightgbm":
        return LGBMRegressor(n_estimators=140,learning_rate=.04,num_leaves=12,max_depth=5,min_child_samples=20,reg_lambda=2,random_state=42,n_jobs=2,verbosity=-1).fit(d[FEATURES],d.arrivals)
    return old_fit(name,d)
def predict(name,m,d):return old_predict(name,m,d)
def quantile(q,d):
    return HistGradientBoostingRegressor(loss="quantile",quantile=q,max_iter=110,max_leaf_nodes=12,learning_rate=.05,l2_regularization=2,early_stopping=False,random_state=42).fit(d[FEATURES],d.arrivals)
def training_parts(f):
    tr=f[f.source_split.eq("train")]
    va=f[f.source_split.eq("validation")]
    start=int(va.day.max())-119
    sel=va[va.day<start];cal=va[va.day>=start]
    te=f[f.source_split.eq("test")];post=f[f.source_split.eq("post")]
    assert tr.day.max()<sel.day.min()<cal.day.min()<te.day.min()<post.day.min()
    return tr,sel,cal,te,post
def score(y,p,l,u):
    r=metrics(y,p,u)
    y=np.asarray(y);l=np.asarray(l);u=np.asarray(u)
    r.update(interval_coverage_pct=float(100*np.mean((y>=l)&(y<=u))),
             mean_interval_width=float(np.mean(u-l)),upper_pinball=float(mean_pinball_loss(y,u,alpha=.95)),
             lower_pinball=float(mean_pinball_loss(y,l,alpha=.05)))
    return r
def run(offline=True):
    prov=ingest(offline)
    hist,audit=load();f=features(hist)
    tr,sel,cal,te,post=training_parts(f)
    # Select on 3 expanding-origin folds (80,80,85 days), never test.
    folds=np.array_split(np.sort(sel.day.unique()),3)
    fold_rows=[]
    for i,days in enumerate(folds,1):
        train=pd.concat([tr,sel[sel.day<days[0]]])
        val=sel[sel.day.isin(days)]
        for name in CANDIDATES:
            pr=predict(name,fit(name,train),val)
            fold_rows.append({"fold":i,"model":name,"train_end":int(train.day.max()),"valid_start":int(days[0]),"valid_end":int(days[-1]),**metrics(val.arrivals,pr)})
    folds_df=pd.DataFrame(fold_rows)
    summary={name:float(np.average(g.mae,weights=g.n)) for name,g in folds_df.groupby("model")}
    winner=min(CANDIDATES,key=lambda name:summary[name])
    dev=pd.concat([tr,sel]);model=fit(winner,dev)
    lo,hi=quantile(.05,dev),quantile(.95,dev)
    # Non-crossing quantiles with conservative one-sided expansion based only on independent calibration.
    def raw_interval(d):
        a=lo.predict(d[FEATURES]);b=hi.predict(d[FEATURES]);p=predict(winner,model,d)
        return np.maximum(0,np.minimum.reduce([a,b,p])),np.maximum.reduce([a,b,p]),p
    ca=cal[["day","date","shift","arrivals","lag7"]].copy().rename(columns={"arrivals":"actual"})
    ca["raw_lower"],ca["raw_upper"],ca["forecast"]=raw_interval(cal)
    ca["nonconformity"]=np.maximum.reduce([ca.raw_lower-ca.actual,ca.actual-ca.raw_upper,np.zeros(len(ca))])
    # Finite-sample order statistic; exchangeability is not asserted for temporal observations.
    pad={s:float(np.sort(g.nonconformity)[min(len(g)-1,int(np.ceil((len(g)+1)*.9))-1)]) for s,g in ca.groupby("shift")}
    ca["lower"]=(ca.raw_lower-ca["shift"].map(pad)).clip(lower=0)
    ca["upper"]=ca.raw_upper+ca["shift"].map(pad)
    ca["period"]="calibration"
    def evalset(d,name):
        e=d[["day","date","shift","arrivals","lag7"]].rename(columns={"arrivals":"actual"}).copy()
        e["raw_lower"],e["raw_upper"],e["forecast"]=raw_interval(d)
        e["lower"]=(e.raw_lower-e["shift"].map(pad)).clip(lower=0)
        e["upper"]=e.raw_upper+e["shift"].map(pad)
        e["baseline"]=d.lag7.to_numpy();e["weekday_mean4"]=d.sameweekday4.to_numpy()
        e["period"]=name
        assert (e.lower<=e.forecast).all() and (e.forecast<=e.upper).all()
        return e
    rows=[evalset(te,"pre-pandemic holdout"),evalset(post,"2022 stress test")]
    rep={"model_version":"2.0","evaluation_scope":"Historical benchmark reuse: v1 results already seen; v2 choices fixed using development folds only, no independently new test dataset.",
        "provenance":prov,"data_audit":audit,"selected":winner,"selection_metrics":{n:{"mean_fold_mae":m} for n,m in summary.items()},"calibration_padding":pad,
        "splits":{n:{"days":int(d.day.nunique()),"rows":len(d),"first_index":int(d.day.min()),"last_index":int(d.day.max())} for n,d in zip(["train","selection","calibration","test","post"],[tr,sel,cal,te,post])},
        "periods":{},"versions":{"python":platform.python_version(),"sklearn":sklearn.__version__,"lightgbm":lightgbm.__version__,"pandas":pd.__version__,"numpy":np.__version__}}
    for e in rows:
        n=e.period.iloc[0]
        rep["periods"][n]={"model":score(e.actual,e.forecast,e.lower,e.upper),"baseline":metrics(e.actual,e.baseline),"weekday_mean4":metrics(e.actual,e.weekday_mean4),
                           "by_shift":{s:score(g.actual,g.forecast,g.lower,g.upper) for s,g in e.groupby("shift")}}
    a=ROOT/"artifacts";a.mkdir(exist_ok=True)
    hist.to_csv(a/"history.csv",index=False)
    pd.concat(rows,ignore_index=True).to_csv(a/"predictions.csv",index=False)
    ca.to_csv(a/"calibration.csv",index=False)
    folds_df.to_csv(a/"rolling_cv.csv",index=False)
    (a/"report.json").write_text(json.dumps(rep,indent=2))
    joblib.dump({"winner":winner,"model":model,"quantile_low":lo,"quantile_high":hi,"padding":pad,"features":FEATURES,"version":"2.0","source":prov},a/"model_v2.joblib",compress=3)
    return rep
if __name__=="__main__":print(json.dumps(run(),indent=2))
