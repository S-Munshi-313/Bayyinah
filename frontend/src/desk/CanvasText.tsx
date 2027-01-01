import {useRef,type PointerEvent} from 'react'
import {ViewportPortal, useReactFlow} from '@xyflow/react'
import {Bold,Italic,Underline,Check,Trash2} from 'lucide-react'
import type {CanvasText} from './model'

type Props={
  items:CanvasText[]; chosen:string; choose:(id:string)=>void; locked:boolean
  patch:(id:string,fields:Partial<CanvasText>)=>void; remove:(id:string)=>void
}

export function TextLayer({items,chosen,choose,locked,patch,remove}:Props){
  const flow=useReactFlow()
  const drag=useRef<{box:CanvasText;x:number;y:number;resize:boolean}|undefined>(undefined)
  const active=items.find(t=>t.id===chosen)
  function start(e:PointerEvent<HTMLDivElement>,box:CanvasText){
    if(locked||e.button!==0)return
    e.stopPropagation()
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current={box,x:e.clientX,y:e.clientY,resize:(e.target as HTMLElement).hasAttribute('data-size')}
    choose(box.id)
  }
  function move(e:PointerEvent<HTMLDivElement>){
    const origin=drag.current
    if(!origin||!e.currentTarget.hasPointerCapture(e.pointerId))return
    const {box,x,y,resize}=origin
    const dx=Math.round((e.clientX-x)/flow.getZoom()),dy=Math.round((e.clientY-y)/flow.getZoom())
    patch(box.id,resize?{width:Math.min(2000,Math.max(100,box.width+dx)),height:Math.min(1500,Math.max(44,box.height+dy))}:
      {x:box.x+dx,y:box.y+dy})
  }
  return <>
    <ViewportPortal>{items.map(t=><div key={t.id} className={'by-text nodrag nopan '+(active===t?'editing':'')}
      role={locked?undefined:'button'} tabIndex={locked?undefined:0} aria-label={'Canvas text / '+t.text}
      onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.stopPropagation();choose(t.id)}}}
      onPointerDown={e=>start(e,t)} onPointerMove={move} onLostPointerCapture={()=>{drag.current=undefined}}
      style={{transform:'translate('+t.x+'px,'+t.y+'px)',width:t.width,height:t.height,fontSize:t.size,color:t.color,
        textAlign:t.align,fontWeight:t.bold?700:400,fontStyle:t.italic?'italic':'normal',textDecoration:t.underline?'underline':'none'}}>
      <div>{t.text||'Edit text'}</div>{active===t&&<i data-size="" title="Drag to resize"/>}
    </div>)}</ViewportPortal>
    {active&&!locked&&<aside className="by-type-panel nodrag nopan nowheel" aria-label="Text formatting"
      onKeyDown={e=>{e.stopPropagation();if(e.key==='Escape')choose('')}}>
      <textarea aria-label="Canvas text" autoFocus value={active.text} maxLength={2000} rows={2}
        onChange={e=>patch(active.id,{text:e.target.value})}/>
      <div className="row">
        <input type="number" aria-label="Font size" min={10} max={96} key={active.id} defaultValue={active.size}
          onBlur={e=>{e.target.value=String(active.size)}}
          onChange={e=>{if(e.target.validity.valid&&e.target.value)patch(active.id,{size:+e.target.value})}}/>
        <input type="color" aria-label="Text color" value={active.color} onChange={e=>patch(active.id,{color:e.target.value})}/>
        <select aria-label="Text alignment" value={active.align} onChange={e=>patch(active.id,{align:e.target.value as CanvasText['align']})}>
          <option value="left">Left</option><option value="center">Center</option><option value="right">Right</option>
        </select>
        {([['bold',Bold],['italic',Italic],['underline',Underline]] as const).map(([k,Icon])=>
          <button key={k} title={k} aria-pressed={active[k]} onClick={()=>patch(active.id,{[k]:!active[k]})}><Icon/></button>)}
        <button title="Remove text" onClick={()=>remove(active.id)}><Trash2/></button>
        <button title="Done" className="gold" onClick={()=>choose('')}><Check/></button>
      </div>
    </aside>}
  </>
}
