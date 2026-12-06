import argparse, sqlite3, time, json
from pathlib import Path

def query(path, sql, params=(), limit=1000, seconds=5):
    if not 1<=limit<=10000 or not 0<seconds<=60: raise ValueError('Invalid row or time limit')
    path=Path(path).resolve(strict=True)
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=seconds)
    try:
        db.execute('PRAGMA query_only=ON'); db.execute('PRAGMA trusted_schema=OFF')
        deadline=time.monotonic()+seconds
        db.set_progress_handler(lambda: int(time.monotonic()>deadline),1000)
        allowed={sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_FUNCTION,sqlite3.SQLITE_RECURSIVE}
        blocked_functions={'load_extension','writefile','readfile','fts3_tokenizer','edit'}
        def auth(action,a,b,c,d):
            if action not in allowed or (action==sqlite3.SQLITE_FUNCTION and (b or '').lower() in blocked_functions): return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(auth)
        cur=db.execute(sql,params)
        if not cur.description: raise ValueError('Expected tabular query')
        rows=cur.fetchmany(limit+1)
        return {'columns':[x[0] for x in cur.description],'rows':rows[:limit],'truncated':len(rows)>limit}
    finally: db.close()

def main():
    p=argparse.ArgumentParser(description='Bounded read-only SQLite query for trusted local databases and reviewed SQL.'); p.add_argument('database'); p.add_argument('sql_file',type=Path); p.add_argument('--params',default='[]'); p.add_argument('--limit',type=int,default=1000); p.add_argument('--seconds',type=float,default=5); a=p.parse_args()
    try: print(json.dumps(query(a.database,a.sql_file.read_text(encoding='utf-8'),json.loads(a.params),a.limit,a.seconds),indent=2,default=str))
    except (OSError,ValueError,sqlite3.Error,TypeError) as e: p.exit(1,f'Error: {e}\n')
if __name__=='__main__': main()
