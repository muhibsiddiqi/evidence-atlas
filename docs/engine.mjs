const stop = new Set('a an and are as at be by can could did do does for from had has have how i if in is it may of on or our should that the their them then there these they this to was were what when where which who will with would you your'.split(' '))
const tokens = text => (text.toLowerCase().match(/[a-z0-9]+/g) || []).filter(t => !stop.has(t))
function count(words) {
  const result = new Map()
  for (const word of words) result.set(word, (result.get(word) || 0) + 1)
  return result
}
function grams(text) {
  const out = []
  for (const word of text.toLowerCase().trim().split(/\s+/)) {
    const padded = ' ' + word + ' '
    for (let n = 3; n <= 5; n++) {
      if (padded.length < n) continue
      for (let i = 0; i <= padded.length - n; i++) out.push(padded.slice(i,i+n))
    }
  }
  return count(out)
}
function chunks(docs) {
  return docs.flatMap(doc => {
    const words = doc.text.trim().split(/\s+/)
    const result = []
    for (let i=0; i<words.length; i+=95) result.push({id: doc.id + ':' + (result.length+1), doc_id:doc.id, title:doc.title, page:1, text:words.slice(i,i+120).join(' ')})
    return result
  })
}
const round = (n,d=3) => Number(n.toFixed(d))
function cosine(a,b) {
  let dot=0, aa=0, bb=0
  for (const [k,v] of a) { aa+=v*v;dot+=v*(b.get(k)||0) }
  for (const v of b.values()) bb+=v*v
  return dot/(Math.sqrt(aa*bb)||1)
}
export function retrieve(docs,query,limit=5) {
  const all=chunks(docs), terms=new Set(tokens(query)), n=all.length
  if (!n || !terms.size) return []
  const counts=all.map(c=>count(tokens(c.title+' '+c.text)))
  const lengths=counts.map(m=>[...m.values()].reduce((a,b)=>a+b,0)||1)
  const avg=lengths.reduce((a,b)=>a+b,0)/n
  const df=count(counts.flatMap(c=>[...c.keys()]))
  const g=all.map(c=>grams(c.title+' '+c.text)), gd=count(g.flatMap(m=>[...m.keys()]))
  function vec(m) {
    return new Map([...m].filter(([k])=>gd.has(k)).map(([k,v])=>[k,(1+Math.log(v))*(1+Math.log((1+n)/(1+gd.get(k))))]))
  }
  const qv=vec(grams(query))
  const bm=counts.map((tf,i)=>[...terms].reduce((sum,t)=>{
    let f=tf.get(t)||0, freq=df.get(t)||0
    return sum+(f?Math.log(1+(n-freq+.5)/(freq+.5))*f*2.2/(f+1.2*(.25+.75*lengths[i]/avg)):0)
  },0))
  const sim=g.map(m=>cosine(qv,vec(m)))
  const lex=bm.map((_,i)=>i).filter(i=>bm[i]>0).sort((a,b)=>bm[b]-bm[a])
  const chr=sim.map((_,i)=>i).filter(i=>sim[i]>=.055).sort((a,b)=>sim[b]-sim[a])
  const fusion=new Map()
  for (const rank of [lex,chr]) rank.forEach((id,i)=>fusion.set(id,(fusion.get(id)||0)+1/(31+i)))
  const order=[...fusion.keys()].sort((a,b)=>fusion.get(b)-fusion.get(a)||bm[b]-bm[a]||sim[b]-sim[a])
  const seen=new Map(), result=[]
  for (const i of order) {
    const c=all[i], coverage=[...terms].filter(t=>counts[i].has(t)).length/terms.size
    if ((seen.get(c.doc_id)||0)>=2 || (coverage<.12 && sim[i]<.16)) continue
    result.push({chunk:c,score:round(fusion.get(i),5),lexical:round(bm[i]),similarity:round(sim[i]),coverage:round(coverage)})
    seen.set(c.doc_id,(seen.get(c.doc_id)||0)+1)
    if (result.length>=limit) break
  }
  return result
}
export function ask(docs,query) {
  if (typeof query!=='string' || query.trim().length<3 || query.length>600) throw Error('Enter a question between 3 and 600 characters')
  const hits=retrieve(docs,query), q=new Set(tokens(query)), candidates=[]
  for (const h of hits) {
    for (const sentence of h.chunk.text.split(/(?<=[.!?])\s+|\n+/)) {
      if (sentence.trim().length<22) continue
      const terms=new Set(tokens(sentence)), overlap=[...q].filter(t=>terms.has(t)).length/q.size
      if (overlap>=Math.min(.34,2/q.size)) candidates.push({chunk:h.chunk,quote:sentence.trim(),score:overlap+.18*h.similarity+.05*h.coverage})
    }
  }
  candidates.sort((a,b)=>b.score-a.score)
  const selected=[]
  if (candidates[0]?.score>=.20) for (const c of candidates) {
    if (c.score<candidates[0].score*.56 || selected.some(v=>tokens(v.quote).join(' ')===tokens(c.quote).join(' '))) continue
    selected.push(c)
    if (selected.length===3) break
  }
  const citations=selected.map((c,i)=>({number:i+1,title:c.chunk.title,page:c.chunk.page,chunk_id:c.chunk.id,quote:c.quote}))
  return {answer:citations.length?citations.map(c=>c.quote+' ['+c.number+']').join('\n'):'The documents do not contain sufficient matching evidence. Try a more specific question or add the relevant document.',abstained:!citations.length,citations,retrieval:hits.map(({chunk,...rest})=>({...rest,chunk_id:chunk.id,title:chunk.title,page:chunk.page,passage:chunk.text}))}
}
export function createLibrary(storage,fixture) {
  const key='evidence-atlas-demo-v1'
  const read=()=>JSON.parse(storage.getItem(key)||'[]')
  const save=docs=>storage.setItem(key,JSON.stringify(docs))
  function add(title,text) {
    title=(title||'').trim()
    text=(text||'').trim()
    if (!title || title.length>120 || !text || text.length>100000) throw Error('Enter a title and up to 100000 characters of text')
    const docs=read()
    if (docs.some(d=>d.text===text)) throw Error('This text is already indexed')
    if (docs.length>=25) throw Error('Remove a document before adding more')
    const id=crypto.randomUUID()
    save([...docs,{id,title,text}])
    return {id}
  }
  return {
    async request(path,method='GET',body) {
      if (path==='documents' && method==='GET') return read().map(d=>({id:d.id,title:d.title,chunks:chunks([d]).length}))
      if (path==='documents' && method==='POST') return add(body.title,body.text)
      if (path==='demo' && method==='POST') {
        let added=0
        for (const d of fixture) { if (!read().some(x=>x.text===d.text) && read().length<25) {add(d.title,d.text);added++} }
        return {added}
      }
      if (path.startsWith('documents/') && method==='DELETE') {save(read().filter(d=>d.id!==path.split('/')[1])); return {deleted:true}}
      if (path==='ask' && method==='POST') return ask(read(),body.query)
      throw Error('Unknown route')
    }
  }
}
