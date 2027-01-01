import {
  StickyNote, Fingerprint, Globe2, Quote, Lightbulb, CalendarDays, UserRound, Landmark,
  FileText, Image, MapPin, type LucideIcon,
} from 'lucide-react'
import { investigationsUrl } from '../api'

export const root = investigationsUrl.replace(/investigations$/, 'cases')
export const types = {
  evidence: ['Evidence', Fingerprint, '#d5b47c'], document: ['Document', FileText, '#93bad7'],
  website: ['Website', Globe2, '#85c9bd'], note: ['Note', StickyNote, '#e0c081'],
  statement: ['Statement', Quote, '#bca8dd'], hypothesis: ['Hypothesis', Lightbulb, '#dfa083'],
  event: ['Event', CalendarDays, '#85b5d5'], person: ['Person', UserRound, '#c5acd9'],
  organization: ['Organization', Landmark, '#92c5aa'], location: ['Location', MapPin, '#dfad96'],
  image: ['Image', Image, '#91c6c3'],
} satisfies Record<string, [string, LucideIcon, string]>
export type Kind = keyof typeof types
export const kinds = Object.keys(types) as Kind[]
export const states = ['Unreviewed','Unverified','Corroborated','Verified','Disputed','Inconclusive','Rejected']
export const tones: Record<string, string> = {
  Verified:'#8ecaa9', Corroborated:'#8ecaa9', Disputed:'#e89b90', Rejected:'#e89b90', Inconclusive:'#edbf7e',
}
export const relations = { related: 'Related to', supports: 'Supports', conflicts: 'Conflicts with' }
export const colors = { related: '#baa377', supports: '#8abbab', conflicts: '#d78d82' }
export type Link = { id: string; source: string; target: string; label: string;
  kind: keyof typeof relations; description: string }
export type ReportDetails={investigator?:string;reference?:string;classification?:string;issued?:string|null;summary?:string|null}
export type Card = {
  assessment_id?:number|null;parent?:string|null;viewport?:DocumentData['camera']|null;finding?:boolean
  category?:'POC'|'Technical'|null;severity?:'Low'|'Medium'|'High'|'Critical'|null
  confidence?:{score:number;reason:string}|null
  poc?: {title:string;context:string;order:number} | null
  id: string; kind: Kind; title: string; text: string; notes: string; tag: string; url: string; source: string
  event: string | null; published: string | null; reason: string; status: string
  x: number; y: number; width: number; height: number; file: string | null; evidence_id: number | null
  original?: Record<string, string>; digest?: string; created?: string; updated?: string
}
export type FileInfo = { name: string; digest: string; media: string; created: string; size: number; duplicate?: boolean }
export type Summary = {
  id: string; title: string; objective: string; conclusion: string; archived: boolean; demo: boolean; revision: number
  count: number; review: number; search: string[]; domain_id: number | null; created: string; updated: string
}
export type CanvasText={
  id:string; parent:string|null; graph:boolean; text:string; x:number; y:number; width:number; height:number;
  size:number; color:string; align:'left'|'center'|'right'; bold:boolean; italic:boolean; underline:boolean
}
export type DocumentData = {
  annotations:CanvasText[]
  report:ReportDetails
  title: string; objective: string; conclusion: string; cards: Card[]; links: Link[]
  camera: {x:number; y:number; zoom:number}
}
export type Data = Summary & DocumentData & {
  files: FileInfo[]; sources: {id:number; source_label:string; payload_sha256:string; ingested_at:string; source_event_at:string}[]
}
export const newId = () => crypto.randomUUID()
export function card(kind: Kind, x: number, y: number): Card {
  return {id:newId(), kind, title:'New ' + types[kind][0].toLowerCase(), text:'', source:'', url:'',
    notes:'', event:null, published:null, status:'Unreviewed', tag:'', reason:'', width:270, height:174,
    file:null, evidence_id:null, x: Math.round(x), y: Math.round(y)}
}
export function snapshot({annotations,report,title, objective, conclusion, camera, cards, links}: DocumentData) {
  return { annotations, report, title, objective, conclusion, camera, links,
    cards: cards.map(({original, digest, created, updated, ...c})=>c) }
}
export async function api<T>(path='', data?: unknown, method=data===undefined?'GET':'POST'): Promise<T> {
  const response = await fetch(root+path, {
    method, mode:'same-origin', cache:'no-store',
    headers: data===undefined?{}:{'Content-Type':'application/json'},
    body: data===undefined?undefined:JSON.stringify(data),
  })
  if (response.status===204) return undefined as T
  const result = await response.json().catch(()=>null)
  if (!response.ok || result===null) {
    const d = result?.detail
    throw new Error(typeof d==='string'?d:d?.[0]?.msg || 'Check the local server and try again.')
  }
  return result
}
export const stamp=(s?:string)=>s ? new Date(s).toLocaleString('en-GB',
  {day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}) : 'Pending'
export const caseUrl=(id:string)=>'?case='+id
export const fileUrl=(id:string,digest:string)=>root+'/'+id+'/files/'+digest
export function download(name:string, data:string, type='application/json') {
  const url=URL.createObjectURL(new Blob([data],{type}))
  const a=document.createElement('a')
  a.href=url
  a.download=name
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),30000)
}
export function exportCase(data: Data) {
  const {search,count,review,...record}=data
  const {score,assessed,missing}=assess(data.cards)
  const overall={score,assessed,unassessed:missing,method:'Rounded mean of unique scored finding cards'}
  download('investigation-'+data.id+'.json',JSON.stringify({overall,format:'Bayyinah Desk 1',exported:new Date(),...record},null,2))
}
export const home='/workspace/'

export function assess(cards:Card[]){
  const findings=[...new Map(cards.filter(c=>c.finding).map(c=>[c.id,c])).values()]
  const scores=findings.flatMap(c=>c.confidence?[c.confidence.score]:[])
  return {findings,assessed:scores.length,missing:findings.length-scores.length,
    score:scores.length?Math.round(scores.reduce((a,b)=>a+b,0)/scores.length):null}
}
