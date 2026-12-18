import sys, unittest, datetime, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from dispatch import *

class TestDispatch(unittest.TestCase):
    def test_cross_boundary(self):
        pts={'a':(40.75,-74.00001),'b':(40.75,-73.99999),'c':(40.8,-74),'d':None}
        self.assertNotEqual(cell(pts['a'],1000),cell(pts['b'],1000))
        graph,_=neighbors(pts)
        self.assertEqual([x[1] for x in graph['a']],['b'])
        self.assertEqual(graph['d'],[])
        self.assertEqual(graph,neighbors(pts,grid=False)[0])

    def test_random(self):
        r=random.Random(17)
        pts={str(i):(40.70+r.random()*.07,-74.02+r.random()*.08) for i in range(170)}
        for radius in (200,1000,2500):
            self.assertEqual(neighbors(pts,radius)[0],neighbors(pts,radius,False)[0])

    def test_budget(self):
        graph,_=neighbors({'a':(40.75,-74),'b':(40.75,-74.001),'c':(40.75,-74.002)})
        p={'a':-8.75,'b':6.5,'c':5}
        self.assertEqual(dispatch(p,graph,0)[0],[])
        self.assertEqual(dispatch(p,graph,4)[0][0][:3],('a','b',4))
        routes,missing=dispatch(p,graph,20)
        self.assertEqual([r[2] for r in routes],[6,2])
        self.assertEqual(missing[0][:2],('c',3))
        self.assertEqual(score({'a':-8,'b':6,'c':5},routes),3)
        self.assertEqual(score({'a':4,'b':-2,'c':-2},routes),12)

    def test_isolated(self):
        self.assertEqual(dispatch({'x':3},{'x':[]},10),([],[('x',3,'无邻近站')]))

    @unittest.skipUnless(Path('results/forecast.csv').exists(),'full dataset required')
    def test_rolling_and_conservation(self):
        stations,pts,preds,actual=load()
        graph,_=neighbors(pts)
        self.assertEqual(len(preds),44)
        for (day,method),pred in preds.items():
            k=1 if method=='prev' else 4
            past=[actual[str(datetime.date.fromisoformat(day)-datetime.timedelta(weeks=i+1))] for i in range(k)]
            for s,v in pred.items():
                self.assertEqual(v,sum(d[s] for d in past)/k)
            full,_=dispatch(pred,graph,500)
            for budget in (0,50,100,500):
                plan,_=dispatch(pred,graph,budget)
                used=defaultdict(int)
                for a,b,n,d in plan:
                    self.assertLessEqual(d,1000)
                    used[a]-=n
                    used[b]+=n
                self.assertLessEqual(sum(t[2] for t in plan),budget)
                for s,n in used.items():
                    self.assertTrue(n*pred[s]>0 and abs(n)<=abs(pred[s]))
                self.assertEqual(sum(used.values()),0)
                self.assertEqual([t[:2] for t in plan],[t[:2] for t in full[:len(plan)]])
if __name__=='__main__': unittest.main()
