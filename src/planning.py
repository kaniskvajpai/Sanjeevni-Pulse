"""Illustrative administrative check-in workload, not real hospital staffing guidance."""
import math
import pandas as pd
from .data import SHIFTS,HOURS
def scenario(arrivals,agents,minutes_per_visit=12,productive_fraction=.8,initial_backlog=0):
    if not 0<productive_fraction<=1 or minutes_per_visit<=0 or initial_backlog<0:raise ValueError('Invalid workload assumptions')
    backlog=int(initial_backlog);rows=[]
    for shift in SHIFTS:
        demand=math.ceil(float(arrivals[shift]))
        n=int(agents[shift])
        if demand<0 or n<0:raise ValueError('Nonnegative demand and stations required')
        capacity=math.floor(n*HOURS[shift]*60*productive_fraction/minutes_per_visit)
        start=backlog; processed=min(start+demand,capacity);backlog=start+demand-processed
        rows.append(dict(shift=shift,arrivals=demand,stations=n,start_backlog=start,capacity=capacity,processed=processed,end_backlog=backlog))
    return pd.DataFrame(rows)
