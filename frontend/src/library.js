import {useState,useRef,useEffect} from 'react'
import {api} from './client'

export function useLibrary(initial){
  const [p,set]=useState(initial.project), [titles,setTitles]=useState(initial.titles)
  const [status,report]=useState('保存済み'), [switching,lock]=useState(false)
  const current=useRef(p), dirty=useRef(false), queue=useRef(Promise.resolve())
  function edit(change){
    current.current={...current.current,...change}
    set(current.current)
    dirty.current=true
    report('未保存')
  }
  function list(item){
    setTitles(old=>[[(item.title||'無題')+' · '+item.id.slice(0,6),item.id],...old.filter(([,id])=>id!==item.id)])
  }
  function save(){
    const job=queue.current.then(async()=>{
      if(!dirty.current)return
      const snapshot=current.current
      report('保存中…')
      const saved=await api('projects',snapshot)
      dirty.current=current.current!==snapshot
      current.current={...current.current,revision:saved.revision}
      set(current.current)
      list(saved)
      report(dirty.current?'未保存':'保存済み')
    })
    queue.current=job.catch(e=>report('保存失敗　'+e.message))
    return job
  }
  async function open(key,fields={}){
    lock(true)
    try{
      await save()
      const item=key?await api('projects/'+key):await api('projects',{...initial.blank,...fields})
      current.current=item
      set(item); list(item); report('保存済み')
    }finally{lock(false)}
  }
  useEffect(()=>{
    const timer=setInterval(()=>save().catch(()=>{}),5000)
    function warn(e){if(dirty.current){e.preventDefault();e.returnValue=true}}
    function shortcut(e){
      if((e.ctrlKey||e.metaKey)&&e.key==='s'){e.preventDefault();save().catch(()=>{})}
    }
    addEventListener('beforeunload',warn);addEventListener('keydown',shortcut)
    return ()=>{clearInterval(timer);removeEventListener('beforeunload',warn);removeEventListener('keydown',shortcut)}
  },[])
  return {p,titles,status,edit,save,open,switching}
}
