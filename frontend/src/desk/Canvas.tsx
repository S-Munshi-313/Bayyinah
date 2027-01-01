import { TextLayer } from './CanvasText'
import { memo, useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent } from 'react'
import { ReactFlow, Handle, NodeResizer, Position, ConnectionMode, SelectionMode, Background,
  BaseEdge, getBezierPath, EdgeLabelRenderer, MiniMap, MarkerType, Panel, useReactFlow, useViewport,
  type Node, type NodeProps, type Edge, type EdgeProps, type NodeChange, type XYPosition } from '@xyflow/react'
import { CheckCircle2, ChevronDown, ChevronRight, Expand, Focus, GripHorizontal, Link2, Map, Maximize, Minus,
  Plus, Redo2, Scan, Undo2, MousePointer2, MoreHorizontal, Hand, Paperclip, Copy, Trash2 } from 'lucide-react'
import { colors, relations, types, tones, fileUrl, type Card, type Link, type Data } from './model'
import type { useBoard } from './useBoard'

type Item=Node<{card:Card; compact:boolean; nested:boolean; image?:string; near:boolean; active:boolean; locked:boolean; highlighted:boolean},'record'>
type Wire=Edge<{link:Link; state:string; compact:boolean; inspect:(id:string)=>void},'wire'>
const sides=[Position.Left,Position.Right,Position.Top,Position.Bottom]
const EvidenceCard=memo(function EvidenceCard({data,selected}:NodeProps<Item>){
  const {card:c,image,near,active,locked,highlighted}=data
  const [name,Icon,color]=types[c.kind]
  if(data.compact)return <div title={c.title} className={'by-node '+(near?'near ':'')+(active||selected||highlighted?'active':'')} style={{'--tone':color} as CSSProperties}>
    {sides.map(position=><Handle key={position} type="source" position={position} id={position} isConnectable={false}/>)}
    <Icon/><div><small>{name}</small><strong>{c.title}</strong></div>
  </div>
  return <div className={'by-card '+(near?'near ':'')+(active?'active ':'')+(highlighted?'match ':'')}
      style={{'--tone':color} as CSSProperties}>
    <NodeResizer isVisible={selected&&!locked} minWidth={212} minHeight={132} maxWidth={1500} maxHeight={1500} color="#c9a66b"/>
    {sides.map(position=><Handle key={position} type="source" position={position} id={position} isConnectable={!locked}/>)}
    <header><span><Icon/>{name}</span>{data.nested?<span className="by-branch"><Map/>Submap</span>:<GripHorizontal/>}</header>
    <h3>{c.title}</h3>
    {image?<img src={image} alt="" draggable={false}/>:<p>{c.original?.result||c.text||c.source||c.url||'Open to add context'}</p>}
    <footer><span style={{color:tones[c.status]}}><i/>{c.status}</span>
      {c.file?<Paperclip/>:<small>{c.tag||c.event||c.source}</small>}</footer>
  </div>
})
const Connection=memo(function Connection(props:EdgeProps<Wire>){
  const {id,data,markerEnd,selected}=props
  const [path,x,y]=getBezierPath(props)
  if(!data)return null
  const {link,state}=data
  return <g className={'by-wire '+state} style={{'--line':colors[link.kind]} as CSSProperties}>
    <BaseEdge id={id} path={path} markerEnd={markerEnd} interactionWidth={22}
      style={{stroke:colors[link.kind],strokeWidth:selected?3:1.7}}/>
    {(!data.compact||state==='bright')&&<EdgeLabelRenderer><span role="button" tabIndex={0} aria-label={'Edit connection '+link.label}
      onClick={e=>{e.stopPropagation();data.inspect(link.id)}}
      onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();data.inspect(link.id)}}}
      className={'by-edge-label '+state+' '+link.kind+' nodrag nopan'}
      style={{transform:'translate(-50%,-50%) translate('+x+'px,'+y+'px)'}}>{link.label}</span></EdgeLabelRenderer>}
  </g>
})
const nodeTypes={record:EvidenceCard}, edgeTypes={wire:Connection}
const marker=Object.fromEntries(Object.entries(colors).map(([k,color])=>[k,{type:MarkerType.ArrowClosed,color,width:14,height:14}]))
const opts={hideAttribution:false}
const fitOptions={padding:0.17,maxZoom:1.06}

function anchor(a:Card,b:Card){
  const dx=(b.x+b.width/2)-(a.x+a.width/2),dy=(b.y+b.height/2)-(a.y+a.height/2)
  return Math.abs(dx)>Math.abs(dy)*1.2 ? dx>0?'right':'left':dy>0?'bottom':'top'
}

