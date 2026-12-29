import sqlite3
import pandas as pd
from .data import ROOT
QUERIES={
'shift_summary':"""SELECT source_split,shift,COUNT(*) AS observed_shifts,SUM(arrivals) AS visits,ROUND(AVG(arrivals),2) AS avg_visits,ROUND(AVG(arrivals_per_hour),2) AS avg_visits_per_hour FROM history GROUP BY source_split,shift""",
'peak_day':"""SELECT date,SUM(arrivals) AS visits FROM history GROUP BY date ORDER BY visits DESC LIMIT 15""",
'monthly':"""SELECT substr(date,1,7) AS month,shift,COUNT(*) AS observed_shifts,SUM(arrivals) AS visits,AVG(arrivals) AS avg_visits_per_shift FROM history GROUP BY month,shift ORDER BY month,shift"""
}
def run():
    out=ROOT/'artifacts'
    with sqlite3.connect(':memory:') as con:
        pd.read_csv(out/'history.csv').to_sql('history',con,index=False)
        for name,sql in QUERIES.items(): pd.read_sql_query(sql,con).to_csv(out/f'sql_{name}.csv',index=False)
if __name__=='__main__':run()
