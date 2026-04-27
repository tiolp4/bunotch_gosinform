"""storage.py — MongoDB with automatic SQLite fallback."""

import os, json, sqlite3, threading
from pymongo import MongoClient

_backend = None   # 'mongo' | 'sqlite'
_mongo_col = None
_sqlite_lock = threading.Lock()
_DB_PATH = os.path.join(os.path.dirname(__file__), 'buhotch.db')

def _init_sqlite():
    with sqlite3.connect(_DB_PATH) as con:
        con.execute('''CREATE TABLE IF NOT EXISTS reports
                       (id TEXT PRIMARY KEY, data TEXT NOT NULL)''')
        con.commit()

def init_storage(mongo_uri: str, db_name: str) -> str:
    global _backend, _mongo_col
    try:
        c = MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
        c.admin.command('ping')
        _mongo_col = c[db_name]['reports']
        _backend = 'mongo'
    except Exception:
        _init_sqlite()
        _backend = 'sqlite'
    return _backend

def get_backend() -> str:
    return _backend or 'unknown'

def upsert(doc: dict):
    if _backend == 'mongo':
        _mongo_col.replace_one({'_id': doc['_id']}, doc, upsert=True)
    else:
        with _sqlite_lock, sqlite3.connect(_DB_PATH) as con:
            con.execute('INSERT OR REPLACE INTO reports VALUES (?,?)',
                        (doc['_id'], json.dumps(doc, ensure_ascii=False, default=str)))
            con.commit()

def find_one(report_id: str):
    if _backend == 'mongo':
        return _mongo_col.find_one({'_id': report_id})
    with sqlite3.connect(_DB_PATH) as con:
        row = con.execute('SELECT data FROM reports WHERE id=?', (report_id,)).fetchone()
    return json.loads(row[0]) if row else None

def find_many(q: str = '') -> list:
    if _backend == 'mongo':
        filt = {}
        if q:
            filt = {'$or': [
                {'id_faila': {'$regex': q, '$options': 'i'}},
                {'dokument.sv_np.npyul.naimorg': {'$regex': q, '$options': 'i'}},
                {'dokument.sv_np.npyul.innyul':  {'$regex': q, '$options': 'i'}},
            ]}
        return list(_mongo_col.find(filt, {
            'id_faila':1,'vers_prog':1,'vers_form':1,
            'dokument.datadok':1,'dokument.otchetgod':1,'dokument.period':1,
            'dokument.knd':1,'dokument.nomkorr':1,
            'dokument.sv_np.npyul.naimorg':1,
            'dokument.sv_np.npyul.innyul':1,
            'dokument.sv_np.npyul.kpp':1,
        }).sort('dokument.datadok', -1).limit(200))
    else:
        with sqlite3.connect(_DB_PATH) as con:
            rows = con.execute('SELECT data FROM reports ORDER BY id DESC LIMIT 200').fetchall()
        docs = [json.loads(r[0]) for r in rows]
        if q:
            ql = q.lower()
            docs = [d for d in docs if (
                ql in d.get('id_faila','').lower() or
                ql in (d.get('dokument',{}).get('sv_np',{}).get('npyul',{}).get('naimorg','') or '').lower() or
                ql in str(d.get('dokument',{}).get('sv_np',{}).get('npyul',{}).get('innyul',''))
            )]
        return docs

def switch_backend(mongo_uri: str, db_name: str) -> str:
    global _backend, _mongo_col
    _backend = _mongo_col = None
    return init_storage(mongo_uri, db_name)