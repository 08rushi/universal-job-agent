"""Shared attempt guard. Call inside the same BEGIN IMMEDIATE transaction as insertion."""
def ensure_no_attempt(conn,key):
    if (conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pilot_approval'").fetchone()
            and conn.execute("SELECT 1 FROM pilot_approval").fetchone()):
        raise ValueError("Pilot handoff already used. Further attempts are blocked.")
    for table in ("assisted_attempts","simulated_attempts","live_attempts"):
        exists=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone()
        if exists and conn.execute("SELECT 1 FROM "+table+" WHERE job_key=?",(key,)).fetchone():
            raise ValueError("Existing attempt requires reconciliation")
