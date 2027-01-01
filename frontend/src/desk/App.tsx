import { CopyPlus } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode, type FormEvent } from 'react'
import { Archive, ArchiveRestore, ArrowRight, ArrowUpRight, BookOpen, ChevronRight, CirclePlus, Clock3,
  DatabaseBackup, FileText, Folder, FolderClosed, FolderOpen, Globe2, LayoutGrid, Pencil, Plus,
  Search, Trash2, X, ShieldCheck, ScrollText, HardDrive, SearchCheck } from 'lucide-react'
import mark from '../bayyinah-mark.png'
import { api, caseUrl, stamp, home, type Data, type Summary } from './model'
import { Desk } from './Desk'
import './desk.css'

export function Brand() {
  return <a href={home} className="by-brand">
    <img src={mark} alt=""/><span><b>Bayyinah</b><small>Evidence. Clarity. Truth.</small></span></a>
}
export function Dialog({title,children,close}:{title:string;children:ReactNode;close:()=>void}){
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    ref.current?.showModal()
    ref.current?.querySelector<HTMLInputElement>('input[name="title"], input[name="confirmation"]')?.focus()
  },[])
  return <dialog ref={ref} aria-label={title} onCancel={close} onClick={e=>{if(e.target===ref.current)close()}}>
    <section><header><h2>{title}</h2><button title="Close" onClick={close}><X/></button></header>{children}</section>
  </dialog>
}

// Store only opaque keys on this browser. Opening a report or demo never
// displaces the last working case or changes a saved case revision.
function remember(data:Data) {
  if(data.archived || data.demo || new URLSearchParams(location.search).get('page')==='report') return
  const ids=(localStorage.getItem('desk-recent')||'').split(',').filter(id=>id && id!==data.id)
  localStorage.setItem('desk-recent',[data.id,...ids].slice(0,100).join(','))
}

export function DeskApp(){
  const key=new URLSearchParams(location.search).get('case')
  const [data,setData]=useState<Data>()
  const [error,setError]=useState('')
  useEffect(()=>{
    if(key && /^[\w-]{1,48}$/.test(key)) api<Data>('/'+key).then(data=>{setData(data);remember(data)}).catch(e=>setError(e.message))
    else if(key) setError('Invalid case link.')
  },[key])
  return <div className="by">
    {key ? data ? <Desk initial={data}/> : <main className="by-wait">{error || 'Opening investigation…'}
      {error && <a href={home}>Back to investigations</a>}</main> : <Dashboard/>}
  </div>
}

const cardCount=(n:number)=>n+(n===1?' card':' cards')

function useDashboardMotion(root:React.RefObject<HTMLDivElement|null>){
  useEffect(()=>{
    const home=root.current
    if(!home || home.classList.contains('still'))return
    const reduced=matchMedia('(prefers-reduced-motion: reduce)')
    let frame=0, x=0, y=0, inside=false
    function update(){
      frame=0
      const folder=home!.querySelector<HTMLElement>('.archive-illustration')
      const banner=folder?.parentElement
      // Measure the stationary banner, never the transformed artwork.
      if(folder && banner){
        const rect=banner.getBoundingClientRect()
        const dx=x-rect.left-folder.offsetLeft-folder.offsetWidth/2
        const dy=y-rect.top-folder.offsetTop
        const distance=Math.hypot(dx,dy)
        const gain=inside ? 1/Math.sqrt(1+(distance/460)**2) : 0
        folder.style.setProperty('--dx',String(Math.tanh(dx/150)*gain))
        folder.style.setProperty('--dy',String(Math.tanh(dy/130)*gain))
      }
    }
    function queue(){
      if(!frame)frame=requestAnimationFrame(update)
    }
    function move(event:PointerEvent){
      if(event.pointerType!=='mouse'||reduced.matches)return
      x=event.clientX
      y=event.clientY
      inside=true
      queue()
    }
    function reset(){inside=false;queue()}
    function scroll(){if(inside)queue()}
    home.addEventListener('pointermove',move)
    home.addEventListener('pointerleave',reset)
    window.addEventListener('blur',reset)
    window.addEventListener('scroll',scroll,true)
    reduced.addEventListener('change',reset)
    return ()=>{
      cancelAnimationFrame(frame)
      home.removeEventListener('pointermove',move)
      home.removeEventListener('pointerleave',reset)
      window.removeEventListener('blur',reset)
      window.removeEventListener('scroll',scroll,true)
      reduced.removeEventListener('change',reset)
    }
  },[root])
}

