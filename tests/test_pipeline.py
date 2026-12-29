import unittest
import pandas as pd
from src.data import load,SHIFTS
from src.forecast import features,FEATURES
from src.planning import scenario
class Tests(unittest.TestCase):
    def test_data(self):
        d,a=load();self.assertEqual(a['accepted_days'],1505);self.assertEqual(d.arrivals.sum(),514048);self.assertEqual(a['inconsistent_days'],256)
    def test_gap(self):
        d,_=load();f=features(d); self.assertEqual(f[f.source_split.eq('post')].day.min(),2226)
    def test_no_same_day_leak(self):
        d,_=load();f=features(d);cut=820
        d.loc[d.day>=cut,'arrivals']+=1000
        g=features(d)
        pd.testing.assert_frame_equal(f.loc[f.day<=cut,FEATURES].reset_index(drop=True),g.loc[g.day<=cut,FEATURES].reset_index(drop=True))
    def test_conservation(self):
        s=scenario(dict.fromkeys(SHIFTS,100),dict.fromkeys(SHIFTS,2),12,.8,10)
        self.assertEqual(10+int(s.arrivals.sum()),int(s.processed.sum()+s.end_backlog.iloc[-1]))
        self.assertTrue((s.processed<=s.capacity).all())
    def test_zero_capacity(self):
        s=scenario(dict.fromkeys(SHIFTS,20),dict.fromkeys(SHIFTS,0));self.assertEqual(s.end_backlog.iloc[-1],60)
if __name__=='__main__':unittest.main()
