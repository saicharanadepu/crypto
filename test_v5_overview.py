import unittest
import pandas as pd
from v5_overview import summarize

class OverviewTests(unittest.TestCase):
    def test_missing(self):
        d=pd.DataFrame({"Pair":["A","B","C"],"Signal":[None,"NO DATA","unknown"]})
        self.assertEqual(summarize(d)["covered"],0)
    def test_duplicates(self):
        d=pd.DataFrame({"Pair":["A","A","B","C"],"Signal":["WAIT","WAIT","RALLY WATCH","EXIT REVIEW"]})
        self.assertEqual(summarize(d),{"tracked":3,"covered":3,"rally":1,"reversal":0,"exit":1})
    def test_empty(self):
        self.assertEqual(summarize(pd.DataFrame(columns=["Pair","Signal"]))["covered"],0)

if __name__=="__main__": unittest.main()
