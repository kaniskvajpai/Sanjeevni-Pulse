"""Inference from the versioned local, trusted benchmark artifact."""
import argparse,json
import joblib
import numpy as np
from .data import ROOT,load,SHIFTS
from .forecast import features,FEATURES
from .benchmark import predict

def run(day):
    # Only load the artifact produced by this project's pipeline; never load arbitrary uploads.
    bundle=joblib.load(ROOT/"artifacts/model_v2.joblib")
    if bundle["version"]!="2.0" or bundle["features"]!=FEATURES:raise ValueError("Artifact contract mismatch")
    if day<1162:raise ValueError("Replay only an out-of-time test day.")
    hist,_=load()
    # Create the prediction-day rows with target masked, without passing them into features() as NaN.
    # features() drops rows only for missing predictors, not target; preserve metadata.
    hist=hist[hist.day<=day].copy();hist.loc[hist.day.eq(day),"arrivals"]=np.nan
    f=features(hist)
    d=f[f.day.eq(day)].copy()
    if len(d)!=3:raise ValueError("No three-shift history-supported replay on this day index")
    pr=predict(bundle["winner"],bundle["model"],d)
    a=bundle["quantile_low"].predict(d[FEATURES]);b=bundle["quantile_high"].predict(d[FEATURES])
    pad=d["shift"].map(bundle["padding"]).to_numpy()
    d["forecast"]=pr;d["lower"]=np.maximum(0,np.minimum.reduce([a,b,pr])-pad);d["upper"]=np.maximum.reduce([a,b,pr])+pad
    return {"model_version":"2.0","scope":"historical replay, target masked","day_index":day,"model":bundle["winner"],"predictions":d[["shift","forecast","lower","upper"]].to_dict("records")}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--day",type=int,default=1162);print(json.dumps(run(p.parse_args().day),indent=2))
