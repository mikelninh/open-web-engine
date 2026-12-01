"""Durable bounded single-instance queue. Interrupted work is failed, never blindly retried."""
import json, sqlite3, time, uuid
from pathlib import Path
class QueueFull(Exception): pass
class JobStore:
    def __init__(self,path,recover=True):
        self.path=str(path); Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        with self.db() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,status TEXT,created REAL,result TEXT)')
            c.execute('CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,job TEXT,event TEXT)')
            c.execute('CREATE INDEX IF NOT EXISTS event_job ON events(job,seq)')
            if recover:
                c.execute("UPDATE jobs SET status='failed',result=? WHERE status IN ('queued','running')",(json.dumps({'status':'failed','error':'interrupted by service restart'}),))
    def db(self): return sqlite3.connect(self.path,timeout=10)
    def create(self,limit=10,retention=100):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]>=limit: raise QueueFull()
            ids=c.execute("SELECT id FROM jobs WHERE status IN ('succeeded','failed') ORDER BY created DESC LIMIT -1 OFFSET ?",(max(0,retention-limit),)).fetchall()
            for (id,) in ids:
                c.execute('DELETE FROM events WHERE job=?',(id,));c.execute('DELETE FROM jobs WHERE id=?',(id,))
            rid=uuid.uuid4().hex;c.execute('INSERT INTO jobs VALUES(?,?,?,NULL)',(rid,'queued',time.time()));return rid
    def start(self,rid):
        with self.db() as c: c.execute("UPDATE jobs SET status='running' WHERE id=?",(rid,))
    def event(self,rid,e):
        with self.db() as c: c.execute('INSERT INTO events(job,event) VALUES(?,?)',(rid,json.dumps(e)))
    def finish(self,rid,r):
        with self.db() as c: c.execute('UPDATE jobs SET status=?,result=? WHERE id=?',(r['status'],json.dumps(r),rid))
    def get(self,rid):
        with self.db() as c:
            r=c.execute('SELECT status,result FROM jobs WHERE id=?',(rid,)).fetchone()
            if not r:return None
            events=[json.loads(x[0]) for x in c.execute('SELECT event FROM events WHERE job=? ORDER BY seq',(rid,))]
            return {'id':rid,'status':r[0],'events':events,'result':json.loads(r[1]) if r[1] else None}
    def list(self,limit=30):
        with self.db() as c:
            return [dict(zip(('id','status','created'),r)) for r in c.execute('SELECT id,status,created FROM jobs ORDER BY created DESC LIMIT ?',(limit,))]