type Props={
 submaps:Set<string>;textId:string;chooseText:(id:string)=>void;focusCard:(id:string)=>void
 data:Data; store:ReturnType<typeof useBoard>; select:(id?:string,fresh?:boolean)=>void
 link? : string; chosen?:string; edge:(id:string)=>void; connect:(from:string,to:string)=>void
 selected:string[]; selection:(ids:string[])=>void; tools:()=>void; addNote:(xy:XYPosition)=>void
 remove:(ids:string[])=>void; duplicate:(id:string)=>void; focus:()=>void; enter:(id:string)=>void; cameraChanged:(v:Data["camera"])=>void; graph:boolean; highlight:Set<string>|null
}
function Zoom(){
  const {zoom}=useViewport()
  return <output>{Math.round(zoom*100)}%</output>
}
export function Canvas({submaps,textId,chooseText,focusCard,data,store,select,chosen,link,edge,connect,selected,selection,tools,addNote,remove,duplicate,focus,enter,cameraChanged,graph,highlight}:Props){
  const {edit,travel,canUndo,canRedo}=store
  const flow=useReactFlow<Item,Wire>()
  // First fit must wait for every measured node and the actual pane dimensions.
  // Keep this initial value stable when the save response updates the camera.
  function fitContent(ms:number){
    const boxes=[...data.annotations,...data.cards]
    if(!boxes.length)return
    const x=Math.min(...boxes.map(c=>c.x)),y=Math.min(...boxes.map(c=>c.y))
    const width=Math.max(...boxes.map(c=>c.x+c.width))-x,height=Math.max(...boxes.map(c=>c.y+c.height))-y
    const area=document.querySelector('.by-stage .react-flow')?.getBoundingClientRect()
    if(area)void flow.setCenter(x+width/2,y+height/2,{zoom:Math.min(1.06,area.width/(width*1.22),area.height/(height*1.32)),duration:ms})
  }
  const firstFit=useRef(!data.camera?.zoom)
  useEffect(()=>{
    if(!graph&&!firstFit.current)return
    if(!data.cards.length&&!data.annotations.length)return
    const timer=window.setTimeout(()=>{
      firstFit.current=false
      fitContent(0)
    },65)
    return ()=>clearTimeout(timer)
  },[graph,flow,data.cards.length,data.links.length])
  const [hover,setHover]=useState('')
  const [hand,setHand]=useState(false)
  const [map,setMap]=useState(true)
  const [menu,setMenu]=useState<{id?:string;x:number;y:number}>()
  const [moving,setMoving]=useState<Record<string,Partial<Card>>>({})
  const pending=useRef<Record<string,Partial<Card>>>({})
  const duration=localStorage.getItem('desk-motion')==='off'||matchMedia('(prefers-reduced-motion: reduce)').matches?0:240
  const locked=data.archived||graph
  const picked=hover||chosen
  const near=useMemo(()=>{
    const ids=new Set<string>()
    data.links.forEach(e=>{
      if((picked&&(e.source===picked||e.target===picked))||(!picked&&e.id===link)){
        ids.add(e.source);ids.add(e.target)
      }
    })
    return ids
  },[picked,link,data.links])
  const shapes=useMemo(()=>data.cards.map(c=>moving[c.id]?{...c,...moving[c.id]}:c),[data.cards,moving])
  const nodes=useMemo<Item[]>(()=>shapes.map(c=>({
    id:c.id,type:'record',position:{x:c.x,y:c.y},width:c.width,height:c.height,
    selected:selected.includes(c.id),ariaLabel:types[c.kind][0]+', '+c.title,
    data:{card:c,nested:submaps.has(c.id),compact:graph,near:near.has(c.id),active:c.id===picked,locked,highlighted:!!highlight?.has(c.id),
      image:c.kind==='image'&&c.file?fileUrl(data.id,c.file):undefined},
  })),[submaps,shapes,selected,near,picked,locked,graph,highlight,data.id])
  const edges=useMemo<Wire[]>(()=>{
    const lookup=new globalThis.Map(shapes.map(c=>[c.id,c]))
    return data.links.flatMap(e=>{
      const a=lookup.get(e.source),b=lookup.get(e.target)
      if(!a||!b)return []
      const state=picked?e.source===picked||e.target===picked?'bright':'faded':link?link===e.id?'bright':'faded':''
      return [{id:e.id,source:e.source,target:e.target,type:'wire',selected:link===e.id,ariaLabel:e.label,
        markerEnd:marker[e.kind],sourceHandle:anchor(a,b),targetHandle:anchor(b,a),data:{compact:graph,link:e,state,inspect:edge}}]
    })
  },[data.links,shapes,picked,link,graph])
  const setResize=useCallback((changes:NodeChange<Item>[])=>{
    const ids=new Set(selected)
    let selecting=false,layout=false,finish=false
    for(const change of changes){
      if(change.type==='select'){
        selecting=true
        if(change.selected)ids.add(change.id);else ids.delete(change.id)
      }
      if(locked)continue
      if(change.type==='position'&&change.position){
        pending.current[change.id]={...pending.current[change.id],...change.position}
        layout=true
        if(change.dragging===false||change.dragging===undefined)finish=true
      }
      if(change.type==='dimensions'&&change.dimensions&&change.resizing!==undefined){
        const {width,height}=change.dimensions
        pending.current[change.id]={...pending.current[change.id],width:Math.round(width),height:Math.round(height)}
        layout=true
        if(!change.resizing)finish=true
      }
    }
    if(selecting)selection([...ids])
    if(layout){
      if(finish){
        const updates=pending.current
        pending.current={}
        setMoving({})
        edit(b=>({cards:b.cards.map(c=>updates[c.id]?{...c,...updates[c.id]}:c)}),'move')
      }else setMoving({...pending.current})
    }
  },[edit,locked,selected,selection])
  function context(e:Pick<MouseEvent,"clientX"|"clientY"|"preventDefault">,id?:string){
    e.preventDefault()
    if(locked)return
    setMenu({x:Math.min(e.clientX,innerWidth-195),y:Math.min(e.clientY,innerHeight-190),id})
  }
  useEffect(()=>{
    const dismiss=()=>setMenu(undefined)
    window.addEventListener('click',dismiss)
    return ()=>window.removeEventListener('click',dismiss)
  },[])
  const fit=()=>fitContent(duration)
  const hasCamera=data.camera?.zoom>0
  return <>
    <ReactFlow<Item,Wire> nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes}
      minZoom={0.08} maxZoom={3} defaultViewport={!graph&&hasCamera?data.camera:undefined}
      fitViewOptions={fitOptions}
      nodesDraggable={!locked&&!hand} nodesConnectable={!locked} connectionMode={ConnectionMode.Loose}
      onNodesChange={setResize} deleteKeyCode={null} selectionKeyCode="Shift" multiSelectionKeyCode={['Meta','Control','Shift']}
      panOnDrag={hand?true:[0,1]} selectionOnDrag={false} selectionMode={SelectionMode.Partial}
      onMoveEnd={(event,camera)=>{if(!graph)cameraChanged(camera)}}
      onNodeClick={(e,n)=>{if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!hand&&e.detail<2){
        chooseText('')
        focusCard(n.id)
      }}}
      onNodeMouseEnter={(_,n)=>setHover(n.id)} onNodeMouseLeave={()=>setHover('')}
      onNodeContextMenu={(e,n)=>context(e,n.id)}
      onPaneContextMenu={e=>context(e)} onPaneClick={()=>{chooseText('');select();selection([])}}
      onConnect={c=>{if(c.source!==c.target)connect(c.source,c.target)}}
      onEdgeClick={(_,e)=>edge(e.id)} proOptions={opts}
      onNodeDoubleClick={(_,n)=>!graph?enter(n.id):flow.setCenter(n.position.x+(n.width||270)/2,n.position.y+80,{zoom:1.1,duration})}
      zoomOnDoubleClick={false}>
      <TextLayer items={data.annotations} chosen={textId} choose={chooseText} locked={data.archived}
        patch={(id,fields)=>edit(b=>({annotations:b.annotations.map(t=>t.id===id?{...t,...fields}:t)}),'text-'+id+Object.keys(fields)[0])}
        remove={id=>{edit(b=>({annotations:b.annotations.filter(t=>t.id!==id)}));chooseText('')}}/>
      <Background gap={22} size={1.15} color="#494b4f"/>
      {map&&nodes.length>0&&<MiniMap pannable zoomable nodeColor={n=>types[(n.data as Item['data']).card.kind][2]}
        maskColor="rgba(8,10,13,.62)" maskStrokeColor="#b89b69" maskStrokeWidth={2}/>}
      <Panel position="bottom-left" className="by-float row">
        <button title="Select and move cards" aria-pressed={!hand} onClick={()=>setHand(false)}><MousePointer2/></button>
        <button title="Pan tool" aria-pressed={hand} onClick={()=>setHand(true)}><Hand/></button><i/>
        <button title="Zoom out" onClick={()=>flow.zoomOut({duration})}><Minus/></button><Zoom/>
        <button title="Zoom in" onClick={()=>flow.zoomIn({duration})}><Plus/></button>
        <button title="Fit all (F)" onClick={fit}><Scan/></button>
        <button title="Minimap" aria-pressed={map} onClick={()=>setMap(!map)}><Map/></button>
      </Panel>
    </ReactFlow>
    {menu&&<div className="by-menu" style={{left:menu.x,top:menu.y}}>
      {menu.id?<><button onClick={()=>select(menu.id)}>Inspect</button>
      <button onClick={()=>enter(menu.id!)}>Open submap</button>
      <button onClick={()=>duplicate(menu.id!)}><Copy/>Duplicate</button>
      <button onClick={()=>remove([menu.id!])}><Trash2/>Remove card</button></>:
        <><button onClick={()=>addNote(flow.screenToFlowPosition(menu))}><Plus/>Note here</button>
          <button onClick={tools}>Add evidence…</button><button onClick={fit}>Fit all</button></>}
      <button onClick={focus}><Focus/>Focus mode</button>
    </div>}
  </>
}
