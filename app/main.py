import os, pathlib, base64, io, binascii
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from pypdf import PdfReader
from .store import Store,ROOT
from .core import HybridRetriever,answer_question
from .generation import synthesize

class Document(BaseModel):
    title:str=Field(min_length=1,max_length=120)
    text:str|None=Field(default=None,max_length=250000)
    pdf_base64:str|None=Field(default=None,max_length=8000000)
class Question(BaseModel):
    query:str=Field(min_length=3,max_length=600)
    limit:int=Field(default=5,ge=1,le=10)

def create_app(db_path=None):
    store=Store(db_path or os.environ.get("ATLAS_DB",str(ROOT/"atlas.sqlite")))
    app=FastAPI(title="Evidence Atlas",version="1.0.0")
    @app.get("/api/health")
    def health(): return {"status":"ok","documents":len(store.list())}
    @app.get("/api/documents")
    def docs(): return store.list()
    @app.post("/api/demo")
    def demo(): return {"added":store.demo()}
    @app.post("/api/documents",status_code=201)
    def ingest(d:Document):
        if (d.text is None)==(d.pdf_base64 is None): raise HTTPException(422,"Provide exactly one text or PDF input")
        try:
            if d.pdf_base64:
                raw=base64.b64decode(d.pdf_base64,validate=True)
                if len(raw)>5_000_000: raise ValueError("PDF exceeds 5 MB")
                pdf=PdfReader(io.BytesIO(raw))
                if len(pdf.pages)>100: raise ValueError("PDF exceeds 100 pages")
                pages=[page.extract_text() or "" for page in pdf.pages]
                if sum(map(len,pages))>250000: raise ValueError("Extracted text is too large")
            else: pages=[d.text or ""]
            doc_id=store.add(d.title.strip(),pages)
            if doc_id is None: raise HTTPException(409,"This document content is already indexed")
            return {"id":doc_id}
        except HTTPException: raise
        except (ValueError,binascii.Error) as e: raise HTTPException(422,str(e))
        except Exception: raise HTTPException(422,"Unable to extract text from this PDF")
    @app.delete("/api/documents/{doc_id}")
    def remove(doc_id:int):
        if not store.delete(doc_id): raise HTTPException(404,"Document not found")
        return {"deleted":doc_id}
    @app.post("/api/ask")
    def ask(q:Question):
        hits=HybridRetriever(store.chunks()).search(q.query,q.limit)
        ans=synthesize(q.query,answer_question(q.query,hits))
        return {**ans,"retrieval":[{**{k:v for k,v in h.items() if k!="chunk"},"chunk_id":h["chunk"].id,"title":h["chunk"].title,"page":h["chunk"].page,"passage":h["chunk"].text} for h in hits]}
    @app.get("/",include_in_schema=False)
    def home(): return FileResponse(ROOT/"static/index.html")
    app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")
    return app
app=create_app()
