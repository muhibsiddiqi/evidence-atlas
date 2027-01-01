"""Hybrid retrieval and evidence-grounded answering."""
import re
import math
from collections import Counter
from dataclasses import dataclass
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

STOP = set("a an and are as at be by can could did do does for from had has have how i if in is it may of on or our should that the their them then there these they this to was were what when where which who will with would you your".split())
def tokenize(text):
    return [x for x in re.findall(r"[a-z0-9]+", text.lower()) if x not in STOP]

@dataclass(frozen=True)
class Chunk:
    id: int
    doc_id: int
    title: str
    page: int
    text: str

def split_text(text, size=120, overlap=25):
    if not 0 <= overlap < size:
        raise ValueError("overlap must be smaller than chunk size")
    words = text.split()
    return [" ".join(words[i:i+size]) for i in range(0,len(words),size-overlap) if words[i:i+size]]

def reciprocal_rank_fusion(ranks, k=30):
    scores = Counter()
    for ranking in ranks:
        for pos, idx in enumerate(ranking, 1):
            scores[idx] += 1/(k+pos)
    return scores

class HybridRetriever:
    def __init__(self,chunks):
        self.chunks=list(chunks)
        self.terms=[Counter(tokenize(c.title+' '+c.text)) for c in self.chunks]
        self.lengths=[sum(t.values()) or 1 for t in self.terms]
        self.avg=sum(self.lengths)/max(1,len(self.lengths))
        self.df=Counter(word for terms in self.terms for word in terms)
        self.vectorizer=None
        if self.chunks:
            self.vectorizer=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),min_df=1,sublinear_tf=True)
            self.matrix=self.vectorizer.fit_transform([c.title+' '+c.text for c in self.chunks])

    def search(self, query, limit=5):
        terms=tokenize(query)
        if not terms or not self.chunks: return []
        n=len(self.chunks)
        bm=[]
        for tf, length in zip(self.terms,self.lengths):
            score=0.0
            for word in set(terms):
                f=tf[word]
                if f:
                    idf=math.log(1+(n-self.df[word]+0.5)/(self.df[word]+0.5))
                    score+=idf*f*2.2/(f+1.2*(0.25+0.75*length/self.avg))
            bm.append(score)
        vec=cosine_similarity(self.vectorizer.transform([query]),self.matrix)[0]
        lex=sorted((i for i,v in enumerate(bm) if v>0),key=lambda i:(-bm[i],i))
        sem=sorted((i for i,v in enumerate(vec) if v>=0.055),key=lambda i:(-vec[i],i))
        fusion=reciprocal_rank_fusion([lex,sem])
        ranked=sorted(fusion,key=lambda i:(-fusion[i],-bm[i],-vec[i],i))
        # Prevent one long document from crowding out all other sources.
        selected=[]; counts=Counter()
        for i in ranked:
            coverage=len(set(terms)&set(self.terms[i]))/len(set(terms))
            if counts[self.chunks[i].doc_id]>=2: continue
            if coverage<0.12 and vec[i]<0.16: continue
            selected.append({"chunk":self.chunks[i],"score":round(fusion[i],5),"lexical":round(bm[i],3),"similarity":round(float(vec[i]),3),"coverage":round(coverage,3)})
            counts[self.chunks[i].doc_id]+=1
            if len(selected)>=limit: break
        return selected

def answer_question(query,hits):
    """Select actual sentences from retrieved passages; never invent a claim."""
    q=set(tokenize(query))
    if not q or not hits:
        return {"answer":"I could not find enough evidence in the indexed documents to answer this question.","abstained":True,"citations":[]}
    candidates=[]
    for hit in hits:
        chunk=hit["chunk"]
        sentences=re.split(r"(?<=[.!?])\s+|\n+",chunk.text)
        for sentence in sentences:
            sentence=sentence.strip()
            terms=set(tokenize(sentence))
            if len(sentence)<22 or not terms: continue
            overlap=len(q & terms)/len(q)
            score=overlap+0.18*hit["similarity"]+0.05*hit["coverage"]
            # Exact word overlap anchors the response to the query.
            if overlap>=min(0.34,2/len(q)):
                candidates.append((score,chunk,sentence))
    if not candidates or max(c[0] for c in candidates)<0.20:
        return {"answer":"The documents do not contain sufficient matching evidence. Try a more specific question or add the relevant document.","abstained":True,"citations":[]}
    candidates.sort(key=lambda x:-x[0])
    chosen=[]; seen=set()
    for score,chunk,sentence in candidates:
        signature=" ".join(tokenize(sentence))
        if signature in seen or score<candidates[0][0]*0.56: continue
        chosen.append((chunk,sentence));seen.add(signature)
        if len(chosen)==3: break
    citations=[{"number":i,"title":c.title,"page":c.page,"chunk_id":c.id,"quote":s} for i,(c,s) in enumerate(chosen,1)]
    return {"answer":"\n".join(f"{s} [{i}]" for i,(_,s) in enumerate(chosen,1)),"abstained":False,"citations":citations}
