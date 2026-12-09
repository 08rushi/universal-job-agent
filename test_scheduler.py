import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timedelta
from concurrent.futures import ThreadPoolExecutor
from scheduler import Scheduler,IST
from engine import CONFIG

NOW=datetime(2026,12,10,8,0,tzinfo=IST)
def worker(agent):
    return {"submitted":0,"mode":"dry-run","reserved":[],"errors":[]}

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"jobs.sqlite"
        self.s=Scheduler(self.path)
    def test_time_and_restart(self):
        self.assertEqual(self.s.tick(worker,NOW-timedelta(minutes=1)),[])
        self.assertEqual(len(self.s.tick(worker,NOW+timedelta(hours=4))),3)
        self.assertEqual(Scheduler(self.path).tick(worker,NOW+timedelta(hours=5)),[])
        self.assertEqual(len(self.s.tick(worker,NOW+timedelta(days=1))),3)
    def test_concurrency(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results=list(pool.map(lambda _:Scheduler(self.path).tick(worker,NOW),range(6)))
        self.assertEqual(sum(map(len,results)),3)
        self.assertEqual(len(self.s.history()),3)
    def test_interruption(self):
        def crash(agent):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.s.tick(crash,NOW)
        agent=CONFIG["agents"][0]
        self.assertEqual(self.s.history()[0]["state"],"running")
        self.assertEqual(len(self.s.tick(worker,NOW+timedelta(days=1))),2)
        self.s.acknowledge_interrupted(NOW.date().isoformat(),agent)
        self.assertEqual(len(self.s.tick(worker,NOW+timedelta(days=1))),1)
    def test_failure_partial(self):
        def mixed(agent):
            if agent==CONFIG["agents"][0]:
                raise RuntimeError("private detail")
            if agent==CONFIG["agents"][1]:
                return {**worker(agent),"errors":["source failure"]}
            return {**worker(agent),"submitted":1}
        self.assertEqual([r["state"] for r in self.s.tick(mixed,NOW)],["failed","partial","failed"])
        self.assertEqual(self.s.tick(worker,NOW),[])
        self.assertNotIn("private detail",str(self.s.history()))
    def test_naive_time(self):
        with self.assertRaises(ValueError):
            self.s.tick(worker,NOW.replace(tzinfo=None))
