"""Reproducible retrieval benchmark for the bundled synthetic handbook."""
import json, tempfile, pathlib
from .store import Store
from .core import HybridRetriever, answer_question
CASES=[
 ("How soon must a priority one incident be acknowledged?","Incident response handbook","15 minutes"),
 ("What is the refund request window?","Customer support policy","30 calendar days"),
 ("How long are operational audit logs retained?","Information governance","180 days"),
 ("When must a release be rolled back?","Service release guide","2 percent"),
 ("When does vendor access expire?","Vendor onboarding procedure","90 days"),
 ("What is the capital of Mars?",None,None),
]
def evaluate():
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(pathlib.Path(tmp)/"eval.db");store.demo()
        retriever=HybridRetriever(store.chunks()); rows=[]
        for q,title,expected in CASES:
            hits=retriever.search(q,3); response=answer_question(q,hits)
            rank=next((n for n,h in enumerate(hits,1) if h["chunk"].title==title),0)
            rows.append({"query":q,"target":title,"rank":rank,"answer_match":expected.lower() in response["answer"].lower() if expected else response["abstained"],"abstained":response["abstained"]})
        known=[r for r in rows if r["target"]]
        return {"fixture":"synthetic handbook","cases":len(rows),"recall_at_3":sum(bool(r["rank"]) for r in known)/len(known),"mrr_at_3":sum(1/r["rank"] if r["rank"] else 0 for r in known)/len(known),"answer_match_rate":sum(r["answer_match"] for r in rows)/len(rows),"results":rows}
if __name__=="__main__": print(json.dumps(evaluate(),indent=2))
