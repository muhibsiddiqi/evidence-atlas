import assert from 'node:assert/strict'
import fixture from './handbook.mjs'
import {ask,createLibrary} from './engine.mjs'
const docs=fixture.map((d,i)=>({...d,id:String(i)}))
const cases=[
 ['How soon must a priority one incident be acknowledged?','15 minutes'],
 ['What is the refund request window?','30 calendar days'],
 ['How long are operational audit logs retained?','180 days'],
 ['When must a release be rolled back?','2 percent'],
 ['When does vendor access expire?','90 days']
]
for (const [q,expected] of cases) {
 const r=ask(docs,q)
 assert.ok(r.answer.includes(expected),q)
 for (const c of r.citations) assert.ok(docs.some(d=>d.title===c.title && d.text.replace(/\s+/g,' ').includes(c.quote)))
}
assert.ok(ask(docs,'What is the capital of Mars?').abstained)
const data=new Map()
const l=createLibrary({getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)},fixture)
assert.equal((await l.request('demo','POST')).added,5)
assert.equal((await l.request('demo','POST')).added,0)
const {id}=await l.request('documents','POST',{title:'Shipping',text:'Orders ship within seven business days after confirmation.'})
assert.ok((await l.request('ask','POST',{query:'When do orders ship?'})).answer.includes('seven business days'))
await l.request('documents/'+id,'DELETE')
assert.equal((await l.request('documents')).length,5)
console.log('Evidence Atlas browser retrieval and library tests passed')
