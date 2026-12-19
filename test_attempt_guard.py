import sqlite3
import unittest
from attempt_guard import ensure_no_attempt

class AttemptGuardTests(unittest.TestCase):
    def test_all_attempt_types_block_any_new_attempt(self):
        for table in ("assisted_attempts","simulated_attempts","live_attempts"):
            with self.subTest(table=table):
                db=sqlite3.connect(":memory:")
                try:
                    db.execute("CREATE TABLE "+table+"(job_key TEXT, state TEXT)")
                    db.execute("INSERT INTO "+table+" VALUES('existing','outcome_unknown')")
                    ensure_no_attempt(db,"new")
                    with self.assertRaises(ValueError):
                        ensure_no_attempt(db,"existing")
                finally:
                    db.close()
