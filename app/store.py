import sqlite3, pathlib, json, hashlib
from .core import Chunk,split_text
ROOT=pathlib.Path(__file__).resolve().parents[1]

class Store:
    def __init__(self,path):
        self.path=str(path)
        with self.connect() as db:
            db.executescript("CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,title TEXT NOT NULL, digest TEXT UNIQUE NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY,doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,page INTEGER NOT NULL,text TEXT NOT NULL); CREATE INDEX IF NOT EXISTS chunk_doc ON chunks(doc_id);")
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def add(self,title,pages):
        parts=[(i,chunk) for i,page in enumerate(pages,1) for chunk in split_text(page) if len(chunk.strip())>15]
        if not parts: raise ValueError("No usable text found")
        digest=hashlib.sha256("\n".join(pages).encode()).hexdigest()
        with self.connect() as db:
            try:
                cur=db.execute("INSERT INTO documents(title,digest) VALUES(?,?)",(title,digest))
            except sqlite3.IntegrityError:
                return None
            doc_id=cur.lastrowid
            db.executemany("INSERT INTO chunks(doc_id,page,text) VALUES(?,?,?)",[(doc_id,p,t) for p,t in parts])
        return doc_id
    def list(self):
        with self.connect() as db: return [dict(r) for r in db.execute("SELECT d.id,d.title,d.created,COUNT(c.id) AS chunks FROM documents d LEFT JOIN chunks c ON c.doc_id=d.id GROUP BY d.id ORDER BY d.id")]
    def chunks(self):
        with self.connect() as db: return [Chunk(*r) for r in db.execute("SELECT c.id,c.doc_id,d.title,c.page,c.text FROM chunks c JOIN documents d ON d.id=c.doc_id ORDER BY c.id")]
    def delete(self,doc_id):
        with self.connect() as db: return db.execute("DELETE FROM documents WHERE id=?",(doc_id,)).rowcount>0
    def demo(self):
        return sum(self.add(d["title"],[d["text"]]) is not None for d in json.loads((ROOT/"examples/handbook.json").read_text()))
