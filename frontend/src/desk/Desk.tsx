import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent as KeyEvent } from 'react'
import { ReactFlowProvider, useReactFlow, type XYPosition } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { ArrowLeft, ArrowRight, Box, Check, ChevronDown, ChevronLeft, ChevronRight, CircleHelp,
  Clock3, CloudOff, Copy, Download, FileJson, FileText, Focus, FolderOpen, GitFork, Globe2, History,
  Keyboard, LayoutGrid, Library, Link2, ListFilter, Maximize2, MoreHorizontal, Network, PanelLeft,
  Paperclip, Plus, Redo2, Search, Settings2, ShieldCheck, StickyNote, Trash2, Undo2, X, ArrowUpRight, HardDrive,
  Maximize, Minimize, Save, TriangleAlert, CopyPlus, Columns2, Eye, EyeOff, Lock, CheckCheck } from 'lucide-react'
import { Brand, Dialog } from './App'
import { Canvas } from './Canvas'
import { Inspector, HistoryPanel } from './Inspector'
import { Report, chronology } from './Report'
import { useBoard } from './useBoard'
import { api, card, kinds, types, home, caseUrl, newId, exportCase, relations, stamp, colors, states,
  type Data, type Kind, type Link, type Card, type FileInfo, type DocumentData } from './model'

type Modal='event'|'domain'|'group'|'add'|'link'|'info'|'remove'|'help'|'export'|'search'|'recovery'|'attach'
type View='desk'|'graph'|'library'|'timeline'
const tabs=[['desk','Desk',LayoutGrid],['library','Evidence',Library],['graph','Graph',Network],['timeline','Timeline',Clock3]] as const
const shortcuts=[['N','Add note'],['A','Add a card'],['Ctrl K','Search this case'],['Ctrl S','Save now'],['Ctrl Z / Ctrl Shift Z','Undo or redo'],
 ['F','Fit all'],['Shift + drag','Select a region'],['Shift + click','Select multiple'],['Space + drag','Pan'],
 ['Delete','Remove selection'],['Esc','Dismiss inspector'],['Ctrl Enter','Focus mode']]
const uid=()=>newId()

type DeskEntry={caseId:string;submap:string;trail:string[];camera?:Data['camera']}
function requestedMap(){
  return new URLSearchParams(location.search).get('submap')||''
}
function deskUrl(caseId:string,submap:string){
  return caseUrl(caseId)+(submap?'&submap='+encodeURIComponent(submap):'')
}
function readEntry(caseId:string,submap:string):DeskEntry{
  const saved=window.history.state?.desk
  if(saved?.caseId===caseId&&saved.submap===submap&&Array.isArray(saved.trail))return saved
  return {caseId,submap,trail:[]}
}
function rememberCamera(caseId:string,submap:string,camera:Data['camera']){
  // A late React Flow callback must never overwrite the destination entry.
  if(requestedMap()!==submap||!camera.zoom)return
  const desk={...readEntry(caseId,submap),camera}
  history.replaceState({...history.state,desk},'')
}

export function Desk({initial}:{initial:Data}){
  return <ReactFlowProvider><Workspace initial={initial}/></ReactFlowProvider>
}

