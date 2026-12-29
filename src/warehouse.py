"""Versioned SQLite star schema and BI-ready extracts."""
import sqlite3,json
import pandas as pd
import numpy as np
from .data import ROOT,SHIFTS,HOURS
DDL="""
PRAGMA foreign_keys=ON;
CREATE TABLE dim_date(date_key INTEGER PRIMARY KEY,date TEXT UNIQUE NOT NULL,year INTEGER,month INTEGER,month_label TEXT,weekday TEXT);
CREATE TABLE dim_shift(shift_key INTEGER PRIMARY KEY,shift TEXT UNIQUE NOT NULL,hours INTEGER CHECK(hours>0));
CREATE TABLE fact_arrivals(date_key INTEGER NOT NULL REFERENCES dim_date(date_key),shift_key INTEGER NOT NULL REFERENCES dim_shift(shift_key),source_split TEXT NOT NULL,arrivals INTEGER CHECK(arrivals>=0),PRIMARY KEY(date_key,shift_key));
CREATE TABLE fact_forecast(date_key INTEGER NOT NULL REFERENCES dim_date(date_key),shift_key INTEGER NOT NULL REFERENCES dim_shift(shift_key),period TEXT NOT NULL,actual INTEGER CHECK(actual>=0),forecast REAL CHECK(forecast>=0),baseline REAL CHECK(baseline>=0),strong_baseline REAL CHECK(strong_baseline>=0),lower REAL CHECK(lower>=0),upper REAL CHECK(upper>=lower),abs_error REAL,baseline_abs_error REAL,covered INTEGER CHECK(covered IN(0,1)),PRIMARY KEY(date_key,shift_key));
CREATE TABLE fact_monitor(date_key INTEGER NOT NULL REFERENCES dim_date(date_key),shift_key INTEGER NOT NULL REFERENCES dim_shift(shift_key),period TEXT NOT NULL,mae REAL,mae_limit REAL,coverage_pct REAL,lag7_psi REAL,flagged INTEGER CHECK(flagged IN(0,1)),flag_reason TEXT,PRIMARY KEY(date_key,shift_key));
CREATE TABLE fact_optimization(date_key INTEGER PRIMARY KEY REFERENCES dim_date(date_key),period TEXT NOT NULL,budget INTEGER,baseline_hours INTEGER,optimized_hours INTEGER,baseline_backlog_snapshots INTEGER,optimized_backlog_snapshots INTEGER,baseline_closing_backlog INTEGER,optimized_closing_backlog INTEGER,baseline_processed INTEGER,optimized_processed INTEGER,CHECK(optimized_hours<=budget),CHECK(baseline_hours<=budget));
CREATE VIEW v_shift_demand AS SELECT d.year,d.month,s.shift,s.hours,COUNT(*) observed_shifts,SUM(a.arrivals) visits,ROUND(AVG(a.arrivals),2) mean_visits,ROUND(SUM(a.arrivals)*1.0/SUM(s.hours),2) visits_per_clock_hour FROM fact_arrivals a JOIN dim_date d USING(date_key) JOIN dim_shift s USING(shift_key) GROUP BY d.year,d.month,s.shift,s.hours;
CREATE VIEW v_forecast_summary AS SELECT f.period,s.shift,COUNT(*) evaluated_shifts,AVG(f.abs_error) mae,AVG(f.baseline_abs_error) baseline_mae,100.0*SUM(f.abs_error)/NULLIF(SUM(f.actual),0) wape_pct,100.0*AVG(f.covered) interval_coverage_pct FROM fact_forecast f JOIN dim_shift s USING(shift_key) GROUP BY f.period,s.shift;
CREATE VIEW v_monitor_summary AS SELECT period,shift_key,COUNT(*) windows,SUM(flagged) flagged_windows,100.0*AVG(flagged) flagged_pct FROM fact_monitor GROUP BY period,shift_key;
CREATE VIEW v_scenario_summary AS SELECT period,COUNT(*) replay_days,SUM(baseline_hours) baseline_hours,SUM(optimized_hours) optimized_hours,SUM(baseline_backlog_snapshots) baseline_backlog,SUM(optimized_backlog_snapshots) optimized_backlog,SUM(baseline_closing_backlog) baseline_closing,SUM(optimized_closing_backlog) optimized_closing FROM fact_optimization GROUP BY period;
"""
def run():
    a=ROOT/"artifacts";out=ROOT/"warehouse";out.mkdir(exist_ok=True)
    h=pd.read_csv(a/"history.csv");p=pd.read_csv(a/"predictions.csv");m=pd.read_csv(a/"monitoring.csv");o=pd.read_csv(a/"optimization_replay.csv")
    dates=pd.DataFrame({"date":sorted(h.date.unique())});dt=pd.to_datetime(dates.date)
    dates["date_key"]=dt.dt.strftime("%Y%m%d").astype(int);dates["year"]=dt.dt.year;dates["month"]=dt.dt.month;dates["month_label"]=dt.dt.strftime("%Y-%m");dates["weekday"]=dt.dt.day_name()
    shifts=pd.DataFrame({"shift":SHIFTS,"shift_key":[1,2,3],"hours":[HOURS[s] for s in SHIFTS]})
    def keys(x,has_shift=True):
        x=x.merge(dates[["date","date_key"]],on="date",validate="many_to_one")
        return x.merge(shifts[["shift","shift_key"]],on="shift",validate="many_to_one") if has_shift else x
    hist=keys(h)[["date_key","shift_key","source_split","arrivals"]]
    f=keys(p).rename(columns={"weekday_mean4":"strong_baseline"});f["abs_error"]=abs(f.actual-f.forecast);f["baseline_abs_error"]=abs(f.actual-f.baseline);f["covered"]=((f.actual>=f.lower)&(f.actual<=f.upper)).astype(int)
    f=f[["date_key","shift_key","period","actual","forecast","baseline","strong_baseline","lower","upper","abs_error","baseline_abs_error","covered"]]
    mon=keys(m).rename(columns={"monitor_flag":"flagged"});mon["flagged"]=mon.flagged.astype(int)
    mon=mon[["date_key","shift_key","period","mae","mae_limit","coverage_pct","lag7_psi","flagged","flag_reason"]]
    op=keys(o,False)[["date_key","period","budget","baseline_hours","optimized_hours","baseline_backlog_snapshots","optimized_backlog_snapshots","baseline_closing_backlog","optimized_closing_backlog","baseline_processed","optimized_processed"]]
    tables={"dim_date":dates[["date_key","date","year","month","month_label","weekday"]],"dim_shift":shifts[["shift_key","shift","hours"]],"fact_arrivals":hist,"fact_forecast":f,"fact_monitor":mon,"fact_optimization":op}
    temp=out/"sanjeevni_build.sqlite"
    if temp.exists():temp.unlink()
    with sqlite3.connect(temp) as con:
        con.executescript(DDL)
        for name,df in tables.items():
            df.to_sql(name,con,if_exists="append",index=False)
            df.to_csv(out/f"{name}.csv",index=False)
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
        assert con.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert con.execute("SELECT SUM(arrivals) FROM fact_arrivals").fetchone()[0]==int(h.arrivals.sum())
        for v in ["v_shift_demand","v_forecast_summary","v_monitor_summary","v_scenario_summary"]:
            pd.read_sql_query(f"SELECT * FROM {v}",con).to_csv(out/f"{v}.csv",index=False)
    temp.replace(out/"sanjeevni.sqlite")
    (out/"schema.sql").write_text(DDL)
    return {k:len(v) for k,v in tables.items()}
if __name__=="__main__":print(json.dumps(run(),indent=2))
