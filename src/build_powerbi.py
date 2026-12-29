"""Generate a portable Power BI Project from verified warehouse exports.
It embeds compressed CSVs in Power Query: no absolute local paths or external access.
"""
import base64,gzip,json,uuid
from pathlib import Path
import pandas as pd
from .data import ROOT
B=ROOT/"bi"/"SanjeevniPulse"
R=B/"SanjeevniPulse.Report";M=B/"SanjeevniPulse.SemanticModel"
NS=uuid.UUID("3a5481e3-12d2-4cb1-9971-c4be66b866be")
def ident(name):return uuid.uuid5(NS,name).hex[:20]
def put(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf-8")
SC="https://developer.microsoft.com/json-schemas/fabric"
TABLES={"dim_date":"DimDate","dim_shift":"DimShift","fact_arrivals":"FactArrivals","fact_forecast":"FactForecast","fact_monitor":"FactMonitor","fact_optimization":"FactOptimization"}
MEAS={
"FactArrivals":[("Recorded Visits","SUM(FactArrivals[arrivals])","#,0"),("Observed Days","DISTINCTCOUNT(FactArrivals[date_key])","#,0"),("Average Visits Per Day","DIVIDE([Recorded Visits],[Observed Days])","0.0"),("Visits Per Clock Hour","DIVIDE([Recorded Visits],SUMX(FactArrivals,RELATED(DimShift[hours])))","0.0"),("Observed Shifts","COUNTROWS(FactArrivals)","#,0")],
"FactForecast":[("MAE","AVERAGE(FactForecast[abs_error])","0.00"),("Last Week MAE","AVERAGE(FactForecast[baseline_abs_error])","0.00"),("Four Week MAE","AVERAGEX(FactForecast,ABS(FactForecast[actual]-FactForecast[strong_baseline]))","0.00"),("MAE Improvement","1-DIVIDE([MAE],[Last Week MAE])","0.0%"),("WAPE","DIVIDE(SUM(FactForecast[abs_error]),SUM(FactForecast[actual]))","0.0%"),("90% Interval Coverage","AVERAGE(FactForecast[covered])","0.0%"),("Forecast Visits","SUM(FactForecast[forecast])","#,0"),("Actual Test Visits","SUM(FactForecast[actual])","#,0"),("Test Shifts","COUNTROWS(FactForecast)","#,0")],
"FactMonitor":[("Flagged Windows","SUM(FactMonitor[flagged])","#,0"),("Rolling Windows","COUNTROWS(FactMonitor)","#,0"),("Flagged Window Rate","DIVIDE([Flagged Windows],[Rolling Windows])","0.0%"),("Mean Rolling MAE","AVERAGE(FactMonitor[mae])","0.00"),("Mean Lag7 PSI","AVERAGE(FactMonitor[lag7_psi])","0.00"),("Mean Rolling Coverage","DIVIDE(AVERAGE(FactMonitor[coverage_pct]),100)","0.0%")],
"FactOptimization":[("Replay Days","COUNTROWS(FactOptimization)","#,0"),("Baseline Backlog Snapshots","SUM(FactOptimization[baseline_backlog_snapshots])","#,0"),("Optimized Backlog Snapshots","SUM(FactOptimization[optimized_backlog_snapshots])","#,0"),("Backlog Snapshot Reduction","1-DIVIDE([Optimized Backlog Snapshots],[Baseline Backlog Snapshots])","0.0%"),("Baseline Closing Backlog","SUM(FactOptimization[baseline_closing_backlog])","#,0"),("Optimized Closing Backlog","SUM(FactOptimization[optimized_closing_backlog])","#,0"),("Baseline Station Hours","SUM(FactOptimization[baseline_hours])","#,0"),("Optimized Station Hours","SUM(FactOptimization[optimized_hours])","#,0")]}
def table(file,name):
    p=ROOT/"warehouse"/(file+".csv");df=pd.read_csv(p)
    cols=[];types=[]
    for col in df.columns:
        typ="int64" if pd.api.types.is_integer_dtype(df[col]) else ("double" if pd.api.types.is_numeric_dtype(df[col]) else "string")
        mt={"int64":"Int64.Type","double":"type number","string":"type text"}[typ]
        if col=="date":typ,mt="dateTime","type date"
        cols.append({"name":col,"dataType":typ,"sourceColumn":col,"summarizeBy":"none",**({"isHidden":True} if col.endswith("_key") else {}),**({"formatString":"yyyy-MM-dd"} if col=="date" else {})})
        types.append('{"'+col+'", '+mt+'}')
    enc=base64.b64encode(gzip.compress(p.read_bytes(),mtime=0)).decode()
    chunks=",".join('"'+enc[i:i+12000]+'"' for i in range(0,len(enc),12000))
    expr=["let",f"    Embedded = Binary.Decompress(Binary.FromText(Text.Combine({{{chunks}}}), BinaryEncoding.Base64), Compression.GZip),",
          f'    Raw = Csv.Document(Embedded, [Delimiter=",", Columns={len(cols)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
          "    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars=true]),",
          '    Typed = Table.TransformColumnTypes(Headers, {'+", ".join(types)+'}, "en-US")',"in","    Typed"]
    return {"name":name,"columns":cols,"measures":[{"name":n,"expression":expr,"formatString":fmt}for n,expr,fmt in MEAS.get(name,[])],"partitions":[{"name":name,"mode":"import","source":{"type":"m","expression":expr}}]}
def field(t,n,measure=True):
    return {"field":{"Measure" if measure else "Column":{"Expression":{"SourceRef":{"Entity":t}},"Property":n}},"queryRef":f"{t}.{n}","nativeQueryRef":n}
def visual(page,key,typ,x,y,w,h,title,query):
    name=ident(page+":"+key)
    obj={"$schema":SC+"/item/report/definition/visualContainer/2.9.0/schema.json","name":name,
          "position":{"x":x,"y":y,"width":w,"height":h,"z":y*10+x,"tabOrder":y*10+x},
          "visual":{"visualType":typ,"query":{"queryState":{k:{"projections":v}for k,v in query.items()}},
                    "visualContainerObjects":{"title":[{"properties":{"show":{"expr":{"Literal":{"Value":"true"}}},"text":{"expr":{"Literal":{"Value":"'"+title.replace("'","''")+"'"}}}}}]}}}
    put(R/"definition/pages"/ident(page)/"visuals"/name/"visual.json",obj)
def page(key,title,cards,slicers,charts):
    put(R/"definition/pages"/ident(key)/"page.json",{"$schema":SC+"/item/report/definition/page/2.1.0/schema.json","name":ident(key),"displayName":title,"displayOption":"FitToPage","height":720,"width":1280})
    # Individual cards prevent crowded multi-card layouts.
    w= (1232-12*(len(cards)-1))//len(cards)
    for i,(t,n) in enumerate(cards):visual(key,f"card{i}","cardVisual",24+i*(w+12),20,w,120,n,{"Data":[field(t,n)]})
    sw=(1232-12*(len(slicers)-1))//len(slicers)
    for i,(t,n,title) in enumerate(slicers):visual(key,f"slicer{i}","slicer",24+i*(sw+12),152,sw,96,title,{"Values":[field(t,n,False)]})
    for i,(typ,title,t,n,metrics) in enumerate(charts):
        if len(charts)==2:x,y,cw,ch=24+i*624,260,608,428
        else:x,y,cw,ch=24+(i%2)*624,260+(i//2)*216,608,208
        visual(key,f"chart{i}",typ,x,y,cw,ch,title,{"Category":[field(t,n,False)],"Y":[field(t2,m)for t2,m in metrics]})
def run():
    tables=[table(f,n)for f,n in TABLES.items()]
    rel=[]
    for t in ["FactArrivals","FactForecast","FactMonitor","FactOptimization"]:
        for dim,col in [("DimDate","date_key"),("DimShift","shift_key")]:
            if t=="FactOptimization" and dim=="DimShift":continue
            rel.append({"name":str(uuid.uuid5(NS,t+dim)),"fromTable":t,"fromColumn":col,"toTable":dim,"toColumn":col,"crossFilteringBehavior":"oneDirection"})
    put(M/"model.bim",{"name":"SanjeevniPulse","compatibilityLevel":1600,"model":{"culture":"en-US","sourceQueryCulture":"en-US","defaultPowerBIDataSourceVersion":"powerBI_V3","dataAccessOptions":{"legacyRedirects":True,"returnErrorValuesAsNull":True},"tables":tables,"relationships":rel,"expressions":[]}})
    put(M/"definition.pbism",{"$schema":SC+"/item/semanticModel/definitionProperties/1.0.0/schema.json","version":"1.0","settings":{"qnaEnabled":False}})
    put(B/"SanjeevniPulse.pbip",{"$schema":SC+"/pbip/pbipProperties/1.0.0/schema.json","version":"1.0","artifacts":[{"report":{"path":"SanjeevniPulse.Report"}}],"settings":{"enableAutoRecovery":True}})
    put(R/"definition.pbir",{"$schema":SC+"/item/report/definitionProperties/2.0.0/schema.json","version":"4.0","datasetReference":{"byPath":{"path":"../SanjeevniPulse.SemanticModel"}}})
    put(R/"definition/version.json",{"$schema":SC+"/item/report/definition/versionMetadata/1.0.0/schema.json","version":"2.0.0"})
    for folder,typ in [(R,"Report"),(M,"SemanticModel")]:put(folder/".platform",{"$schema":SC+"/gitIntegration/platformProperties/2.0.0/schema.json","metadata":{"type":typ,"displayName":"Sanjeevni Pulse 2.0"},"config":{"version":"2.0","logicalId":str(uuid.uuid5(NS,typ))}})
    # Use the installed/exported shared base theme in the packaged project.
    theme="Fluent2-CY26SU10"
    put(R/"definition/report.json",{"$schema":SC+"/item/report/definition/report/3.3.0/schema.json","themeCollection":{"baseTheme":{"name":theme,"reportVersionAtImport":{"visual":"2.11.0","report":"3.4.0","page":"2.3.1"},"type":"SharedResources"}},"resourcePackages":[{"name":"SharedResources","type":"SharedResources","items":[{"name":theme,"path":"BaseThemes/"+theme+".json","type":"BaseTheme"}]}],"settings":{"useStylableVisualContainerHeader":True,"exportDataMode":"AllowSummarized","defaultDrillFilterOtherVisuals":True,"allowChangeFilterTypes":True,"useEnhancedTooltips":True,"useDefaultAggregateDisplayName":True}})
    ds=[("DimDate","year","Year"),("DimShift","shift","Shift")]
    page("demand","Historical demand",[( "FactArrivals",v)for v in ["Recorded Visits","Observed Days","Average Visits Per Day","Visits Per Clock Hour"]],ds,[
      ("lineChart","Monthly recorded visits","DimDate","month_label",[("FactArrivals","Recorded Visits")]),
      ("clusteredBarChart","Visits per clock hour by shift","DimShift","shift",[("FactArrivals","Visits Per Clock Hour")])])
    page("forecast","Forecast reliability",[("FactForecast",v)for v in ["MAE","Last Week MAE","WAPE","90% Interval Coverage"]],[("FactForecast","period","Evaluation period"),("DimShift","shift","Shift")],[
      ("lineChart","Actual and predicted recorded visits","DimDate","month_label",[("FactForecast","Actual Test Visits"),("FactForecast","Forecast Visits")]),
      ("clusteredBarChart","Model and baseline MAE by shift","DimShift","shift",[("FactForecast","MAE"),("FactForecast","Last Week MAE"),("FactForecast","Four Week MAE")])])
    page("monitor","Historical model monitoring",[("FactMonitor",v)for v in ["Mean Rolling MAE","Mean Rolling Coverage","Flagged Windows","Flagged Window Rate"]],[("FactMonitor","period","Evaluation period"),("DimShift","shift","Shift")],[
      ("lineChart","Mean 28-day MAE by month","DimDate","month_label",[("FactMonitor","Mean Rolling MAE")]),
      ("clusteredBarChart","Flagged rolling windows by shift","DimShift","shift",[("FactMonitor","Flagged Windows")])])
    page("scenario","Hypothetical check-in scenarios",[("FactOptimization",v)for v in ["Replay Days","Backlog Snapshot Reduction","Baseline Closing Backlog","Optimized Closing Backlog"]],[("FactOptimization","period","Evaluation period"),("DimDate","year","Year")],[
      ("clusteredBarChart","Sum of backlog snapshots (simulated)","FactOptimization","period",[("FactOptimization","Baseline Backlog Snapshots"),("FactOptimization","Optimized Backlog Snapshots")]),
      ("clusteredBarChart","Closing backlog trade-off (simulated)","FactOptimization","period",[("FactOptimization","Baseline Closing Backlog"),("FactOptimization","Optimized Closing Backlog")])])
    order=[ident(v)for v in ["demand","forecast","monitor","scenario"]]
    put(R/"definition/pages/pages.json",{"$schema":SC+"/item/report/definition/pagesMetadata/1.1.0/schema.json","pageOrder":order,"activePageName":order[0]})
if __name__=="__main__":run()
