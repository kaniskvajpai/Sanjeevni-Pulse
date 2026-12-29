"""Sanjeevni Pulse: retrospective ED operations dashboard."""
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from src.data import ROOT,SHIFTS,HOURS
from src.planning import scenario
from src.optimize import optimize,baseline,compare_day

st.set_page_config(page_title="Sanjeevni Pulse | Hospital Operations",layout="wide",page_icon="🩺")
COLORS={"morning":"#0B9488","afternoon":"#3B82C8","night":"#7661B6"}
st.markdown("""
<style>
.stApp {background:#F4F8FB;color:#173347}
.stApp [data-testid="stMainBlockContainer"]{max-width:1500px;padding:1.8rem 3rem 3rem}
.stApp [data-testid="stHeader"]{background:rgba(244,248,251,.96)}
.pulse-hero{position:relative;isolation:isolate;overflow:hidden;background:linear-gradient(112deg,#10384B 0%,#0C5F65 64%,#138C86 100%);padding:1.6rem 2rem;border-radius:20px;color:white;box-shadow:0 10px 22px rgba(13,71,82,.12);margin-bottom:1rem}
.pulse-hero:before{content:"";position:absolute;border-radius:50%;width:360px;height:360px;border:36px solid rgba(255,255,255,.06);right:-110px;top:-180px;z-index:-1}
.brand-line{display:flex;align-items:center;gap:12px;margin-bottom:10px}
.brand-icon{width:40px;height:40px;display:grid;place-items:center;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.24);border-radius:12px}
.brand-icon svg{width:26px;height:26px}
.brand-eyebrow{font-family:Manrope,sans-serif;font-weight:800;letter-spacing:.15em;font-size:10px;text-transform:uppercase;color:#B8F1E6}
.pulse-hero h1{font-family:Manrope,sans-serif!important;letter-spacing:-.045em;font-size:2.45rem;line-height:1.13!important;margin:0;padding:0;color:white!important;font-weight:800}
.pulse-hero p{color:#D8EDEB;font-size:.94rem;margin:.35rem 0 .85rem;font-weight:500}
.scope-chip{display:inline-flex;gap:6px;align-items:center;padding:4px 11px;border:1px solid rgba(255,255,255,.28);border-radius:30px;color:#D9FFF5;font-size:.73rem;font-weight:650;background:rgba(255,255,255,.09)}
.scope-dot{height:7px;width:7px;border-radius:100%;background:#5EEAD4;display:inline-block}
[data-testid="stMetric"]{background:white;border:1px solid #DCE8EF;border-radius:15px;padding:15px 17px;box-shadow:0 3px 8px rgba(26,69,84,.045);min-height:112px}
[data-testid="stMetricLabel"] p{color:#526D7C!important;font-weight:650;font-size:.81rem}
[data-testid="stMetricValue"]{font-family:Manrope,sans-serif;font-weight:800!important;color:#183D50;font-size:2rem}
[data-testid="stTab"]{font-weight:650;min-height:47px;color:#526D7C}
[data-baseweb="tab-list"]{gap:20px}
[data-testid="stPlotlyChart"]{background:white;border:1px solid #DCE8EF;padding:6px;border-radius:15px;box-shadow:0 3px 8px rgba(26,69,84,.04)}
[data-testid="stDataFrame"]{border-radius:11px;overflow:hidden}
.section-label{color:#0F766E;font-size:.69rem;font-weight:800;letter-spacing:.12em;text-transform:uppercase;margin:.3rem 0}
.section-title{font-family:Manrope,sans-serif;font-size:1.38rem;font-weight:800;letter-spacing:-.025em;color:#17394D;margin-bottom:0.2rem}
.section-desc{font-size:.86rem;color:#627E8B;margin-bottom:13px}
.insight-card{background:#E9F5F3;border:1px solid #CFE8E3;border-radius:12px;padding:13px 16px;margin:4px 0 17px;color:#184E51;font-size:.88rem}
.pulse-footer{border-top:1px solid #DCE8EF;padding:14px 0 2px;margin-top:24px;color:#607D8B;font-size:.75rem;line-height:1.6}
.pulse-footer a{color:#0F766E}
@media(max-width:700px){.stApp [data-testid="stMainBlockContainer"]{padding:1rem 1rem 2rem}.pulse-hero{padding:1.2rem}.pulse-hero h1{font-size:1.85rem}[data-baseweb="tab-list"]{gap:5px}}
</style>
<div class="pulse-hero">
 <div class="brand-line"><div class="brand-icon"><svg viewBox="0 0 30 30" fill="none" aria-hidden="true"><path d="M2 15h6l3-7 5 15 3-8h9" stroke="#91F7DE" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round"/></svg></div><div class="brand-eyebrow">Healthcare analytics / operations</div></div>
 <h1>Sanjeevni Pulse</h1>
 <p>Emergency department demand &amp; hospital operations intelligence</p>
 <span class="scope-chip"><span class="scope-dot"></span> Historical research demo · Son Espases, Mallorca · v2.0</span>
</div>
""",unsafe_allow_html=True)