function Workspace({initial}:{initial:Data}){
  const store=useBoard(initial)
  const {board,edit,travel,flush,asData,files,setFiles}=store
  const data=asData()
  const flow=useReactFlow()
  const [tab,setTab]=useState<View>('desk')
  const sourceId=Number(new URLSearchParams(location.search).get('source'))
  const [modal,show]=useState<Modal|undefined>(sourceId&&initial.domain_id?'domain':undefined)
  const [currentMap,setMap]=useState(requestedMap)
  const parent=board.cards.some(c=>c.id===currentMap)?currentMap:''
  const owner=board.cards.find(c=>c.id===parent)
  const crumbs:Card[]=[]
  for(let item=owner;item;item=board.cards.find(c=>c.id===item?.parent))crumbs.unshift(item)
  const [answer,setAnswer]=useState('')
  const [scope,setScope]=useState('*')
  const [activity,setActivity]=useState(false)
  const submaps=useMemo(()=>new Set([...board.cards,...board.annotations].flatMap(c=>c.parent?[c.parent]:[])),[board.cards,board.annotations])
  const localCards=board.cards.filter(c=>(c.parent||'')===parent)
  const [assessment,setAssessment]=useState(Number(new URLSearchParams(location.search).get('assessment'))||null)
  const [source,setSource]=useState(sourceId)
  const [left,setLeft]=useState(false)
  const [focus,setFocus]=useState(false)
  const [selected,selection]=useState<string[]>([])
  const [chosen,pick]=useState<string>()
  const [link,pickLink]=useState<string>()
  const [fresh,setFresh]=useState(false)
  const [query,setQuery]=useState('')
  const [otherCases,setOtherCases]=useState<{id:string;title:string;objective:string;search:string[]}[]>([])
  useEffect(()=>{
    if(modal!=='search')return
    api<typeof otherCases>().then(setOtherCases).catch(e=>setError(e.message))
  },[modal])
  const [category,setCategory]=useState('')

  const [filter,filterBy]=useState('')
  const [stateFilter,setStateFilter]=useState('')
  const [relation,setRelation]=useState('')
  const [isolate,setIsolate]=useState(false)
  const [error,setError]=useState('')
  const [pending,setPending]=useState(false)
  const [fullscreen,setFull]=useState(!!document.fullscreenElement)
  const [effects,setEffects]=useState(localStorage.getItem('desk-motion')!=='off')
  const [from,setFrom]=useState('')
  const [to,setTo]=useState('')
  const [report,setReport]=useState(new URLSearchParams(location.search).get('page')==='report')
  const [info,updateInfo]=useState({title:data.title,objective:data.objective,conclusion:data.conclusion})
  const [trash,setTrash]=useState<string[]>([])
  const [upload,setUpload]=useState(false)
  const fileInput=useRef<HTMLInputElement>(null)
  const pane=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    const target=new URLSearchParams(location.search).get('record')
    if(target)jump(target)
  },[initial.id])
  const search=useRef<HTMLInputElement>(null)
  const graph=tab==='graph'
  const locked=initial.archived
  const active=data.cards.find(c=>c.id===chosen)
  const connection=data.links.find(l=>l.id===link)
  const inspector=!!(active||connection)
  const duration=!effects||matchMedia('(prefers-reduced-motion: reduce)').matches?0:250
  const names=new Map(data.cards.map(c=>[c.id,c.title]))
  const matches=useMemo(()=>{
    const text=query.toLowerCase().trim()
    const ids=new Set<string>()
    for(const c of board.cards){
      if(category&&c.tag!==category||filter&&filter!==c.kind||stateFilter&&stateFilter!==c.status)continue
      if([c.title,c.tag,c.text,c.notes,c.source,c.url,c.status,c.reason,data.files.find(f=>f.digest===c.file)?.name,types[c.kind][0],c.event,c.published]
        .some(s=>s?.toLowerCase().includes(text)))ids.add(c.id)
    }
    if(text&&!category&&!filter&&!stateFilter)board.links.forEach(l=>{
      if((l.label+' '+l.description).toLowerCase().includes(text)){ids.add(l.source);ids.add(l.target)}
    })
    return ids
  },[query,category,filter,stateFilter,board.cards,board.links,files])
  const results=data.cards.filter(c=>matches.has(c.id))
  const graphBoard=useMemo(()=>{
    if(!graph){
      const cards=board.cards.filter(c=>(c.parent||'')===parent)
      const ids=new Set(cards.map(c=>c.id))
      return {...board,cards,links:board.links.filter(l=>ids.has(l.source)&&ids.has(l.target)),
        camera:readEntry(initial.id,parent).camera??(owner?(owner.viewport||{} as Data['camera']):board.camera)}
    }
    const edges=board.links.filter(e=>!relation||relation===e.kind)
    const visible=new Set<string>()
    if(isolate&&chosen){
      visible.add(chosen)
      edges.forEach(e=>{if([e.source,e.target].includes(chosen)){visible.add(e.source);visible.add(e.target)}})
    }
    const items=board.cards.filter(c=>(!filter||c.kind===filter)&&(!visible.size||visible.has(c.id)))
    const ids=new Set(items.map(c=>c.id))
    const links=edges.filter(e=>ids.has(e.source)&&ids.has(e.target))
    // Layer each component by distance from its most connected card.
    const adj=new Map(items.map(c=>[c.id,new Set<string>()]))
    links.forEach(e=>{adj.get(e.source)?.add(e.target);adj.get(e.target)?.add(e.source)})
    const sorted=[...items].sort((a,b)=>adj.get(b.id)!.size-adj.get(a.id)!.size||a.title.localeCompare(b.title))
    const placed=new Set<string>(), positions=new Map<string,XYPosition>()
    // Pack independent components into shelves. Wrap broad levels to limit fan-out.
    const limit=Math.ceil(Math.sqrt(items.length))*300
    let left=0,top=0,bottom=0
    for(const root of sorted){
      if(placed.has(root.id))continue
      let level=[root.id],x=0,height=0
      placed.add(root.id)
      const component:string[]=[]
      while(level.length){
        const next:string[]=[],rows=Math.ceil(Math.sqrt(level.length*2))
        level.forEach((id,i)=>{
          component.push(id)
          positions.set(id,{x:x+Math.floor(i/rows)*222,y:(i%rows-(Math.min(rows,level.length)-1)/2)*90})
          adj.get(id)?.forEach(key=>{if(!placed.has(key)){placed.add(key);next.push(key)}})
        })
        height=Math.max(height,Math.min(rows,level.length)*90)
        x+=Math.ceil(level.length/rows)*222+50
        level=next
      }
      if(left&&left+x>limit){left=0;top=bottom+55}
      for(const id of component){
        const pos=positions.get(id)!
        pos.x+=left;pos.y+=top+height/2
      }
      bottom=Math.max(bottom,top+height)
      left+=x+30
    }
    return {...board,links,cards:items.map(c=>({...c,...positions.get(c.id),width:182,height:58}))}
  },[graph,board,relation,filter,isolate,chosen,parent,owner])
  const select=useCallback((id?:string,created=false)=>{
    setFresh(created);pick(id);pickLink(undefined);selection(id?[id]:[])
  },[])
  const [textId,setTextId]=useState('')
  const curtain=useRef<HTMLDivElement>(null)
  const transitioning=useRef(false)
  const beforeFocus=useRef<{id:string;view:Data['camera']}|null>(null)
  const focusTimer=useRef(0)
  useEffect(()=>()=>clearTimeout(focusTimer.current),[])
  function chooseText(id:string){
    if(id)select()
    setTextId(id)
  }
  function addText(){
    const box=pane.current?.querySelector('.react-flow')?.getBoundingClientRect()
    if(!box||locked||board.annotations.length>=250)return
    const center=flow.screenToFlowPosition({x:box.left+box.width/2,y:box.top+box.height*.35})
    const id=uid()
    edit({annotations:[...board.annotations,{id,graph,parent:graph?null:parent||null,text:'',color:'#dbbc81',
      x:Math.round(center.x)-155,y:Math.round(center.y)-45,width:310,height:90,size:20,align:'left',bold:false,italic:false,underline:false}]})
    chooseText(id)
  }
  function focusCard(id:string){
    if(transitioning.current)return
    beforeFocus.current={id,view:flow.getViewport()}
    clearTimeout(focusTimer.current)
    // Wait until the inspector has taken its share of the available width.
    focusTimer.current=window.setTimeout(()=>{
      select(id)
      requestAnimationFrame(()=>{
        const node=flow.getNode(id)
        const rect=pane.current?.querySelector('.react-flow')?.getBoundingClientRect()
        if(!rect||!node||transitioning.current)return
        const w=node.width||270,h=node.height||174
        // The inspector can resize the pane one frame before React Flow measures it.
        const zoom=Math.max(.08,Math.min(graph?1.9:1.48,rect.width*.73/w,rect.height*.66/h))
        void flow.setViewport({zoom,x:rect.width/2-(node.position.x+w/2)*zoom,
          y:rect.height/2-(node.position.y+h/2)*zoom},
          {duration:duration?430:0,interpolate:'linear',ease:t=>1-Math.pow(1-t,4)})
      })
    },190)
  }
  function edge(id:string,created=false){
    pick(undefined);pickLink(id);selection([]);setFresh(created)
  }
  function switchTo(v:View){
    clearTimeout(focusTimer.current);setTextId('');beforeFocus.current=null
    setCategory('');setTab(v);setQuery('');filterBy('');setStateFilter('');setIsolate(false);setRelation('')
    select();show(undefined)
  }
  // popstate already selected the destination entry. Only animate and display it.
  const pendingRestore=useRef(false)
  const restoreDesk=useRef<()=>void>(()=>{})
  useEffect(()=>{
    function restore(){
      if(transitioning.current){
        pendingRestore.current=true
        return
      }
      const next=requestedMap()
      if(next!==parent)void travelDesk(next,true)
    }
    restoreDesk.current=restore
    window.addEventListener('popstate',restore)
    return ()=>window.removeEventListener('popstate',restore)
  })
  useEffect(()=>{
    if(currentMap!==parent){
      // A card can have been removed since this URL was saved.
      history.replaceState({},'',deskUrl(initial.id,parent))
      setMap(parent)
    }
  },[currentMap,parent,initial.id])
  function displayDesk(next:string){
    switchTo('desk')
    setReport(false)
    setMap(next)
  }
  function navigate(next:string){
    if(next!==parent){
      const entry=readEntry(initial.id,parent)
      const desk:DeskEntry={caseId:initial.id,submap:next,trail:[...entry.trail,parent]}
      history.pushState({desk},'',deskUrl(initial.id,next))
    }
    displayDesk(next)
  }
  async function travelDesk(next:string,restoring=false){
    if(transitioning.current||next===parent)return
    clearTimeout(focusTimer.current)
    const isAncestor=(id:string)=>!id||crumbs.some(c=>c.id===id)
    const reverse=isAncestor(next)
    if(!restoring&&reverse){
      const {trail}=readEntry(initial.id,parent)
      const ancestor=trail.lastIndexOf(next)
      if(ancestor>=0){
        // Only popstate animates a breadcrumb traversal.
        if(tab==='desk')cameraChanged(flow.getViewport())
        history.go(ancestor-trail.length)
        return
      }
    }
    if(!restoring&&!reverse&&['training-sakura-room','sakura-demonstration'].includes(data.id)&&!submaps.has(next)&&chosen!==next){
      focusCard(next)
      return
    }
    const shade=curtain.current
    const stage=pane.current?.querySelector<HTMLElement>('.react-flow')
    const saved=beforeFocus.current
    const previous=saved?.id===next?saved.view:flow.getViewport()
    beforeFocus.current=null
    const remember=()=>{
      // Rapid traversal during fade-out resolves under the same opaque curtain.
      if(restoring||pendingRestore.current){
        pendingRestore.current=false
        const destination=requestedMap()
        displayDesk(destination)
        return isAncestor(destination)
      }
      if(tab==='desk')cameraChanged(previous)
      navigate(next)
      return reverse
    }
    if(!stage||!shade||!duration||matchMedia('(prefers-reduced-motion: reduce)').matches){remember();return}
    transitioning.current=true
    const frame=()=>new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()))
    const bounds=stage.getBoundingClientRect()
    const target=flow.getNode(next)
    const point=target&&flow.flowToScreenPosition({x:target.position.x+(target.width||270)/2,y:target.position.y+(target.height||174)/2})
    const origin=point?(point.x-bounds.left)+'px '+(point.y-bounds.top)+'px':'50% 50%'
    const out=stage.animate([{transformOrigin:origin,scale:'1'},{transformOrigin:origin,scale:reverse?'.62':'2.1'}],
      {duration:330,easing:'cubic-bezier(.4,0,.8,.5)',fill:'forwards'})
    shade.style.pointerEvents='auto'
    const veil=shade.animate([{opacity:0},{opacity:0,offset:.24},{opacity:1}],{duration:330,fill:'forwards'})
    try{
      await veil.finished
      shade.style.opacity='1'
      veil.cancel()
      await frame()
      const returning=remember()
      out.cancel()
      await frame()
      await new Promise(resolve=>setTimeout(resolve,95))
      const entering=pane.current?.querySelector('.react-flow')
      entering?.animate([{scale:returning?'1.55':'.8'},{scale:'1'}],{duration:410,easing:'cubic-bezier(.16,.8,.24,1)'})
      shade.style.opacity='0'
      await shade.animate([{opacity:1},{opacity:0}],{duration:410,easing:'ease-out'}).finished
    }finally{
      out.cancel()
      shade.style.opacity='0'
      shade.style.pointerEvents='none'
      transitioning.current=false
      // A traversal during fade-in must not start a competing animation.
      if(pendingRestore.current){
        pendingRestore.current=false
        restoreDesk.current()
      }
    }
  }
  function cameraChanged(viewport:Data['camera']){
    if(requestedMap()!==parent)return
    rememberCamera(initial.id,parent,viewport)
    if(locked)return
    if(parent)edit(b=>({cards:b.cards.map(c=>c.id===parent?{...c,viewport}:c)}),'camera')
    else edit({camera:viewport},'camera')
  }
  function jump(id:string){
    const c=board.cards.find(c=>c.id===id)
    if(!c)return
    if(tab!=='desk'||(c.parent||'')!==parent)navigate(c.parent||'')
    show(undefined);select(id);setLeft(false)
    window.setTimeout(()=>{const rect=pane.current?.getBoundingClientRect()
      if(rect)void flow.setCenter(c.x+c.width/2,c.y+c.height/2,{zoom:Math.min(1.15,(rect.width-48)/c.width),duration})
    },80)
  }
  function add(kind:Kind='note',position?:XYPosition,props:Partial<Card>={}){
    if(locked)return
    const rect=pane.current?.getBoundingClientRect()
    const center=rect?flow.screenToFlowPosition({x:rect.left+rect.width*.43,y:rect.top+rect.height*.46}):{x:150,y:110}
    let x=position?.x??center.x-135,y=position?.y??center.y-86
    const overlaps=()=>localCards.some(c=>x<c.x+c.width+10&&x+284>c.x&&y<c.y+c.height+10&&y+185>c.y)
    for(let i=0;!position&&i<board.cards.length*8&&overlaps();i++){
      const a=(i+1)*2.4, r=190*Math.sqrt(i+1)
      x=center.x-135+Math.cos(a)*r;y=center.y-86+Math.sin(a)*r
    }
    const c={...card(kind,x,y),parent:parent||null,...props}
    edit({cards:[...board.cards,c]})
    setTab('desk');setLeft(false);show(undefined);select(c.id,true)
    setTimeout(()=>{if(!position)jumpNew(c)},100)
  }
  function jumpNew(c:Card){
    const rect=pane.current?.getBoundingClientRect()
    if(!rect)return
    const pos=flow.flowToScreenPosition({x:c.x,y:c.y})
    if(pos.x<rect.x||pos.x+c.width*flow.getZoom()>rect.right||pos.y<rect.y+60||pos.y+180>rect.bottom)
      void flow.setCenter(c.x+c.width/2,c.y+c.height/2,{zoom:Math.min(1,(rect.width-36)/c.width),duration})
  }
  function update(p:Partial<Card>,field=''){
    if('parent' in p&&chosen){
      const dest=p.parent||''
      const y=Math.max(0,...board.cards.filter(c=>(c.parent||'')===dest).map(c=>c.y+c.height+60))
      edit({cards:board.cards.map(c=>c.id===chosen?{...c,parent:p.parent,x:0,y}:c)})
      navigate(dest);select(chosen);return
    }
    const claim=Object.keys(p).some(k=>['title','text','source','url','published','event'].includes(k))
    edit({cards:board.cards.map(c=>c.id===chosen?
      {...c,...p,...(claim&&c.status!=='Unreviewed'?{status:'Unreviewed',reason:''}:{})}:c)},field&&chosen+field)
  }
  function updateLink(p:Partial<Link>){
    edit({links:board.links.map(e=>e.id===link?{...e,...p}:e)},link+Object.keys(p)[0])
  }
  function connect(source:string,target:string,kind:Link['kind']='related',label=relations[kind]){
    if(!source||!target||source===target||locked)return
    const l:Link={id:uid(),source,target,label,kind,description:''}
    edit({links:[...board.links,l]})
    show(undefined);edge(l.id,true)
  }
  function askConnect(){
    setFrom(chosen||selected[0]||board.cards[0]?.id||'')
    setTo(selected[1]||'');show('link')
  }
  function remove(ids:string[]){
    if(locked)return
    setTrash(ids);show('remove')
  }
  function confirmRemove(){
    const drop=new Set(trash)
    edit({annotations:board.annotations.map(t=>t.parent&&drop.has(t.parent)?{...t,parent:null}:t),cards:board.cards.filter(c=>!drop.has(c.id)).map(c=>c.parent&&drop.has(c.parent)?{...c,parent:null}:c),links:board.links.filter(l=>!drop.has(l.source)&&!drop.has(l.target)&&(drop.size||link!==l.id))})
    show(undefined);select()
  }
  function duplicate(id:string){
    const c=board.cards.find(x=>x.id===id)
    if(!c)return
    if(c.evidence_id){setError('Use Connect to reference the existing domain record.');return}
    const {original,digest,created,updated,...copy}=c
    add(c.kind, {x:c.x+45,y:c.y+48}, {...copy,poc:null,viewport:null,finding:false,confidence:null,id:uid(),x:c.x+45,y:c.y+48,title:('Copy of '+c.title).slice(0,160),status:'Unreviewed',reason:''})
  }
  async function attach(file?:File){
    if(!file||locked||upload)return
    try{
      setUpload(true);setError('')
      if(file.size>5242880)throw new Error('Choose a file up to 5 MiB.')
      const content=await new Promise<string>((resolve,reject)=>{
        const reader=new FileReader()
        reader.onload=()=>resolve(String(reader.result).split(',')[1])
        reader.onerror=()=>reject(new Error('File could not be read.'))
        reader.readAsDataURL(file)
      })
      await flush()
      const result=await api<FileInfo>('/'+data.id+'/files',{name:file.name,data:content})
      if(result.duplicate){
        const prior=store.ref.current.cards.find(c=>c.file===result.digest)
        if(prior){jump(prior.id);setError('Identical file already stored. Opened its card.');return}
      }
      store.setFiles(prev=>prev.some(f=>f.digest===result.digest)?prev:[...prev,result])
      add(result.media.startsWith('image/')?'image':'document',undefined,{title:result.name.slice(0,160),source:result.name,file:result.digest})
    }catch(e){setError((e as Error).message)}
    finally{setUpload(false)}
  }
  function settings(){
    updateInfo({title:data.title,objective:data.objective,conclusion:data.conclusion});show('info')
  }
  function fit(){pane.current?.querySelector<HTMLButtonElement>('button[title="Fit all (F)"]')?.click()}
  async function presentation(){
    try{await flush();setReport(true);show(undefined)}catch{/* save state provides recovery */}
  }
  useEffect(()=>{
    const change=()=>setFull(!!document.fullscreenElement)
    document.addEventListener('fullscreenchange',change)
    return ()=>document.removeEventListener('fullscreenchange',change)
  },[])
  useEffect(()=>{
    function keys(e:KeyboardEvent){
      if(report||modal||transitioning.current)return
      const key=e.key.toLowerCase(),mod=e.ctrlKey||e.metaKey
      if(key==='k'&&mod){e.preventDefault();setCategory('');setQuery('');filterBy('');setStateFilter('');show('search');return}
      if(mod&&key==='s'){e.preventDefault();void flush().catch(()=>{});return}
      if(key==='escape'){clearTimeout(focusTimer.current);setTextId('');(e.target as HTMLElement).blur();select();setFocus(false);setLeft(false);return}
      if((e.target as HTMLElement).closest('input,textarea,select,[contenteditable]'))return
      if(mod&&(key==='z'||key==='y')){e.preventDefault();travel(e.shiftKey||key==='y');select();return}
      if(mod&&key==='enter'){e.preventDefault();setFocus(!focus);return}
      if(mod||e.altKey)return
      if(key==='f')fit()
      if(key==='enter'&&(e.target as HTMLElement).classList.contains('react-flow__node')){
        const id=(e.target as HTMLElement).dataset.id
        if(id)select(id)
      }
      if(key==='?')show('help')
      if(!locked&&tab==='desk'){
        if(key==='a')show('add')
        if(key==='n')add()
        if(key==='delete'&&(selected.length||link))remove(selected)
      }
    }
    window.addEventListener('keydown',keys)
    return ()=>window.removeEventListener('keydown',keys)
  })
  if(report)return <Report data={data} save={async change=>{edit(change);await flush()}} back={()=>{history.replaceState(history.state,'',deskUrl(data.id,parent));setReport(false)}}/>
  const list=tab==='library', time=tab==='timeline', canvas=!list&&!time
  const counts=new Map<string,number>()
  for(const l of board.links)for(const id of [l.source,l.target])counts.set(id,(counts.get(id)||0)+1)
  const count=(id:string)=>counts.get(id)||0
  const events=time?chronology({cards:results.filter(c=>scope==='*'||(c.parent||'')===scope)}):[]
  const destinations=<><option value="">Main Desk</option>{data.cards.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</>
  const searchBox=<label className="by-search"><Search/><input type="search" placeholder="Search cards, text, tags…" autoFocus={modal==='search'} ref={search} value={query} onChange={e=>setQuery(e.target.value)}/></label>
  const picker=<div className="by-picker">
    {kinds.map(kind=>{const [name,Icon,color]=types[kind];return <button key={kind} onClick={()=>add(kind)}><Icon color={color}/>{name}</button>})}
    <button disabled={upload} onClick={()=>fileInput.current?.click()}><Paperclip/>Attach file</button></div>
  const resultsList=<div className="by-results">
    {!results.length&&<p>No matching records.</p>}
    {results.map(c=>{const [name,Icon,color]=types[c.kind];return <button key={c.id} onClick={()=>jump(c.id)}>
      <Icon color={color}/><span><b>{c.title}</b><small>{name} · {c.status}</small></span><ChevronRight/></button>})}
  </div>
  return <div className={'by-desk '+(focus?'focused ':'')+(!effects?'still':'')}>
    <input type="file" hidden ref={fileInput} accept=".png,.jpg,.jpeg,.pdf" onChange={e=>{void attach(e.target.files?.[0]);e.target.value=''}}/>
    {!focus&&<header className="by-desk-header">
      <Brand/><span className="by-separator"/>
      <div className="by-identity">
        <a href={home} onClick={e=>{e.preventDefault();void flush().then(()=>location.assign(home)).catch(()=>{})}}>Investigations <ChevronRight/> {['training-sakura-room','sakura-demonstration'].includes(data.id)?'Demonstration':data.demo?'Fictional demo':data.archived?'Archived':'Investigation Desk'}</a>
        <button title="Investigation details and conclusions" onClick={settings}>{board.title} <ChevronDown/></button>
      </div>
      <div className="row">
        <small className="by-save" aria-live="polite"><CheckCheck/>{locked?'Read only':store.state}</small>
        <button title="Search (Ctrl K)" onClick={()=>show('search')}><Search/></button>
        <button title="Keyboard shortcuts" onClick={()=>show('help')}><Keyboard/></button>
        <button title="Export investigation" onClick={()=>show('export')}><Download/></button>
        <button className="gold" onClick={presentation}><FileText/>Report</button>
      </div>
    </header>}
    {(store.error||error)&&<div role="alert" className="by-alert">{store.error||error}
      {store.error?<><button onClick={()=>void flush().catch(()=>{})}>Retry save</button>
        <button onClick={()=>exportCase(asData())}>Export local edits</button></>:<button onClick={()=>setError('')}><X/></button>}</div>}
    {parent&&<nav className="by-path row" aria-label="Desk path"><button onClick={()=>travelDesk('')}>Main Desk</button>
      {crumbs.map(c=><button key={c.id} onClick={()=>travelDesk(c.id)}><ChevronRight/>{c.title}</button>)}</nav>}
    <div className="by-work">
      {!focus&&<aside className={'by-rail '+(left?'expanded':'')}>
        <button title={left?'Collapse navigation':'Expand navigation'} onClick={()=>setLeft(!left)}><PanelLeft/><span>Navigation</span></button>
        <hr/>
        {tabs.map(([id,name,Icon])=><button key={id} title={name} aria-pressed={tab===id} onClick={()=>switchTo(id)}><Icon/><span>{name}</span></button>)}
        <hr/><button title="Case details" onClick={settings}><Settings2/><span>Case details</span></button>
        {data.domain_id&&<a href={'?investigation='+data.domain_id} title="Domain research"><Globe2/><span>Domain research</span></a>}
        <div className="spacer"/>
        <button title="Focus mode" onClick={()=>{select();setFocus(true)}}><Focus/><span>Focus mode</span></button>
        {document.fullscreenEnabled&&<button title="Toggle fullscreen" onClick={()=>void (fullscreen?document.exitFullscreen():document.documentElement.requestFullscreen()).catch(e=>setError(e.message))}>
          {fullscreen?<Minimize/>:<Maximize/>}<span>Fullscreen</span></button>}
      </aside>}
      <main className="by-stage" ref={pane} onDragOver={e=>{e.preventDefault()}}
        onDrop={e=>{e.preventDefault();if(e.dataTransfer.files[0])void attach(e.dataTransfer.files[0])}}>
        <div className="by-curtain" ref={curtain} aria-hidden="true"/>
        {canvas?<><Canvas submaps={submaps} textId={textId} chooseText={chooseText} focusCard={focusCard} key={tab+parent} cameraChanged={cameraChanged} enter={travelDesk} data={{...data,...graphBoard,annotations:board.annotations.filter(t=>graph?t.graph:!t.graph&&(t.parent||'')===parent)}} store={store} select={select}
          link={link} chosen={chosen} edge={edge} connect={connect} selected={selected} selection={selection}
          tools={()=>show('add')} addNote={xy=>add('note',xy)} remove={remove} duplicate={duplicate}
          focus={()=>setFocus(!focus)} graph={graph} highlight={query?matches:null}/>
          <div className="by-float by-top row">
            {!locked&&<button title="Add canvas text" disabled={board.annotations.length>=250} onClick={addText}>Text</button>}
            {focus&&<button title="Exit focus" onClick={()=>setFocus(false)}><Minimize/></button>}
            {!graph&&!locked&&<>
              <button className="gold" onClick={()=>show('add')} title="Add card (A)"><Plus/>Add card</button>
              <button title="New note (N)" onClick={()=>add()}><StickyNote/></button>
              <button title="Attach image or PDF" disabled={upload} onClick={()=>fileInput.current?.click()}><Paperclip/></button>
              <button title="Connect cards" disabled={board.cards.length<2} onClick={askConnect}><Link2/></button><i/>
              <button disabled={!store.canUndo} title="Undo" onClick={()=>{travel();select()}}><Undo2/></button>
              <button disabled={!store.canRedo} title="Redo" onClick={()=>{travel(true);select()}}><Redo2/></button>
            </>}
            {graph&&<>
              <select aria-label="Relationship" value={relation} onChange={e=>setRelation(e.target.value)}><option value="">All connections</option>
                {Object.entries(relations).map(([id,name])=><option key={id} value={id}>{name}</option>)}</select>
              <select aria-label="Card type" value={filter} onChange={e=>filterBy(e.target.value)}><option value="">All types</option>
                {kinds.map(k=><option key={k} value={k}>{types[k][0]}</option>)}</select>
              <button disabled={!active&&!isolate} aria-pressed={isolate} onClick={()=>setIsolate(!isolate)}>Isolate</button>
              <button onClick={fit}>Fit</button></>}
            {selected.length>1&&!locked&&!graph&&<button onClick={()=>show('group')}>Group</button>}
            {selected.length>1&&!locked&&!graph&&<button title="Remove selection" onClick={()=>remove(selected)}><Trash2/>{selected.length}</button>}
            {locked&&!graph&&<span><Lock/>Archived · read only</span>}
          </div>
          {!graph&&!localCards.length&&!board.annotations.some(t=>!t.graph&&(t.parent||'')===parent)&&<div className="by-blank"><LayoutGrid/><h2>Start with a single record</h2>
            <p>{board.objective||'Capture a statement, document or idea. Drag between cards to connect them.'}</p>
            {!locked&&<button className="gold" onClick={()=>show('add')}><Plus/>Add first card</button>}</div>}
          <small className="by-caption">{graph?'Relationship graph':'Investigation Desk'} · {graphBoard.cards.length} cards · {graphBoard.links.length} connections</small>
        </>:<div className="by-library"><header className="row spread"><h1>{time?'Timeline':'Evidence library'}</h1>
          {!locked&&<button className="gold" onClick={()=>show(time?'event':'add')}><Plus/>{time?'Add event':'Add card'}</button>}</header>
          <div className="row by-refine">{searchBox}
            <select aria-label="Category" value={category} onChange={e=>setCategory(e.target.value)}>
              <option value="">All categories</option>{[...new Set(board.cards.map(c=>c.tag).filter(Boolean))].sort().map(tag=><option key={tag}>{tag}</option>)}</select>
            <select aria-label="Filter card type" value={filter} onChange={e=>filterBy(e.target.value)}>
              <option value="">All types</option>{kinds.map(k=><option key={k} value={k}>{types[k][0]}</option>)}</select>
            <select aria-label="Filter review" value={stateFilter} onChange={e=>setStateFilter(e.target.value)}>
              <option value="">All statuses</option>{states.map(s=><option key={s}>{s}</option>)}</select></div>
          <div className="row spread"><small>{results.length} of {board.cards.length} records</small>
          {time&&<select aria-label="Timeline scope" value={scope} onChange={e=>setScope(e.target.value)}><option value="*">Whole investigation</option>{destinations}</select>}</div>
          {time?events.map(e=><button key={e.card.id+e.type} className="by-event" onClick={()=>jump(e.card.id)}>
            <time>{e.time!.length===10?e.time:stamp(e.time!)}</time><small>{e.type}</small>{e.card.title}<ArrowRight/></button>):resultsList}
          {time&&!events.length&&<p>No matching dates.</p>}
        </div>}
      </main>
      {(active||connection)&&<Inspector enter={travelDesk} data={data} card={active} link={connection} fresh={fresh} close={()=>select()}
        update={update} updateLink={updateLink} jump={jump} inspectLink={edge} remove={()=>remove(active?[active.id]:[])} connect={askConnect}/>}
    </div>
    {modal&&<Dialog close={()=>show(undefined)} title={{domain:'Add to investigation',event:'Add event',group:'Group selected cards',add:'Add to Desk',link:'Connect cards',info:'Investigation details',remove:'Remove selection?',help:'Keyboard shortcuts',export:'Export investigation',search:'Search investigation',recovery:'Recovery',attach:'Files'}[modal]}>
      {modal==='event'&&<form className="fields" onSubmit={e=>{
        e.preventDefault()
        const f=new FormData(e.currentTarget)
        const c={...card('event',0,0),title:String(f.get('title')).trim(),event:String(f.get('date')),parent:String(f.get('desk'))||null}
        c.y=Math.max(0,...board.cards.filter(x=>(x.parent||null)===c.parent).map(x=>x.y+x.height+55))
        const refs=f.getAll('refs').map(key=>({id:uid(),source:String(key),target:c.id,label:'Documents event',description:'',kind:'supports' as const}))
        edit({cards:[...board.cards,c],links:[...board.links,...refs]})
        show(undefined);setQuery('');setCategory('');filterBy('');setStateFilter('');setScope(c.parent||'')
      }}>
        <label>Event title<input name="title" required maxLength={160} pattern=".*\S.*"/></label>
        <label>Event date<input type="date" name="date" required/></label>
        <label>Place on<select name="desk" defaultValue={scope==='*'?parent:scope}>{destinations}</select></label>
        <label>Supporting records (optional)<select multiple name="refs">{data.cards.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
        <button className="gold">Save event</button>
      </form>}
      {modal==='domain'&&(()=>{
        const r=data.sources.find(item=>item.id===source)
        const prior=data.cards.find(c=>c.evidence_id===source&&(c.assessment_id||null)===assessment)
        if(!r)return <p>This source is unavailable in the linked investigation.</p>
        if(prior)return <button onClick={()=>jump(prior.id)}>Open existing reference / {prior.title}</button>
        if(locked)return <p>Restore the archived investigation before adding a reference.</p>
        return <form className="fields" onSubmit={e=>{
          e.preventDefault()
          const dest=String(new FormData(e.currentTarget).get('desk'))
          navigate(dest)
          const y=Math.max(0,...board.cards.filter(c=>(c.parent||'')===dest).map(c=>c.y+c.height+60))
          add('evidence',{x:0,y},{parent:dest||null,assessment_id:assessment,evidence_id:r.id,title:(r.source_label+' #'+r.id).slice(0,160),source:r.source_label,
            category:'Technical',text:'Recorded source / '+(r.source_event_at||r.ingested_at)+' / SHA-256 '+r.payload_sha256})
          history.replaceState(history.state,'',deskUrl(data.id,dest))
        }}>
          <p>{r.source_label} / Evidence #{r.id}</p><label>Place on<select name="desk" defaultValue={parent}>{destinations}</select></label>
          <button className="gold">Add to investigation</button>
        </form>
      })()}
      {modal==='add'&&<>{picker}<p>Drop a PNG, JPEG or PDF on the Desk. Up to 5 MiB per file.</p>
        {data.sources.length>0&&<details><summary>Preserved domain evidence ({data.sources.length})</summary>
          {data.sources.map(r=><button key={r.id} onClick={()=>{setAssessment(null);setSource(r.id);show('domain')}}>
            #{r.id} {r.source_label}</button>)}</details>}
        {error&&<p role="alert">{error}</p>}</>}
      {modal==='search'&&<>{searchBox}
        {!!query.trim()&&<div className="by-results">{otherCases.filter(c=>c.id!==data.id&&[c.title,c.objective,...c.search]
          .some(s=>s.toLowerCase().includes(query.toLowerCase().trim()))).map(c=>
            <button key={c.id} onClick={()=>void flush().then(()=>location.assign(caseUrl(c.id))).catch(()=>{})}><FolderOpen/>{c.title}<ArrowUpRight/></button>)}</div>}{resultsList}
        <div className="by-results">{data.links.filter(e=>(e.label+' '+e.description).toLowerCase().includes(query.toLowerCase())).map(l=>
          <button key={l.id} onClick={()=>{jump(l.source);edge(l.id)}}><Link2/>{names.get(l.source)} → {l.label} → {names.get(l.target)}</button>)}</div>
        <a href={home+'?q='+encodeURIComponent(query)}>Search all investigations <ArrowUpRight/></a></>}
      {modal==='link'&&<form className="fields" onSubmit={e=>{
        e.preventDefault()
        const values=new FormData(e.currentTarget),kind=values.get('kind') as Link['kind']
        connect(from,to,kind,String(values.get('label')).trim()||relations[kind])
      }}>
        <label>From<select value={from} onChange={e=>{setFrom(e.target.value);setTo('')}}>{data.cards.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
        <label>Relationship<select name="kind">{Object.entries(relations).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
        <label>To<select required value={to} onChange={e=>setTo(e.target.value)}><option value="">Select a card</option>
          {data.cards.filter(c=>c.id!==from).map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
        <label>Custom label<input name="label" maxLength={120}/></label>
        <button className="gold">Create connection<ArrowRight/></button></form>}
      {modal==='info'&&<form className="fields" onSubmit={e=>{e.preventDefault();edit(info);show(undefined)}}>
        <details onToggle={e=>setActivity(e.currentTarget.open)}><summary>Case activity and modification history</summary>
          <p>Created {stamp(data.created)} / Last saved {stamp(data.updated)}</p>
          {activity&&<HistoryPanel data={data}/>}</details>
        {['training-sakura-room','sakura-demonstration'].includes(data.id)&&<><label>What is the file extension of the Task 2 tip-off?<input value={answer} placeholder="File extension" onChange={e=>setAnswer(e.target.value)}/></label>
          {answer&&<p role="status">{answer.trim().toLowerCase().replace(/^\./,'')==='svg'?'Correct. A filename establishes the extension, not authorship.':'Inspect the linked filename in Tip-off.'}</p>}</>}
        {data.id==='training-sakura'&&<><label>Which lot was dispatched?<input value={answer} placeholder="Three digits" onChange={e=>setAnswer(e.target.value)}/></label>
          {answer&&<p role="status">{answer.trim()==='417'?'Correct. Both dispatch records agree. Delivery remains unresolved.':'Compare the outgoing label with the register.'}</p>}</>}
        {['training-sakura-room','sakura-demonstration'].includes(data.id)?<p>OSINT Dojo training prompts with Bayyinah teaching diagrams and illustrative confidence scores.</p>:data.demo&&<p>Fictional demonstration. Keep real evidence in a separate investigation.</p>}
        <fieldset disabled={locked} className="fields">
          <label>Title<input required pattern=".*\S.*" maxLength={160} value={info.title} onChange={e=>updateInfo({...info,title:e.target.value})}/></label>
          <label>Objective<textarea maxLength={16000} value={info.objective} onChange={e=>updateInfo({...info,objective:e.target.value})}/></label>
          <label>Investigator conclusion<textarea rows={5} maxLength={16000} placeholder="Summarize the evidence and outstanding questions." value={info.conclusion} onChange={e=>updateInfo({...info,conclusion:e.target.value})}/></label>
          <button className="gold">Save changes</button>
        </fieldset>
      </form>}
       {modal==='group'&&<form className="fields" onSubmit={e=>{
        e.preventDefault()
        const tag=String(new FormData(e.currentTarget).get('tag')||'').trim()
        const ids=new Set(selected)
        const group=board.cards.filter(c=>ids.has(c.id)).sort((a,b)=>a.y-b.y||a.x-b.x)
        const x=Math.min(...group.map(c=>c.x)),y=Math.min(...group.map(c=>c.y))
        const columns=Math.ceil(Math.sqrt(group.length))
        const dx=Math.max(...group.map(c=>c.width))+75,dy=Math.max(...group.map(c=>c.height))+80
        const positions=new Map(group.map((c,i)=>[c.id,{tag,x:x+i%columns*dx,y:y+Math.floor(i/columns)*dy}]))
        edit({cards:board.cards.map(c=>positions.has(c.id)?{...c,...positions.get(c.id)}:c)})
        show(undefined)
      }}><p>Arrange {selected.length} cards together and assign a shared category. Undo will recover their previous positions.</p>
        <label>Category<input required name="tag" maxLength={60} autoFocus pattern=".*\S.*"/></label>
        <button className="gold">Group and arrange</button></form>}
      {modal==='remove'&&<div className="fields"><p>{trash.length?'Remove '+trash.length+' card(s) and their connections from this Desk? Children of removed cards return to the main Desk. Preserved originals and files remain in the local database.':'Remove this connection?'}</p>
        <button className="danger" onClick={confirmRemove}>Remove</button></div>}
      {modal==='export'&&<div className="fields">
        <button onClick={presentation}><FileText/>View printable investigation report</button>
        <button onClick={()=>exportCase(asData())}><FileJson/>Download JSON with source references</button>
        <p>Use a full database backup to preserve original files and review history.</p>
        <code>python bayyinah.py --backup</code></div>}
      {modal==='help'&&<div className="fields">{shortcuts.map(([key,desc])=><div key={key} className="row spread">{desc}<kbd>{key}</kbd></div>)}
        <button onClick={()=>{setEffects(!effects);localStorage.setItem('desk-motion',effects?'off':'on')}}>Decorative motion · {effects?'On':'Off'}</button></div>}
    </Dialog>}
  </div>
}
