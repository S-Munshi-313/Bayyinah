import {assess} from './model'
import {useState} from 'react'
import type {Card, Data} from './model'

export function Score({value}:{value?:number|null}){
  const [color,label]=value==null?['#595f69','Not assessed']:value>=90?['#781933','Very high']:
    value>=70?['#bd2a32','High']:value>=50?['#ff9e46','Medium']:['#f6d263','Low']
  return <b className="by-score" style={{background:color,color:value!=null&&value<70?'#211a16':'white'}}>
    {value!=null?value+'% / ':''}{label}</b>
}

export function Assessment({card:c,update}:{card:Card;update:(patch:Partial<Card>)=>void}){
  const [score,setScore]=useState(String(c.confidence?.score??''))
  const [reason,setReason]=useState(c.confidence?.reason||'')
  return <details><summary>Assessment / <Score value={c.confidence?.score}/></summary>
    <div className="fields">
      <label><input type="checkbox" checked={!!c.finding} onChange={e=>update({finding:e.target.checked})}/>Include as a finding</label>
      <label>Evidence category<select value={c.category||''} onChange={e=>update({category:e.target.value as Card['category']||null})}>
        <option value="">Unspecified</option><option>POC</option><option>Technical</option></select></label>
      <label>Severity<select value={c.severity||''} onChange={e=>update({severity:e.target.value as Card['severity']||null})}>
        <option value="">Unspecified</option><option>Low</option><option>Medium</option><option>High</option><option>Critical</option></select></label>
      <label>Investigator confidence (%)<input type="number" min={0} max={100} value={score} onChange={e=>setScore(e.target.value)}/></label>
      <label>Assessment reason<textarea maxLength={2000} value={reason} onChange={e=>setReason(e.target.value)}/></label>
      <button type="button" disabled={!score||!Number.isInteger(+score)||+score<0||+score>100||!reason.trim()}
        onClick={()=>update({confidence:{score:+score,reason:reason.trim()}})}>Apply confidence</button>
      {c.confidence&&<button type="button" onClick={()=>{update({confidence:null});setScore('');setReason('')}}>Clear confidence</button>}
    </div>
  </details>
}

export function AssessmentSummary({data}:{data:Data}){
  const {findings,score,assessed,missing}=assess(data.cards)
  const ref=(id:string)=>'['+(data.cards.findIndex(c=>c.id===id)+1)+']'
  const conflicts=data.links.filter(l=>l.kind==='conflicts')
  return <><h2>Intelligence Assessment Summary</h2>
    <Score value={score}/> {assessed} assessed / {missing} unassessed findings
    <p>Rounded mean of investigator scores, counting each assessed finding once. Confidence does not measure severity or resolve conflicting evidence.</p>
    {findings.map(c=><section key={c.id}><h3>{ref(c.id)} {c.title}</h3>
      <Score value={c.confidence?.score}/> {c.category&&<b className={'by-score '+c.category}>{c.category}</b>} {c.severity&&'Severity / '+c.severity} {c.status}
      <p>{c.confidence?.reason}</p>
      {data.links.filter(l=>l.target===c.id||l.source===c.id).map(l=><small key={l.id}>{ref(l.source)} {l.label} ({l.kind}) {ref(l.target)}</small>)}
    </section>)}
    {!!conflicts.length&&<><h3>Documented contradictions</h3>{conflicts.map(l=><p key={l.id}>{ref(l.source)} conflicts with {ref(l.target)} / {l.label} {l.description}</p>)}</>}
  </>
}