function Dashboard(){
  const [list, setList]=useState<Summary[]>([])
  const [view, setView]=useState<'active'|'archive'|'reports'>('active')
  const [query,setQuery]=useState(new URLSearchParams(location.search).get('q')||'')
  const [editing,setEditing]=useState<Summary|'new'|'backup'>()
  const [busy,setBusy]=useState(true)
  const [error,setError]=useState('')
  const search=useRef<HTMLInputElement>(null)
  const [deleting,setDeleting]=useState<Summary>()
  const [returning,setReturning]=useState(localStorage.getItem('desk-visited')==='yes')
  const refresh=()=>api<Summary[]>().then(rows=>{
    setList(rows)
    localStorage.setItem('desk-visited','yes')
  })
  useEffect(()=>{
    refresh().catch(e=>setError(e.message)).finally(()=>setBusy(false))
    const keys=(e:KeyboardEvent)=>{
      if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();search.current?.focus()}
    }
    window.addEventListener('keydown',keys)
    function resume(e:PageTransitionEvent){
      if(e.persisted){setReturning(true);void refresh().catch(e=>setError(e.message))}
    }
    window.addEventListener('pageshow',resume)
    return ()=>{window.removeEventListener('keydown',keys);window.removeEventListener('pageshow',resume)}
  },[])
  const demo=list.find(c=>c.demo&&c.id==='sakura-demonstration')
  const previous=list.filter(c=>c.demo&&c.id!=='sakura-demonstration')
  const example='Sakura \u2014 Demonstration Investigation'
  const active=list.filter(c=>!c.archived && !c.demo)
  const byId=new Map(active.map(c=>[c.id,c]))
  const lastOpened=(localStorage.getItem('desk-recent')||'').split(',').map(id=>byId.get(id)).find(Boolean)
  const recent=lastOpened??active[0]
  const first=!returning && !active.length && !list.some(c=>c.archived)
  const archived=list.filter(c=>c.archived)
  const matches=list.filter(c=>(!c.demo||c.id===demo?.id)&&(!!query||view==='reports'||c.archived===(view==='archive')) &&
    [c.title,c.objective,c.conclusion,...c.search].some(t=>t.toLowerCase().includes(query.toLowerCase().trim())))
  const totals=active.reduce((s,c)=>({cards:s.cards+c.count,review:s.review+c.review}),{cards:0,review:0})
  async function run(fn:()=>Promise<unknown>){
    try{setError('');setBusy(true);await fn();await refresh();setEditing(undefined);setDeleting(undefined)}
    catch(e){setError((e as Error).message)}
    finally{setBusy(false)}
  }
  const open=async (url:string,body:object)=>{
    const item=await api<{id:string}>(url,body)
    location.assign(caseUrl(item.id))
  }
  function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    const fields=Object.fromEntries(new FormData(e.currentTarget))
    if(editing==='new') void run(()=>open('',fields))
    else if(typeof editing==='object') void run(()=>api('/'+editing.id+'/manage',{...fields,revision:editing.revision,archived:editing.archived}))
  }
  function archive(c:Summary){
    void run(()=>api('/'+c.id+'/manage',{title:c.title,objective:c.objective,revision:c.revision,archived:!c.archived}))
  }
  function remove(c:Summary){
    if(confirm('Remove this demonstration, including edits and attachments?')) {
      void run(()=>api('/'+c.id+'/demo?revision='+c.revision,undefined,'DELETE'))
    }
  }
  const sample=demo?<a className={first?'gold':''} href={caseUrl(demo.id)}>Open demonstration <ArrowRight/></a>:
    <button className={first?'gold':''} onClick={()=>run(()=>open('/demo',{}))}>Open demonstration <ArrowRight/></button>
  const nav=[['active','Investigations',FolderOpen],['reports','Reports',FileText],['archive','Archive',Archive]] as const
  const homeRef=useRef<HTMLDivElement>(null)
  useDashboardMotion(homeRef)
  return <div className={'by-home '+(localStorage.getItem('desk-motion')==='off'?'still':'')} ref={homeRef}>
    <aside className="by-nav"><Brand/><nav>
      {nav.map(([id,name,Icon])=><button key={id} aria-pressed={view===id} onClick={()=>{setView(id);setQuery('')}}><Icon/>{name}
        {id!=='reports'&&<small>{id==='active'?active.length:archived.length}</small>}</button>)}
      <hr/><a href="?domains=1"><Globe2/>Domain research<ArrowUpRight/></a>
    </nav><footer><button onClick={()=>setEditing('backup')}><DatabaseBackup/>Backup & recovery</button>
      <span><HardDrive/>Local workspace</span></footer></aside>
    <main>
      <header className="by-home-head">
        <label className="by-search"><Search/><input ref={search} type="search" placeholder="Search investigations, evidence, notes…" aria-label="Search investigations" value={query} onChange={e=>setQuery(e.target.value)}/><kbd>Ctrl K</kbd></label>
        <button className="gold" onClick={()=>setEditing('new')}><Plus/>New investigation</button>
      </header>
      <div className="by-home-body">
        <div className="by-heading"><small>LOCAL WORKSPACE</small><h1>{nav.find(([v])=>v===view)?.[1]}</h1>
          {view==='active'&&<p>{active.length} active · {cardCount(totals.cards)} · {totals.review} awaiting review</p>}</div>
        {error&&!editing&&!deleting&&<p role="alert">{error}</p>}
        {view==='active'&&!query&&!busy&&!error&&<>
          <section className="by-feature">
            <div><small><FolderOpen/> {first?'COMPLETED EXAMPLE':lastOpened?'LAST OPENED':recent?'RECENT INVESTIGATION':'LOCAL INVESTIGATION DESK'}</small>
              <h2>{first?example:recent?.title||'Welcome to Bayyinah'}</h2>
              <p>{first?'Follow an image clue through six linked desks. Compare the room with a published account, then review the findings and evidence appendix.':
                recent?cardCount(recent.count)+'  /  '+recent.review+' awaiting review  /  Updated '+stamp(recent.updated):
                active.length?'Open an investigation below to continue your work.':'Start an investigation to bring sources, observations and questions together.'}</p>
              <div className="row">{first?sample:recent?<a className="gold" href={caseUrl(recent.id)}>Resume investigation <ArrowRight/></a>:
                <button className="gold" onClick={()=>setEditing('new')}><Plus/>New investigation</button>}</div>
            </div>
            <div className="by-weave-light" aria-hidden="true"/>
            <div className="archive-illustration" aria-hidden="true"><i/><i/><i/><b>{first?'06':recent?.count??'+'}</b>
              <span>{first?<>SAKURA<br/>CASE FILE</>:recent?<>CASE FILE<br/>CARDS</>:<>BAYYINAH<br/>ARCHIVE</>}</span></div>
          </section>
          {!first&&<div className="by-sample"><BookOpen/>{example}{sample}</div>}
        </>}
        {view==='archive'&&<p className="by-hint">Restore an investigation to continue editing. Permanent deletion cannot be undone.</p>}
        <div className="row spread"><h2>{query?'Search results':view==='active'?'Recent investigations':view==='archive'?'Archived investigations':'Investigation reports'}</h2>
          {view==='active'&&<span><Clock3/> Last updated</span>}</div>
        {busy&&<p role="status">Reading local records…</p>}
        {!busy&&!error&&!matches.filter(c=>query||view!=='active'||!c.demo).length&&<section className="by-empty">
          <FolderOpen/><h3>{query?'No matches':view==='archive'?'Archive is empty':'No investigations here yet'}</h3>
          <p>{query?'Try a title, connection label, source or tag.':view==='archive'?'Archived work can be restored here.':'Create a case to begin arranging your evidence.'}</p>
        </section>}
        {matches.filter(c=>query||view!=='active'||!c.demo).map(c=><article className="by-row" key={c.id}>
          <span className="file-symbol">{view==='reports'?<ScrollText/>:<Folder/>}</span>
          <a href={caseUrl(c.id)+(view==='reports'?'&page=report':'')}><h3>{c.title} {c.archived&&<small>Archived</small>} {c.demo&&<small>Example</small>}</h3>
          <p>{cardCount(c.count)} · {c.review} to review {c.domain_id?' · Domain research':''}</p></a>
          <time>{stamp(c.updated)}</time>
          {view==='reports'?<a title="Open report" href={caseUrl(c.id)+'&page=report'}><ArrowRight/></a>:<>
            {c.demo?<button title="Remove demo" onClick={()=>remove(c)}><Trash2/></button>:<>
              {!c.domain_id&&<button title="Duplicate investigation" onClick={()=>{if(confirm('Create an independent copy including attachments and saved records?'))void run(()=>open('/'+c.id+'/duplicate?revision='+c.revision,{}))}}><CopyPlus/></button>}
              <button title="Edit investigation" onClick={()=>setEditing(c)}><Pencil/></button>
              <button aria-label={c.archived?'Restore':'Archive'} title={c.archived?'Restore':'Archive to restore or delete permanently'} onClick={()=>archive(c)}>{c.archived?<ArchiveRestore/>:<Archive/>}</button>
              {c.archived&&(c.domain_id?<a href="?archived=1" title="Delete in Domain research">Domain archive</a>:
                <button className="by-danger" title="Delete permanently" onClick={()=>setDeleting(c)}><Trash2/>Delete permanently</button>)}</>}
            <a title="Open investigation" href={caseUrl(c.id)}><ChevronRight/></a></>}
        </article>)}
      </div>
    </main>
    {deleting&&<Dialog title="Delete permanently?" close={()=>{setDeleting(undefined);setError('')}}>
      <form className="fields" onSubmit={e=>{
        e.preventDefault()
        if(new FormData(e.currentTarget).get('confirmation')==='DELETE')
          void run(()=>api('/'+deleting.id+'?revision='+deleting.revision+'&confirmation=DELETE',undefined,'DELETE'))
      }}>
        <p>This permanently deletes <strong>{deleting.title}</strong>, including its {cardCount(deleting.count)}, connections, history and attachments. Existing backups and exports remain. You cannot undo this.</p>
        <label>Type DELETE to confirm<input name="confirmation" autoComplete="off" required pattern="DELETE"/></label>
        <div className="row"><button type="button" onClick={()=>{setDeleting(undefined);setError('')}}>Cancel</button>
          <button className="by-danger" disabled={busy}><Trash2/>Delete permanently</button></div>
        {error&&<p role="alert">{error}</p>}
      </form>
    </Dialog>}
    {editing&&<Dialog close={()=>{setEditing(undefined);setError('')}} title={editing==='backup'?'Backup & recovery':editing==='new'?'New investigation':'Edit investigation'}>
      {editing==='backup'?<div className="fields"><p>Run these commands from the project folder. The snapshot includes every investigation, attachment and archived record. Keep it private.</p>
        {!!previous.length&&<details><summary>Earlier saved examples</summary>{previous.map(c=><a key={c.id} href={caseUrl(c.id)}>{c.title}</a>)}</details>}
        <code>python bayyinah.py --backup</code><p>Stop Bayyinah before recovery. Replace the example path with your own trusted backup and choose an unused folder.</p>
        <code>python bayyinah.py --restore "backups/snapshot.db" --data-dir recovered</code>
        <code>python bayyinah.py --data-dir recovered</code></div>:
        <form className="fields" onSubmit={submit}>
          <label>Investigation title<input required autoFocus name="title" maxLength={160} pattern=".*\S.*" defaultValue={editing==='new'?'':editing.title} placeholder="Give this investigation a name"/></label>
          <label>Objective<textarea name="objective" maxLength={16000} defaultValue={editing==='new'?'':editing.objective} placeholder="What are you trying to establish?"/></label>
          <button disabled={busy} className="gold">{editing==='new'?'Create investigation':'Save changes'}<ArrowRight/></button>
          {error&&<p role="alert">{error}</p>}
        </form>}
    </Dialog>}
  </div>
}
