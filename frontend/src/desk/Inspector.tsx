import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { ArrowRight, Check, ChevronRight, Download, ExternalLink, Link2, Paperclip, Trash2, X, History, FileCheck2 } from 'lucide-react'
import { api, fileUrl, stamp, states, types, relations, tones, type Card, type Data, type Link } from './model'

import {Assessment} from './Assessment'
type InspectorProps={
  enter:(id:string)=>void
  data:Data; card?:Card; link?:Link; fresh:boolean; close:()=>void
  update:(patch:Partial<Card>,group?:string)=>void; updateLink:(patch:Partial<Link>)=>void
  jump:(id:string)=>void; inspectLink:(id:string)=>void; remove:()=>void; connect:()=>void
}
export function HistoryPanel({data}:{data:Data}){
  const [items,setItems]=useState<{at:string;revision:number;changes:Record<string,unknown>}[]>()
  const [error,setError]=useState('')
  useEffect(()=>{api<typeof items>('/'+data.id+'/history').then(setItems).catch(e=>setError(e.message))},[data.id,data.revision])
  const relevant=items
  return <div>{error||(!items?'Reading revisions…':!relevant?.length?'No saved changes yet.':relevant.map(h=>
    <details key={h.revision}><summary>{stamp(h.at)} · v{h.revision}</summary>
      <pre>{JSON.stringify(h.changes,null,2)}</pre></details>))}</div>
}
export function Inspector(props:InspectorProps){
  const {card:c,link:l,data,close,update,updateLink,jump,inspectLink,remove,connect}=props
  const [width,resize]=useState(352)
  const [review,setReview]=useState(c?.status||'Unreviewed')
  const [reason,setReason]=useState(c?.reason||'')
  const [warning,setWarning]=useState('')

  const title=useRef<HTMLInputElement>(null)
  useEffect(()=>{
    setReview(c?.status||'Unreviewed')
    setReason(c?.reason||'')
    setWarning('')
  },[c?.id,c?.status,c?.reason])
  useEffect(()=>{
    if(props.fresh){title.current?.focus();title.current?.select()}
  },[c?.id,l?.id])
  function drag(e:PointerEvent<HTMLDivElement>){
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  const blocked=new Set([c?.id])
  for(let before=-1;before!==blocked.size;){
    before=blocked.size
    for(const item of data.cards)if(item.parent&&blocked.has(item.parent))blocked.add(item.id)
  }
  const related=data.links.filter(edge=>edge.source===c?.id||edge.target===c?.id)
  const file=c?.file?data.files.find(f=>f.digest===c.file):undefined
  const name=(id:string)=>data.cards.find(item=>item.id===id)?.title
  const [label,Icon,tone]=types[c?.kind||'note']
  return <aside className="by-inspector" aria-label="Inspector" style={{width}}>
    <div className="by-grip" role="separator" aria-orientation="vertical" aria-label="Inspector width"
      aria-valuemin={296} aria-valuemax={590} aria-valuenow={width} tabIndex={0}
      onPointerDown={drag} onPointerMove={e=>{if(e.currentTarget.hasPointerCapture(e.pointerId))resize(Math.min(590,Math.max(296,innerWidth-e.clientX)))}}
      onKeyDown={e=>{if(e.key.startsWith('Arrow'))resize(Math.min(590,Math.max(296,width+(e.key==='ArrowLeft'?20:-20))))}}/>
    <header className="row spread"><h2>{c?'Evidence inspector':'Connection'}</h2><button onClick={close} title="Close inspector (Esc)"><X/></button></header>
    <div className="by-scroll" key={c?.id||l?.id}>
      {c&&<>
        <div className="row spread"><small style={{color:tone}}><Icon/>{label}</small>
          <small style={{color:tones[c.status]}}>{c.status}</small></div>
        <button onClick={()=>props.enter(c.id)}>{['training-sakura-room','sakura-demonstration'].includes(data.id)&&!data.cards.some(item=>item.parent===c.id)?'Create submap':'Open submap'} <ChevronRight/></button>
        <fieldset className="fields" disabled={data.archived}>
          <label>Title<input ref={title} maxLength={160} aria-invalid={!c.title.trim()} value={c.title} onChange={e=>update({title:e.target.value},'title')}/></label>
          <label>{c.kind==='hypothesis'?'Working hypothesis':'Description / selected text'}
            <textarea rows={4} maxLength={16000} value={c.text} onChange={e=>update({text:e.target.value},'text')}/></label>
          <Assessment key={JSON.stringify(c.confidence)} card={c} update={update}/>
          <details><summary>Source and dates</summary><div className="fields"><label>Source<input maxLength={500} placeholder="Author, record or publication" value={c.source} onChange={e=>update({source:e.target.value},'source')}/></label>
          <label>Source URL<input type="url" maxLength={2048} placeholder="https://" value={c.url} onChange={e=>update({url:e.target.value},'url')}/></label>
          <div className="by-pair"><label>Event date<input type="date" value={c.event||''} onChange={e=>update({event:e.target.value||null})}/></label>
          <label>Published<input type="date" value={c.published||''} onChange={e=>update({published:e.target.value||null})}/></label></div>
          </div></details><details><summary>Category and notes</summary><div className="fields"><label>Move to desk<select value={c.parent||''} onChange={e=>update({parent:e.target.value||null})}>
            <option value="">Main Desk</option>{data.cards.filter(item=>!blocked.has(item.id)).map(item=><option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
          <label>Category<input maxLength={60} value={c.tag} onChange={e=>update({tag:e.target.value},'tag')}/></label>
          <label>Investigator notes<textarea maxLength={16000} value={c.notes} onChange={e=>update({notes:e.target.value},'notes')}/></label>
        </div></details></fieldset>
        {file&&<section><h3><Paperclip/>Attachment</h3>
          {file.media==='application/pdf'?<iframe title="Document preview" src={fileUrl(data.id,file.digest)}/>:
            <img src={fileUrl(data.id,file.digest)} alt={file.name}/>}
          <a download={file.name} href={fileUrl(data.id,file.digest)}><Download/>{file.name}</a>
          <small>{file.media} · {file.size.toLocaleString()} bytes · {stamp(file.created)}</small><code>SHA-256 {file.digest}</code></section>}
        {c.original?.result&&<p>{c.original.result}</p>}
        {c.evidence_id&&<a href={'?investigation='+data.domain_id+'&section=evidence&evidence='+c.evidence_id}>Original domain evidence #{c.evidence_id}<ExternalLink/></a>}
        <details><summary><FileCheck2/> Verification</summary>
          <fieldset className="fields" disabled={data.archived}>
            <label>Review status<select value={review} onChange={e=>{setReview(e.target.value);setWarning('')}}>{states.map(s=><option key={s}>{s}</option>)}</select></label>
            <label>Reason for decision<textarea placeholder="Which records support this decision?" maxLength={16000} value={reason} onChange={e=>{
              setReason(e.target.value)
              if(review===c.status&&(review==='Unreviewed'||e.target.value.trim()))update({reason:e.target.value},'reason')
            }}/></label>
            {warning&&<small role="alert">{warning}</small>}
            {(review!==c.status||reason!==c.reason)&&<button className="gold" onClick={()=>{
              if(review!=='Unreviewed'&&!reason.trim()){setWarning('Record a reason before applying this decision.');return}
              update({status:review,reason});setWarning('')
            }}><Check/>Record review</button>}
          </fieldset>
        </details>
        <details><summary><Link2/> Connections ({related.length})</summary><div>
          {!data.archived&&data.cards.length>1&&<button onClick={connect}>Connect</button>}</div>
          {related.map(edge=>{
            const other=edge.source===c.id?edge.target:edge.source
            return <div className="by-cross" key={edge.id}>
              <button onClick={()=>inspectLink(edge.id)}>{edge.source===c.id?'→':'←'} {edge.label} · {relations[edge.kind]}</button>
              <button onClick={()=>jump(other)}>{name(other)} <ChevronRight/></button>
            </div>})}
        </details>
        <details><summary>Original record & integrity</summary>
          <p>Created {stamp(c.created)} · Edited {stamp(c.updated)}</p>
          <pre>{JSON.stringify(c.original,null,2)}</pre>
          <code>SHA-256 of initial record · {c.digest||'Pending save'}</code>
          <p>The digest identifies the initial snapshot. It does not verify the claim.</p>
        </details>

      </>}
      {l&&<fieldset className="fields" disabled={data.archived}>
        <button onClick={()=>jump(l.source)}>{name(l.source)}<ArrowRight/></button>
        <label>Connection label<input ref={title} maxLength={120} aria-invalid={!l.label.trim()} value={l.label}
          onChange={e=>updateLink({label:e.target.value})}/></label>
        <label>Relationship<select value={l.kind} onChange={e=>{
          const kind=e.target.value as Link['kind']
          updateLink({kind,...(l.label===relations[l.kind]?{label:relations[kind]}:{})})
        }}>{Object.entries(relations).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
        <label>Reasoning<textarea maxLength={16000} value={l.description} onChange={e=>updateLink({description:e.target.value})}/></label>
        <button onClick={()=>jump(l.target)}>{name(l.target)}<ArrowRight/></button>
        <button onClick={()=>updateLink({source:l.target,target:l.source})}>Reverse direction</button>
        <p>Connections record your interpretation. Review decisions are independent.</p>
      </fieldset>}
      {!data.archived&&<button className="danger" onClick={remove}><Trash2/>Remove {c?'card':'connection'}</button>}
    </div>
  </aside>
}
