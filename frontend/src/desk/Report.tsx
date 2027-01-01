import { useState } from 'react'
import { Download, Printer, ArrowLeft, FileJson } from 'lucide-react'
import { fileUrl, caseUrl, download, exportCase, types, stamp, type Data, type Card } from './model'
import {assess} from './model'
import {AssessmentSummary, Score} from './Assessment'
import mark from '../bayyinah-mark.png'

export function chronology(data:Pick<Data,'cards'>){
  return data.cards.flatMap(c=>[
    {card:c,time:c.event,type:'Event'}, {card:c,time:c.published,type:'Published'},
  ]).filter(x=>x.time).sort((a,b)=>a.time!.localeCompare(b.time!))
}

const proofs=(cards:Card[])=>cards.filter(c=>c.poc&&c.file).sort((a,b)=>a.poc!.order-b.poc!.order)
type Changes=Pick<Data,'report'|'objective'|'conclusion'|'cards'>
type Props={data:Data;save:(change:Changes)=>Promise<void>;back:()=>void}

function Editor({data,save,back}:Props){
  const [report,details]=useState(data.report)
  const [objective,setObjective]=useState(data.objective)
  const [conclusion,setConclusion]=useState(data.conclusion)
  const [selected,setSelected]=useState(()=>proofs(data.cards))
  const [query,search]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const images=data.cards.filter(c=>c.kind==='image'&&c.file&&data.files.some(f=>f.digest===c.file&&f.media.startsWith('image/')))
  function move(i:number,to:number){
    const items=[...selected]
    items.splice(to,0,...items.splice(i,1))
    setSelected(items)
  }
  return <form className="by-editor fields" onSubmit={async e=>{
    e.preventDefault()
    setBusy(true)
    try{
      const order=new Map(selected.map((c,i)=>[c.id,{...c.poc!,title:c.poc!.title.trim(),order:i+1}]))
      await save({report,objective,conclusion,cards:data.cards.map(c=>({...c,poc:order.get(c.id)??null}))})
      back()
    }catch(err){setError(String(err))}finally{setBusy(false)}
  }}>
    <div className="row spread"><h1>Edit report</h1><button type="button" disabled={busy} onClick={back}>Back to preview</button></div>
    <fieldset className="fields" disabled={busy}>
    <label>Investigator details<input maxLength={200} value={report.investigator||''} onChange={e=>details({...report,investigator:e.target.value})}/></label>
    <label>Report reference<input maxLength={120} value={report.reference||''} onChange={e=>details({...report,reference:e.target.value})}/></label>
    <label>Classification<input maxLength={100} value={report.classification||''} onChange={e=>details({...report,classification:e.target.value})}/></label>
    <label>Report date<input type="date" value={report.issued||''} onChange={e=>details({...report,issued:e.target.value||null})}/></label>
    <label>Investigation objective<textarea rows={3} maxLength={16000} value={objective} onChange={e=>setObjective(e.target.value)}/></label>
    <label>Executive summary<textarea rows={4} maxLength={16000} value={report.summary??conclusion} onChange={e=>details({...report,summary:e.target.value})}/></label>
    <label>Final conclusion<textarea rows={5} maxLength={16000} value={conclusion} onChange={e=>setConclusion(e.target.value)}/></label>
    <p>The summary follows the investigator conclusion until you edit it separately.</p>
    <h2>Image proofs (POCs) / {selected.length} selected</h2>
    <p>Choose images for the final appendix. Captions leave the underlying evidence unchanged.</p>
    {!!images.length&&<input aria-label="Find images" placeholder="Find images" type="search" value={query} onChange={e=>search(e.target.value)}/>}
    <div className="by-choices">{images.filter(c=>c.title.toLowerCase().includes(query.toLowerCase())).map(c=>{
      const checked=selected.some(item=>item.id===c.id)
      return <button type="button" key={c.id} aria-pressed={checked} onClick={()=>setSelected(checked?selected.filter(item=>item.id!==c.id):[...selected,{...c,poc:{title:c.title,context:'',order:selected.length+1}}])}>
        <img loading="lazy" src={fileUrl(data.id,c.file!)} alt=""/>{checked?'Selected':'Add'} / {c.title}</button>
    })}</div>
    {!images.length&&<p>Attach an image on the Desk to include it here.</p>}
    {selected.map((c,i)=>{
      const change=(fields:Partial<NonNullable<Card['poc']>>)=>setSelected(selected.map(item=>item===c?{...c,poc:{...c.poc!,...fields}}:item))
      return <section key={c.id} className="fields">
        <div className="row"><img src={fileUrl(data.id,c.file!)} alt={c.title}/><b>POC {i+1}</b>
          <button type="button" disabled={!i} onClick={()=>move(i,i-1)}>Move up</button>
          <button type="button" disabled={i===selected.length-1} onClick={()=>move(i,i+1)}>Move down</button>
          <button type="button" onClick={()=>setSelected(selected.filter(item=>item!==c))}>Remove</button></div>
        <label>Title<input required pattern=".*\S.*" maxLength={160} value={c.poc!.title} onChange={e=>change({title:e.target.value})}/></label>
        <label>Context (optional)<textarea maxLength={2000} value={c.poc!.context} onChange={e=>change({context:e.target.value})}/></label>
      </section>
    })}
    {error&&<p role="alert">{error}</p>}
    <button className="gold">Save and preview</button>
    </fieldset>
  </form>
}