@st.cache_data
def inputs():
    a=ROOT/"artifacts"
    return (pd.read_csv(a/"history.csv",parse_dates=["date"]),pd.read_csv(a/"predictions.csv",parse_dates=["date"]),json.loads((a/"report.json").read_text()))
history,pred,rep=inputs()

def section(label,title,desc=""):
    st.markdown(f'<div class="section-label">{label}</div><div class="section-title">{title}</div><div class="section-desc">{desc}</div>',unsafe_allow_html=True)

def style(fig,height=330,legend=True):
    fig.update_layout(template="plotly_white",height=height,font=dict(family="Manrope, Arial, sans-serif",size=12,color="#385667"),
        paper_bgcolor="white",plot_bgcolor="white",margin=dict(l=28,r=22,t=50,b=32),title_font=dict(size=15,color="#17394D"),
        showlegend=legend,legend=dict(orientation="h",yanchor="bottom",y=1.02,x=0),hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(showgrid=False,zeroline=False)
    fig.update_yaxes(gridcolor="#E9F0F5",zeroline=False)
    return fig

a,b,c,d=st.tabs(["  Operations overview  ","  Demand forecast  ","  Capacity optimization  ","  Model monitoring  "])
monitor=pd.read_csv(ROOT/"artifacts/monitoring.csv",parse_dates=["date"])
opt_replay=pd.read_csv(ROOT/"artifacts/optimization_replay.csv",parse_dates=["date"])
opt_report=json.loads((ROOT/"artifacts/optimization_report.json").read_text())
with a:
    section("01 / Demand monitor","Emergency activity","Explore historical visit volumes and workload by shift.")
    pre_mask=history.source_split.ne("post")
    period_filter=st.radio("Historical period",["All available","Pre-pandemic","2022"],horizontal=True)
    f=history if period_filter=="All available" else (history[pre_mask] if period_filter=="Pre-pandemic" else history[~pre_mask])
    daily=f.groupby("date").arrivals.sum()
    k=st.columns(4)
    k[0].metric("Recorded ED visits",f"{f.arrivals.sum():,.0f}")
    k[1].metric("Observed days",f"{daily.size:,}")
    k[2].metric("Average visits / day",f"{daily.mean():.1f}")
    k[3].metric("Peak visits / day",f"{daily.max():,.0f}")
    ag=f.groupby("shift",as_index=False).agg(avg_visits=("arrivals","mean"),avg_visits_hour=("arrivals_per_hour","mean"))
    peak=ag.loc[ag.avg_visits_hour.idxmax()]
    st.markdown(f'<div class="insight-card"><b>Demand insight:</b> {peak["shift"].title()} is the busiest shift by hourly volume, averaging {peak.avg_visits_hour:.1f} visits per clock hour in the selected period.</div>',unsafe_allow_html=True)
    monthly=f.assign(era=f.source_split.map(lambda x:"2022" if x=="post" else "Pre-pandemic")).groupby(["era",pd.Grouper(key="date",freq="MS"),"shift"],as_index=False).arrivals.mean()
    fig=px.line(monthly,x="date",y="arrivals",color="shift",line_group="era",markers=True,
        title="Monthly demand by shift",category_orders={"shift":SHIFTS},color_discrete_map=COLORS,labels={"arrivals":"Mean visits / shift","date":"Month","shift":"Shift"})
    fig.update_traces(line=dict(width=2.3),marker=dict(size=4))
    st.plotly_chart(style(fig,365),width="stretch")
    l,r=st.columns(2)
    l.plotly_chart(style(px.bar(ag,x="shift",y="avg_visits",color="shift",text_auto=".0f",title="Average daily shift volume",category_orders={"shift":SHIFTS},color_discrete_map=COLORS,labels={"shift":"","avg_visits":"Visits / shift"}),300,False),width="stretch")
    r.plotly_chart(style(px.bar(ag,x="shift",y="avg_visits_hour",color="shift",text_auto=".1f",title="Workload intensity per hour",category_orders={"shift":SHIFTS},color_discrete_map=COLORS,labels={"shift":"","avg_visits_hour":"Visits / hour"}),300,False),width="stretch")
    weekday=f.assign(weekday=f.date.dt.day_name()).groupby(["shift","weekday"],as_index=False).arrivals.mean()
    heat=weekday.pivot(index="shift",columns="weekday",values="arrivals").reindex(index=SHIFTS,columns=["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"])
    st.plotly_chart(style(px.imshow(heat,text_auto=".0f",color_continuous_scale=["#DDF4F0","#8BD4C9","#0F766E"],title="Weekday × shift demand heatmap",labels={"color":"Mean visits"}),300),width="stretch")
    st.caption("Source gaps are not interpreted as zero activity. Early inconsistent observations excluded; date labels reconstructed from the published day index.")

with b:
    section("02 / Predictive analytics","Forecast performance","Historical next-day forecasting with independent out-of-time evaluation.")
    l,r=st.columns([1,1])
    period=l.radio("Evaluation period",list(rep["periods"]),horizontal=True)
    selected=r.selectbox("Shift",SHIFTS,format_func=str.title)
    rr=rep["periods"][period];m=rr["model"];base=rr["baseline"];delta=100*(1-m["mae"]/base["mae"])
    k=st.columns(4)
    k[0].metric("MAE / shift",f"{m['mae']:.2f}",f"{delta:.1f}% lower than baseline")
    k[1].metric("Weighted absolute error",f"{m['wape_pct']:.1f}%")
    k[2].metric("90% interval coverage",f"{m['interval_coverage_pct']:.1f}%")
    k[3].metric("Evaluated shifts",f"{m['n']:,}")
    st.caption("LightGBM selected on 3 expanding development folds (near tie with histogram gradient boosting). KPIs cover all shifts; graph reflects selected shift. Historical holdout dates were used in v1 and are not newly blind.")
    p=pred[(pred.period==period)&(pred["shift"]==selected)].sort_values("day")
    fig=go.Figure()
    fig.add_scatter(x=p.date,y=p.upper,name="Calibrated upper",line=dict(color="#73BDB5",width=1))
    fig.add_scatter(x=p.date,y=p.lower,name="Calibrated lower",line=dict(color="#73BDB5",width=1),fill="tonexty",fillcolor="rgba(13,148,136,.13)")
    fig.add_scatter(x=p.date,y=p.forecast,name="Forecast",line=dict(color="#0D9488",width=2.1))
    fig.add_scatter(x=p.date,y=p.actual,name="Actual",line=dict(color="#23415A",width=1.8))
    fig.add_scatter(x=p.date,y=p.baseline,name="Last-week baseline",line=dict(color="#97AFC0",dash="dash"),visible="legendonly")
    fig.update_layout(title=f"{selected.title()} shift · actual vs predicted visits",yaxis_title="ED visits")
    st.plotly_chart(style(fig,390),width="stretch")
    left,right=st.columns([1,1])
    comp=pd.DataFrame([dict(period=n,Model=x["model"]["mae"],Baseline=x["baseline"]["mae"],Weekday_mean=x["weekday_mean4"]["mae"]) for n,x in rep["periods"].items()]).melt("period",var_name="method",value_name="MAE")
    left.plotly_chart(style(px.bar(comp,x="period",y="MAE",color="method",barmode="group",text_auto=".2f",title="Holdout MAE vs baseline",color_discrete_map={"Model":"#0D9488","Baseline":"#A6B8C8","Weekday_mean":"#4589C3"},labels={"period":"","method":""}),315),width="stretch")
    cov=pd.DataFrame([{"period":n,"coverage":x["model"]["interval_coverage_pct"]} for n,x in rep["periods"].items()])
    fig2=px.bar(cov,x="period",y="coverage",text_auto=".1f",title="Central prediction interval coverage",color_discrete_sequence=["#4589C3"],labels={"period":"","coverage":"Coverage (%)"})
    fig2.add_hline(y=90,line_dash="dot",line_color="#B38537",annotation_text="Calibration target")
    fig2.update_yaxes(range=[0,100])
    right.plotly_chart(style(fig2,315,False),width="stretch")
    st.markdown('<div class="insight-card"><b>Model monitoring:</b> Central interval coverage fell from 91.8% to 89.0% in the 2022 stress test, illustrating why models should be monitored after distribution shifts.</div>',unsafe_allow_html=True)
    with st.expander("Detailed validation and shift metrics",expanded=False):
        st.dataframe(pd.DataFrame(rr["by_shift"]).T.round(3),width="stretch")
        st.dataframe(pd.DataFrame(rep["selection_metrics"]).T.sort_values("mean_fold_mae").round(3),width="stretch")
    st.download_button("Export selected shift evaluation",p.to_csv(index=False),"evaluation.csv",icon=":material/download:")
    st.caption("Rolling one-day-ahead historical replay. Separate 5th/95th percentile gradient-boosted models with calibration-only expansion. Temporal dependence means guaranteed future coverage cannot be assumed.")

with c:
    section("03 / Operations research","Budget-constrained workload allocation","Hypothetical administrative check-in tasks · forecast-driven allocation · compare equal budget cap.")
    period=st.selectbox("Historical replay period",pred.period.unique(),key="opt_period")
    summary=opt_report["periods"][period]
    k=st.columns(4)
    k[0].metric("Replay days",summary["days"])
    k[1].metric("Backlog snapshot reduction",f"{summary['reduction_pct']:.1f}%")
    k[2].metric("Baseline closing backlog",f"{summary['baseline_closing_backlog']:,}")
    k[3].metric("Optimized closing backlog",f"{summary['optimized_closing_backlog']:,}")
    st.caption("Fixed illustrative replay: budget cap 96 station-hours/day; 16 minutes/task, 80% productive; reset backlog each day. Sum of shift-end snapshots counts unfinished tasks repeatedly; not unique visits.")
    st.markdown('<div class="insight-card"><b>Trade-off:</b> optimization prioritizes the sum of shift-end backlog snapshots, not closing backlog. Fewer unfinished tasks at shift boundaries can coexist with more remaining at close. No real staffing or wait-time improvement has been measured.</div>',unsafe_allow_html=True)
    hist=opt_replay[opt_replay.period.eq(period)]
    bar=pd.DataFrame({"measure":["Shift-end snapshots","Closing backlog"],"Uniform baseline":[hist.baseline_backlog_snapshots.sum(),hist.baseline_closing_backlog.sum()],"Forecast optimizer":[hist.optimized_backlog_snapshots.sum(),hist.optimized_closing_backlog.sum()]}).melt("measure",var_name="policy",value_name="tasks")
    st.plotly_chart(style(px.bar(bar,x="measure",y="tasks",color="policy",barmode="group",text_auto=True,title="Historical counterfactual replay · hypothetical tasks",color_discrete_map={"Uniform baseline":"#A6B8C8","Forecast optimizer":"#0D9488"},labels={"measure":"","policy":""}),330),width="stretch")
    control,results=st.columns([1,1.7],gap="large")
    pp=pred[pred.period.eq(period)]
    with control:
        st.markdown("#### Explore one day")
        dates=sorted(pp.date.dt.date.unique())
        day=st.selectbox("Historical replay date",dates,index=len(dates)//2)
        g=pp[pp.date.dt.date==day].set_index("shift")
        mode=st.radio("Optimize using",["Point forecast","Calibrated upper"])
        demand=g["forecast" if mode=="Point forecast" else "upper"].to_dict()
        budget=st.slider("Station-hour budget cap",24,240,96,step=24)
        mins=st.number_input("Hypothetical minutes per task",1,60,16)
        frac=st.slider("Productive time (%)",20,100,80)
        back=st.number_input("Initial backlog",0,500,0)
    with results:
        base=baseline(budget);opt,used=optimize(demand,budget,mins,frac/100,back)
        result=compare_day(g.actual.to_dict(),demand,budget,mins,frac/100,back)
        r=st.columns(3)
        r[0].metric("Uniform hours",result["baseline_hours"])
        r[1].metric("Optimized hours",used)
        r[2].metric("Actual replay closing backlog",result["optimized_closing_backlog"])
        comparison=pd.DataFrame({"shift":SHIFTS,"Uniform baseline":[base[s] for s in SHIFTS],"Optimized":[opt[s] for s in SHIFTS],"Historical actual visits":[int(g.loc[s,"actual"]) for s in SHIFTS]})
        st.dataframe(comparison,width="stretch",hide_index=True)
        bs=scenario(g.actual.to_dict(),base,mins,frac/100,back).assign(policy="Uniform baseline")
        os=scenario(g.actual.to_dict(),opt,mins,frac/100,back).assign(policy="Forecast optimizer")
        both=pd.concat([bs,os])
        st.plotly_chart(style(px.bar(both,x="shift",y="end_backlog",color="policy",barmode="group",title="Retrospective end-of-shift backlog",category_orders={"shift":SHIFTS},color_discrete_map={"Uniform baseline":"#A6B8C8","Forecast optimizer":"#0D9488"},labels={"shift":"","end_backlog":"Unfinished tasks"}),315),width="stretch")
        st.caption("Allocation sees forecasts, not actual demand. Actual historical visits are applied only for retrospective outcome comparison; snapshots are not wait-time measurements.")
        st.download_button("Export this scenario",both.to_csv(index=False),"capacity_scenario.csv",icon=":material/download:")
    st.download_button("Export full historical scenario replay",hist.to_csv(index=False),"optimization_replay.csv",icon=":material/download:")
with d:
    section("04 / Model reliability","Model monitoring","28-day historical rolling metrics based on calibration-reference thresholds.")
    l,r=st.columns(2)
    mp=l.selectbox("Monitoring period",monitor.period.unique(),key="mon_period")
    ms=r.selectbox("Monitoring shift",SHIFTS,key="mon_shift",format_func=str.title)
    w=monitor[(monitor.period==mp)&(monitor["shift"]==ms)].sort_values("date")
    last=w.iloc[-1];k=st.columns(4)
    k[0].metric("Latest rolling MAE",f"{last.mae:.2f}")
    k[1].metric("Latest central coverage",f"{last.coverage_pct:.1f}%")
    k[2].metric("Lag-7 population stability",f"{last.lag7_psi:.2f}")
    k[3].metric("Flagged windows",f"{int(w.monitor_flag.sum())}/{len(w)}")
    st.caption("Windows overlap. Flags are illustrative monitoring-policy signals, not operational alerts or causal explanations.")
    for y,lim,title in [("mae","mae_limit","Rolling 28-day MAE"),("coverage_pct","coverage_floor_pct","Rolling interval coverage (%)"),("lag7_psi","psi_limit","Rolling lag-7 feature PSI")]:
        fig=go.Figure()
        fig.add_scatter(x=w.date,y=w[y],name=title,line=dict(color="#0D9488",width=2))
        fig.add_scatter(x=w.date,y=w[lim],name="Illustrative threshold",line=dict(color="#D19B49",dash="dash"))
        fig.update_layout(title=title)
        st.plotly_chart(style(fig,275),width="stretch")
    st.dataframe(w[["date","mae","coverage_pct","lag7_psi","flag_reason"]].tail(14).round(3),width="stretch",hide_index=True)
    st.download_button("Export monitoring windows",w.to_csv(index=False),"monitoring.csv",icon=":material/download:")
    st.caption("Policy: MAE above 125% of calibration MAE; coverage below 80%; or lag-7 PSI above 0.25. Investigate covariate shifts and calibration before any retraining; thresholds are demonstrative.")
st.markdown("""<div class="pulse-footer"><b>Sanjeevni Pulse</b> · Historical, educational operations analytics; no clinical or current capacity recommendations.<br>Data: <a href="https://doi.org/10.1371/journal.pone.0343713" target="_blank">Crisafulli et al., PLOS One (2026)</a> · <a href="https://github.com/complexParide/son_espases" target="_blank">Published aggregate dataset</a> · Full methodology and limitations in project README.</div>""",unsafe_allow_html=True)
