import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type Data, type DocumentData, type Card, snapshot } from './model'

type Result = { revision:number; updated:string; metadata:Record<string,Partial<Card>> }
type Change = Partial<DocumentData> | ((b:DocumentData)=>Partial<DocumentData>)

// Keep server-owned originals out of undo frames. At most one save runs per window.
export function useBoard(initial:Data){
  const current=useRef<DocumentData>(initial)
  const saved=useRef(current.current)
  const revision=useRef(initial.revision)
  const info=useRef<Record<string,Partial<Card>>>(Object.fromEntries(initial.cards.map(
    ({id,digest,original,created,updated})=>[id,{digest,original,created,updated}])))
  const past=useRef<DocumentData[]>([]), future=useRef<DocumentData[]>([])
  const group=useRef(''), last=useRef(0)
  const timer=useRef<number>(0)
  const sending=useRef<Promise<void>|null>(null)
  const [board,render]=useState(current.current)
  const [state,setState]=useState('Saved locally')
  const [error,setError]=useState('')
  const [stamp,setStamp]=useState(initial.updated)
  const [files,setFiles]=useState(initial.files)
  const flush=useCallback(async ()=>{
    clearTimeout(timer.current)
    if(sending.current)return sending.current
    const persist=async ()=>{
      while(saved.current!==current.current){
        const target=current.current
        setState('Saving…')
        try{
          const result=await api<Result>('/'+initial.id,{...snapshot(target),revision:revision.current})
          revision.current=result.revision
          Object.assign(info.current,...Object.entries(result.metadata).map(([id,v])=>({[id]:{...info.current[id],...v}})))
          saved.current=target
          setStamp(result.updated)
          setError('')
        }catch(e){
          setError((e as Error).message)
          setState('Unsaved changes')
          throw e
        }
      }
      setState('Saved locally')
    }
    sending.current=persist().finally(()=>{sending.current=null})
    return sending.current
  },[initial.id])
  const schedule=useCallback((next:DocumentData)=>{
    current.current=next
    render(next)
    setState('Saving…')
    clearTimeout(timer.current)
    timer.current=window.setTimeout(()=>void flush().catch(()=>{}),380)
  },[flush])
  const edit=useCallback((change:Change,field='')=>{
    if(initial.archived)return
    const before=current.current
    if(field!=='camera'){
      if(!field||field!==group.current||Date.now()-last.current>650) {
        past.current=[...past.current.slice(-59),before]
      }
      future.current=[]
      group.current=field
      last.current=Date.now()
    }
    schedule({...before,...(typeof change==='function'?change(before):change)})
  },[initial.archived,schedule])
  const travel=useCallback((redo=false)=>{
    const from=redo?future:past, to=redo?past:future
    const item=from.current.pop()
    if(!item)return
    group.current=''
    to.current.push(current.current)
    schedule({...item,camera:current.current.camera})
  },[schedule])
  useEffect(()=>{
    const warn=(e:BeforeUnloadEvent)=>{
      if(saved.current!==current.current){e.preventDefault();e.returnValue=true}
    }
    const hide=()=>{if(document.hidden)void flush().catch(()=>{})}
    window.addEventListener('beforeunload',warn)
    document.addEventListener('visibilitychange',hide)
    return ()=>{
      clearTimeout(timer.current)
      window.removeEventListener('beforeunload',warn)
      document.removeEventListener('visibilitychange',hide)
    }
  },[flush])
  const asData=():Data=>({...initial,...current.current,files,updated:stamp,revision:revision.current,
    cards:current.current.cards.map(c=>({...c,...info.current[c.id]}))})
  return {board,edit,travel,flush,state,error,asData,files,setFiles,info:info.current,
    canUndo:!!past.current.length,canRedo:!!future.current.length,ref:current}
}
