import unittest
from v7_quality import assess

class QualityTests(unittest.TestCase):
    def test_quality_gates(self):
        row = dict(source="FRED", observed=100, received=110, status="ok", value=4)
        policy = {"FRED":dict(source="FRED",basis="documented policy",known_at=90,reliability=.8)}
        def check(r=row,p=policy,c=.5,t=120):
            return assess(r,as_of=t,max_age=30,source_policy=p,observation_confidence=c)
        self.assertAlmostEqual(check()["quality_score"],.4)
        self.assertFalse(check(p={})["eligible"])
        self.assertFalse(check(c=None)["eligible"])
        self.assertFalse(check(c=float("nan"))["eligible"])
        self.assertFalse(check(t=131)["eligible"])
        self.assertFalse(check(t=105)["eligible"])
        self.assertFalse(check(r=dict(row,status="conflicting"))["eligible"])
        self.assertFalse(check(r=dict(row,status="unavailable"))["eligible"])
        self.assertFalse(check(p={"FRED":dict(policy["FRED"],known_at=121)})["eligible"])

if __name__ == "__main__":
    unittest.main()
