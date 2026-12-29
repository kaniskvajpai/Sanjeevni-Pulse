"""Retrospective monitoring policy: calibration reference, rolling shift metrics."""
import json
import numpy as np
import pandas as pd
from .data import ROOT
def psi(ref,obs):
    ref=np.asarray(ref,dtype=float);obs=np.asarray(obs,dtype=float)
    edges=np.unique(np.quantile(ref,np.linspace(0,1,6)))
    if len(edges)<3:return 0.0 if np.allclose(ref.mean(),obs.mean()) else float("nan")
    edges[0]=-np.inf;edges[-1]=np.inf
    a=np.histogram(ref,edges)[0]+.5;b=np.histogram(obs,edges)[0]+.5
    a=a/a.sum();b=b/b.sum()
    return float(np.sum((b-a)*np.log(b/a)))
def run():
    out=ROOT/"artifacts";p=pd.read_csv(out/"predictions.csv",parse_dates=["date"]);cal=pd.read_csv(out/"calibration.csv")
    reference={};rows=[]
    for shift,g in cal.groupby("shift"):
        ref_mae=float(abs(g.actual-g.forecast).mean())
        reference[shift]={"mae":ref_mae,"mae_limit":1.25*ref_mae,"coverage_floor_pct":80.0,"psi_limit":.25,"n":len(g)}
    for (period,shift),g in p.groupby(["period","shift"]):
        g=g.sort_values("day").reset_index(drop=True)
        ref=cal[cal["shift"].eq(shift)]
        for i in range(27,len(g)):
            w=g.iloc[i-27:i+1];assert len(w)==28
            err=abs(w.actual-w.forecast)
            ma=float(err.mean());cov=100*float(((w.actual>=w.lower)&(w.actual<=w.upper)).mean())
            shift_psi=psi(ref.lag7,w.lag7)
            why=[]
            t=reference[shift]
            if ma>t["mae_limit"]:why.append("MAE")
            if cov<t["coverage_floor_pct"]:why.append("coverage")
            if np.isfinite(shift_psi) and shift_psi>t["psi_limit"]:why.append("lag7 PSI")
            rows.append({"period":period,"shift":shift,"date":w.date.iloc[-1],"day":int(w.day.iloc[-1]),"window_days":28,"mae":ma,"mae_limit":t["mae_limit"],"coverage_pct":cov,"coverage_floor_pct":t["coverage_floor_pct"],"lag7_psi":shift_psi,"psi_limit":t["psi_limit"],"monitor_flag":bool(why),"flag_reason":", ".join(why) or "within illustrative policy","bias":float((w.forecast-w.actual).mean())})
    m=pd.DataFrame(rows);m.to_csv(out/"monitoring.csv",index=False)
    report={"window_days":28,"policy":"Illustrative thresholds, not clinical alerts; MAE > 125% calibration MAE, central interval coverage <80%, or lag-7 input PSI >0.25. Reference bins learned from calibration (five quantile bins with tail bins; 0.5 pseudocount). Adjacent rolling windows overlap and flags are not independent.","reference":reference,"summary":[{"period":n,"number_of_windows":len(g),"flagged_windows":int(g.monitor_flag.sum()),"flag_pct":100*float(g.monitor_flag.mean()),"mean_rolling_mae":float(g.mae.mean()),"mean_rolling_coverage_pct":float(g.coverage_pct.mean())}for n,g in m.groupby("period")]}
    (out/"monitoring_report.json").write_text(json.dumps(report,indent=2));return report
if __name__=="__main__":print(json.dumps(run(),indent=2))
