import base64,gzip,json,re,sqlite3,unittest,itertools
import numpy as np
import pandas as pd
from src.data import ROOT,SHIFTS,HOURS,load
from src.forecast import features,FEATURES
from src.ingest import run as ingest
from src.optimize import optimize,compare_day,baseline,allocations
from src.planning import scenario
from src.monitor import psi
from src.replay import run as replay
class V2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=ROOT/"artifacts";cls.r=json.loads((cls.a/"report.json").read_text())
        cls.p=pd.read_csv(cls.a/"predictions.csv")
    def test_hashes(self):self.assertEqual(len(ingest(True)["sha256"]),4)
    def test_development_only(self):
        c=pd.read_csv(self.a/"rolling_cv.csv")
        self.assertEqual(c.fold.nunique(),3);self.assertEqual(c.model.nunique(),6)
        self.assertTrue((c.train_end<c.valid_start).all())
        self.assertTrue((c.valid_end<self.r["splits"]["calibration"]["first_index"]).all())
        self.assertLess(self.r["splits"]["calibration"]["last_index"],self.r["splits"]["test"]["first_index"])
    def test_intervals(self):
        p=self.p;self.assertTrue((p.lower<=p.forecast).all() and (p.forecast<=p.upper).all())
        for n,g in p.groupby("period"):
            r=self.r["periods"][n]["model"]
            self.assertAlmostEqual(r["mae"],abs(g.actual-g.forecast).mean(),places=9)
            self.assertAlmostEqual(r["interval_coverage_pct"],100*((g.actual>=g.lower)&(g.actual<=g.upper)).mean(),places=9)
    def test_optimizer_exact(self):
        demand=dict(zip(SHIFTS,[120,80,90]));budget=72
        opt,h=optimize(demand,budget,16,.8,0,1,5)
        def objective(s):
            r=scenario(demand,s,16,.8,0)
            return (int(r.end_backlog.sum()),int(r.end_backlog.iloc[-1]),sum(HOURS[k]*s[k]for k in SHIFTS))
        feasible=[dict(zip(SHIFTS,v))for v in itertools.product(range(1,6),repeat=3)if sum(HOURS[k]*x for k,x in zip(SHIFTS,v))<=budget]
        self.assertEqual(objective(opt),min(map(objective,feasible)));self.assertLessEqual(h,budget)
    def test_optimizer_no_actual_leakage(self):
        fc=dict.fromkeys(SHIFTS,100)
        a=compare_day(dict.fromkeys(SHIFTS,200),fc);b=compare_day(dict.fromkeys(SHIFTS,0),fc)
        for s in SHIFTS:self.assertEqual(a["optimized_"+s],b["optimized_"+s])
    def test_replay(self):
        for day in [1162,2226]:
            g=self.p[self.p.day.eq(day)].set_index("shift")
            for row in replay(day)["predictions"]:
                for field in ["forecast","lower","upper"]:
                    self.assertAlmostEqual(row[field],g.loc[row["shift"],field],places=7)
    def test_psi_same(self):self.assertAlmostEqual(psi(np.arange(100),np.arange(100)),0)
    def test_monitoring_temporal(self):
        m=pd.read_csv(self.a/"monitoring.csv")
        self.assertTrue(m.window_days.eq(28).all());self.assertEqual(len(m),1944)
        p=self.p
        for (period,shift),g in m.groupby(["period","shift"]):
            actual=p[(p.period==period)&(p["shift"]==shift)].sort_values("day")
            self.assertEqual(g.day.min(),actual.day.iloc[27])
    def test_warehouse(self):
        with sqlite3.connect(ROOT/"warehouse/sanjeevni.sqlite")as con:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertFalse(con.execute("PRAGMA foreign_key_check").fetchall())
            self.assertEqual(con.execute("SELECT SUM(arrivals) FROM fact_arrivals").fetchone()[0],514048)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM fact_forecast").fetchone()[0],2106)
            r=con.execute("SELECT avg(abs_error) FROM fact_forecast WHERE period='pre-pandemic holdout'").fetchone()[0]
            self.assertAlmostEqual(r,self.r["periods"]["pre-pandemic holdout"]["model"]["mae"],places=9)
    def test_powerbi_embeds_exact_warehouse_and_valid_fields(self):
        from src.build_powerbi import TABLES,R,M
        model=json.loads((M/"model.bim").read_text())["model"]
        fields={t["name"]:{"columns":set(c["name"]for c in t["columns"]),"measures":set(m["name"]for m in t.get("measures",[]))}for t in model["tables"]}
        for f,t in TABLES.items():
            q=next(x for x in model["tables"] if x["name"]==t)["partitions"][0]["source"]["expression"][1]
            b64="".join(re.findall(r'"([A-Za-z0-9+/=]+)"',q))
            self.assertEqual(gzip.decompress(base64.b64decode(b64)),(ROOT/"warehouse"/(f+".csv")).read_bytes())
        for rel in model["relationships"]:
            self.assertIn(rel["fromColumn"],fields[rel["fromTable"]]["columns"]);self.assertIn(rel["toColumn"],fields[rel["toTable"]]["columns"])
        for path in (R/"definition/pages").glob("*/visuals/*/visual.json"):
            v=json.loads(path.read_text())
            for role in v["visual"]["query"]["queryState"].values():
                for p in role["projections"]:
                    kind,f=next(iter(p["field"].items()));t=f["Expression"]["SourceRef"]["Entity"]
                    self.assertIn(f["Property"],fields[t]["measures" if kind=="Measure" else "columns"])
if __name__=="__main__":unittest.main()
