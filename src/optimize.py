"""Integer workload allocation under hypothetical station-hour budget."""
from functools import lru_cache
import itertools,math,json
import numpy as np
import pandas as pd
from .data import ROOT,SHIFTS,HOURS
from .planning import scenario
@lru_cache(maxsize=32)
def allocations(budget,minimum=1,maximum=12):
    if not (0<=minimum<=maximum<=30 and budget>=minimum*24):raise ValueError("Infeasible station-hour budget")
    a=np.array(list(itertools.product(range(minimum,maximum+1),repeat=3)),dtype=int)
    hours=a@np.array([HOURS[s] for s in SHIFTS])
    keep=hours<=budget
    return a[keep],hours[keep]
def optimize(arrivals,budget,minutes=16,productive=.8,initial_backlog=0,minimum=1,maximum=12):
    if minutes<=0 or not 0<productive<=1 or initial_backlog<0:raise ValueError("Invalid assumptions")
    demand=np.array([math.ceil(float(arrivals[s])) for s in SHIFTS])
    if (demand<0).any():raise ValueError("Negative demand")
    a,hours=allocations(int(budget),minimum,maximum)
    cap=np.floor(a*np.array([HOURS[s] for s in SHIFTS])*60*productive/minutes).astype(int)
    b0=np.maximum(0,initial_backlog+demand[0]-cap[:,0])
    b1=np.maximum(0,b0+demand[1]-cap[:,1])
    b2=np.maximum(0,b1+demand[2]-cap[:,2])
    # Minimize sum of shift-end backlog snapshots, then closing backlog, then hours.
    ix=np.lexsort((a[:,2],a[:,1],a[:,0],hours,b2,b0+b1+b2))[0]
    return dict(zip(SHIFTS,a[ix].tolist())),int(hours[ix])
def baseline(budget):
    return dict.fromkeys(SHIFTS,min(12,int(budget)//24))
def outcome(arrivals,stations,minutes,productive,initial=0):
    sim=scenario(arrivals,stations,minutes,productive,initial)
    return int(sim.end_backlog.sum()),int(sim.end_backlog.iloc[-1]),int(sim.processed.sum())
def compare_day(actual,forecast,budget=96,minutes=16,productive=.8,initial=0):
    base=baseline(budget);opt,hours=optimize(forecast,budget,minutes,productive,initial)
    bh=sum(HOURS[s]*base[s] for s in SHIFTS)
    # Both allocations chosen independently of actual; outcomes calculated afterward.
    b=outcome(actual,base,minutes,productive,initial);o=outcome(actual,opt,minutes,productive,initial)
    return {"baseline_hours":bh,"optimized_hours":hours,"baseline_backlog_snapshots":b[0],"optimized_backlog_snapshots":o[0],"baseline_closing_backlog":b[1],"optimized_closing_backlog":o[1],"baseline_processed":b[2],"optimized_processed":o[2],**{f"baseline_{s}":base[s] for s in SHIFTS},**{f"optimized_{s}":opt[s] for s in SHIFTS}}
def run():
    out=ROOT/"artifacts";p=pd.read_csv(out/"predictions.csv")
    rows=[]
    for (period,day),g in p.groupby(["period","day"]):
        g=g.set_index("shift");x=compare_day(g.actual.to_dict(),g.forecast.to_dict())
        rows.append({"period":period,"day":int(day),"date":g.date.iloc[0],"budget":96,"minutes":16,"productive_fraction":.8,**x})
    df=pd.DataFrame(rows);df.to_csv(out/"optimization_replay.csv",index=False)
    result={"scope":"Independent daily historical simulations, zero starting backlog each day. Uniform baseline four stations/shift (96 station-hours), optimized uses no more than 96; 16 minutes/task, 80% productive. Decisions from forecasts only; applied to observed visit counts after decision. Not clinical staffing, actual waiting time or measured savings.","periods":{}}
    for period,g in df.groupby("period"):
        b=int(g.baseline_backlog_snapshots.sum());o=int(g.optimized_backlog_snapshots.sum())
        result["periods"][period]={"days":len(g),"baseline_backlog_snapshots":b,"optimized_backlog_snapshots":o,"reduction_pct":100*(1-o/b) if b else None,"baseline_closing_backlog":int(g.baseline_closing_backlog.sum()),"optimized_closing_backlog":int(g.optimized_closing_backlog.sum()),"baseline_station_hours":int(g.baseline_hours.sum()),"optimized_station_hours":int(g.optimized_hours.sum()),"days_better":int(g.optimized_backlog_snapshots.lt(g.baseline_backlog_snapshots).sum()),"days_worse":int(g.optimized_backlog_snapshots.gt(g.baseline_backlog_snapshots).sum())}
    (out/"optimization_report.json").write_text(json.dumps(result,indent=2));return result
if __name__=="__main__": print(json.dumps(run(),indent=2))