function markdown(data:Data){
  const clean=(value:string)=>value.replace(/[\\`*_{}[\]()<>#+.!|~\-]/g,'\\$&')
  const ref=(id:string)=>'['+(data.cards.findIndex(x=>x.id===id)+1)+']'
  const overall=assess(data.cards)
  const result=['# '+clean(data.title),clean([data.report.reference,data.report.classification,data.report.investigator,data.report.issued].filter(Boolean).join(' / ')),
    '## Executive summary',clean(data.report.summary??data.conclusion),
    '## Intelligence Assessment Summary', (overall.score==null?'Not assessed':overall.score+'%')+' / '+overall.assessed+' assessed / '+overall.missing+' unassessed findings (rounded mean of unique assessed findings)',['training-sakura-room','sakura-demonstration'].includes(data.id)?'**Sakura Room / OSINT Dojo training review**':data.demo?'**Fictional demonstration**':'','## Objective',clean(data.objective),
    '## Investigator conclusions',clean(data.conclusion),'## Evidence and working records']
  data.cards.forEach((c,i)=>result.push('### '+ref(c.id)+' '+clean(c.title),types[c.kind][0]+' · '+c.status,
    c.parent?'Desk '+ref(c.parent):'',c.finding?'Finding':'',c.severity||'',c.category||'',
    c.confidence?c.confidence.score+'% '+clean(c.confidence.reason):'Not assessed',clean(c.original?.result||''),clean(c.text),clean(c.notes),clean(c.source),clean(c.url),clean(c.reason),c.event||'', c.published||'',
    'Recorded '+stamp(c.created),c.digest||'',c.file||''))
  result.push('## Connections', ...data.links.map(l=>ref(l.source)+' '+clean(l.label)+' → '+ref(l.target)+' ('+l.kind+') '+clean(l.description)),
    '## Timeline', ...chronology(data).map(e=>e.time+' · '+e.type+' '+ref(e.card.id)),
    'Review decisions belong to the investigator. Source claims can conflict.')
  proofs(data.cards).forEach((c,i)=>{
    if(!i)result.push('## Image proofs')
    result.push('### POC '+(i+1)+' / '+clean(c.poc!.title),clean(c.poc!.context),ref(c.id)+' SHA-256 '+c.file)
  })
  download('investigation-'+data.id+'.md',result.filter(Boolean).join('\n\n'),'text/markdown')
}
// Serialize the rendered, escaped report only. Never export the application shell or scripts.
async function downloadReport(id:string){
  const article=document.querySelector<HTMLElement>('.by-report article')!.cloneNode(true) as HTMLElement
  for(const img of article.querySelectorAll('img')){
    const url=new URL(img.src)
    if(url.origin!==location.origin)throw Error('Unexpected image source')
    const response=await fetch(url,{mode:'same-origin',redirect:'error'})
    const blob=await response.blob()
    if(!response.ok||!['image/png','image/jpeg'].includes(blob.type))throw Error('Missing report image')
    img.src=await new Promise<string>((resolve,reject)=>{
      const reader=new FileReader()
      reader.onload=()=>resolve(String(reader.result))
      reader.onerror=()=>reject(reader.error)
      reader.readAsDataURL(blob)
    })
    await img.decode()
  }
  const page=`<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Bayyinah investigation report</title><style>
    body{margin:auto;padding:5%;max-width:178mm;font:15px/1.55 system-ui;color:#26252a;overflow-wrap:anywhere;print-color-adjust:exact}
    h1,h2{font-family:Georgia,serif}h1{font-size:2.5em}h2{border-bottom:1px solid #b59563;padding-bottom:6px}
    h3{color:#644c28}h2,h3{break-after:avoid}p{white-space:pre-wrap}
    small{display:block;color:#59595c}table{width:100%;table-layout:fixed;border-collapse:collapse}
    td,th{padding:6px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}
    .by-cover{padding:10% 0;border-bottom:2px solid #ab8446}.by-cover div{font: bold 22px Georgia;margin-bottom:48px}
    .by-cover img{vertical-align:middle;background:black;padding:6px;border-radius:8px;width:52px}
    .by-score{display:inline-block;border-radius:4px;padding:3px 6px;font-size:12px}
    .POC{background:#216446;color:white}.Technical{background:#275892;color:white}
    figure{margin:20px 0}figure img{display:block;margin:12px auto;max-width:100%;max-height:155mm}
    @page{size:A4;margin:20mm 16mm;@bottom-right{content:counter(page) " / " counter(pages)}}
    @media print{body{padding:0;font-size:10pt}.by-cover{break-after:page}.by-appendix,.by-proofs{break-before:page}figure,tr{break-inside:avoid}}
    </style></head><body>${article.outerHTML}</body></html>`
  download('Bayyinah-'+id+'.html',page,'text/html;charset=utf-8')
}

export function Report({data,back,save}:Props){
  const [editing,setEditing]=useState(false)
  const [printing,setPrinting]=useState(false)
  const [error,setError]=useState('')
  if(editing)return <main className="by-report"><Editor data={data} save={save} back={()=>setEditing(false)}/></main>
  const images=proofs(data.cards)
  async function print(){
    setPrinting(true);setError('')
    try{
      await document.fonts.ready
      await Promise.all(Array.from(document.querySelectorAll<HTMLImageElement>('.by-report article img'),img=>img.decode()))
      window.print()
    }catch{setError('An image could not load. Check the attachments before printing.')}
    finally{setPrinting(false)}
  }
  const {report}=data
  const overall=assess(data.cards)
  const records=data.cards
  const indices=new Map(records.map((c,i)=>[c.id,i+1]))
  const ref=(id:string)=>indices.get(id)!
  const filename=(c:Card)=>data.files.find(f=>f.digest===c.file)?.name
  const findings=records.filter(c=>['statement','hypothesis','evidence'].includes(c.kind))
  const dated=chronology(data).filter(e=>e.type==='Event'||e.type==='Published')
  return <main className="by-report">
    <header className="row spread"><button onClick={back}><ArrowLeft/>Desk</button><div className="row">
      {!data.archived&&<button disabled={printing} onClick={()=>setEditing(true)}>Edit report</button>}
      <button disabled={printing} title="Self-contained HTML with embedded images" onClick={async()=>{
        setPrinting(true);setError('')
        try{await downloadReport(data.id)}
        catch{setError('Could not assemble the report. Check that all selected images are available.')}
        finally{setPrinting(false)}
      }}><Download/>Download report</button>
      <button onClick={()=>markdown(data)}><Download/>Markdown</button>
      <button onClick={()=>exportCase(data)}><FileJson/>JSON</button>
      <button className="gold" title="Choose Save as PDF in the print dialog" disabled={printing} onClick={print}><Printer/>{printing?'Preparing images':'Print / Save PDF'}</button></div>{error&&<small role="alert">{error}</small>}</header>
    <article>
      <section className="by-cover">
        <div><img src={mark} alt=""/> Bayyinah <small>Evidence. Clarity. Truth.</small></div>
        <small>{['training-sakura-room','sakura-demonstration'].includes(data.id)?'DEMONSTRATION / ':data.demo?'FICTIONAL DEMONSTRATION  /  ':''}INVESTIGATION REPORT</small>
        <h1>{data.title}</h1><p>{data.objective || 'Objective pending review.'}</p>
        <p>{[report.reference,report.classification,report.issued].filter(Boolean).join(' / ')}</p>
        <p>{report.investigator}</p>
        <p>Overall confidence <Score value={overall.score}/> / {overall.assessed} assessed / {overall.missing} unassessed</p>
        <footer>Last saved {stamp(data.updated)} · Revision {data.revision} · {records.length} records · {data.links.length} connections</footer>
      </section>
      <h2>Executive summary</h2><p>{(report.summary??data.conclusion)||'No executive summary recorded.'}</p>
      <AssessmentSummary data={data}/>
      <h2>Method and limitations</h2>
      <p>This report uses the investigator’s saved cards, source attributions and recorded connections. Status and reasoning reflect human review. A source may be incomplete or disputed. A file digest checks continuity of the bytes. It cannot establish the truth of a claim.</p>
      {['training-sakura-room','sakura-demonstration'].includes(data.id)?<p>Sources: OSINT Dojo, Sakura Room on TryHackMe, and Levent Durdalı, TryHackMe Sakura Room CTF Write-Up on Medium. The appendix links each record to its source. Bayyinah diagrams and analyst ratings are illustrative. No original image bytes are included.</p>:data.demo&&<p>All events, documents, people and organizations in this case study are fictional.</p>}
      {data.domain_id&&<p>Only records referenced on the Desk are included. The scoped domain report is available separately.</p>}
      {findings.length>0&&<><h2>Evidence and interpretations</h2>{findings.map(c=><section key={c.id}>
        <h3>[{ref(c.id)}] {c.title}</h3><b>{types[c.kind][0]} · {c.status}</b><p>{c.text}</p>
        {c.reason&&<p>Review · {c.reason}</p>}
        {data.links.filter(l=>l.target===c.id).map(l=><div key={l.id}>[{ref(l.source)}] {l.label} · {l.kind}</div>)}
      </section>)}</>}
      {data.links.length>0&&<><h2>Recorded connections</h2><table><thead><tr><th>Source</th><th>Relationship</th><th>Target</th></tr></thead>
        <tbody>{data.links.map(l=><tr key={l.id}><td>[{ref(l.source)}] {records[ref(l.source)-1].title}</td>
          <td>{l.label} →<small>{l.kind} {l.description}</small></td><td>[{ref(l.target)}] {records[ref(l.target)-1].title}</td></tr>)}</tbody></table></>}
      {dated.length>0&&<><h2>Chronology</h2><table><tbody>{dated.map(e=><tr key={e.type+e.card.id}>
        <td>{e.time}</td><td>{e.type}</td><td>[{ref(e.card.id)}] {e.card.title}</td></tr>)}</tbody></table></>}
      <h2>Final conclusion</h2><p>{data.conclusion||'No conclusion recorded.'}</p>
      <div className="by-appendix"><h2>Appendix · Sources and records</h2>
        {records.map((c,i)=><section key={c.id}>
          <h3>[{i+1}] {c.title}</h3><b>{types[c.kind][0]} · {c.status}</b>
          {c.parent&&<small>Desk / [{ref(c.parent)}] {records[ref(c.parent)-1]?.title}</small>}
          {c.category&&<b className={'by-score '+c.category}>{c.category}</b>}
          {c.severity&&<small>Severity / {c.severity}</small>}
          {c.confidence&&<p><Score value={c.confidence.score}/> {c.confidence.reason}</p>}
          <p>{c.source||'Source unspecified'} {c.url}</p>
          <p>{c.text}</p>{c.notes&&<p>Annotations · {c.notes}</p>}
          {c.reason&&<p>Review · {c.reason}</p>}
          {(c.event||c.published)&&<small>{[c.event&&'Event '+c.event,c.published&&'Published '+c.published].filter(Boolean).join(' / ')}</small>}
          <small>Recorded {stamp(c.created)} · Edited {stamp(c.updated)}</small>
          {c.file&&<small>{filename(c)} · File SHA-256 {c.file}</small>}
          {c.original?.result&&<p>{c.original.result}</p>}
          {c.evidence_id&&<small>Source evidence #{c.evidence_id} · {c.original?.digest}</small>}
          {c.digest&&<small>Original record SHA-256 {c.digest}</small>}
        </section>)}</div>
      {!!images.length&&<div className="by-proofs">{images.map((c,i)=><section key={c.id}>
        <figure>
          {!i&&<h2>Image proofs</h2>}
          <figcaption><h3>POC {i+1} / {c.poc!.title}</h3><small>Source record [{ref(c.id)}] / {filename(c)}</small></figcaption>
          <img src={fileUrl(data.id,c.file!)} alt={c.poc!.title}/>
        </figure>
        {c.poc!.context&&<p>{c.poc!.context}</p>}
      </section>)}</div>}
    </article>
  </main>
}
