// Embedded only in the notebook output frame.
;(()=>{
  const {info,callback}=window.osuNotebook
  const books=new Map()
  let db,progress=''
  const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms))
  async function invoke(path,data=null){
    let reply,timer
    try{
      reply=await Promise.race([
        google.colab.kernel.invokeFunction(callback,[path,data],{}),
        new Promise((_,reject)=>{timer=setTimeout(reject,30000)})
      ])
    }catch{
      throw Error('Colabとの通信が途切れました。作品JSONを保存してからセルを再実行してください。')
    }finally{clearTimeout(timer)}
    const result=reply?.data?.['application/json']
    if(!result)throw Error('応答がありません。作品JSONを保存し、Colabに再接続してください。')
    if(result.error)throw Error(result.error)
    return result.value
  }
  async function job(path,data,show){
    const token=await invoke(path,data)
    try{
      while(true){
        await delay(path==='generate'?350:850)
        const state=await invoke('poll',token)
        if(state.error)throw Error(state.error)
        if(state.done)return state.result
        if(state.progress)progress=state.progress
        if(state.text)show?.(state.text)
      }
    }finally{progress=''}
  }

  // This cache is scoped to the output frame's origin and may be unavailable.
  async function cacheRequest(request, event='onsuccess'){
    let timer
    try{
      return await new Promise((resolve,reject)=>{
        timer=setTimeout(reject,2500)
        request[event]=()=>resolve(request.result)
        request.onerror=request.onblocked=request.onabort=reject
      })
    }finally{clearTimeout(timer)}
  }
  async function restore(){
    const request=indexedDB.open('osuChitsu-notebook-v1',1)
    request.onupgradeneeded=()=>request.result.createObjectStore('books',{keyPath:'id'})
    db=await cacheRequest(request)
    const all=db.transaction('books').objectStore('books').getAll()
    const rows=await cacheRequest(all)
    for(const row of rows.sort((a,b)=>a.modified-b.modified))books.set(row.id,row)
  }

  async function save(project){
    const {chapters,active,lore}=project
    const string=v=>typeof v==='string'
    if(!Array.isArray(chapters)||!Number.isInteger(active)||!chapters[active]||
       !chapters.every(c=>Array.isArray(c)&&c.length===2&&c.every(string))||
       !Array.isArray(lore)||!lore.every(r=>Array.isArray(r)&&[4,5].includes(r.length)&&r.slice(0,4).every(string)&&(r.length===4||typeof r[4]==='boolean'))||
       !['title','genre','characters','background','additional','free_instr'].every(k=>string(project[k])))
      throw Error('作品データの形式を確認してください')
    const item={...project,id:project.id||crypto.randomUUID(),revision:(project.revision||0)+1,modified:Date.now()}
    books.set(item.id,item)
    if(db){
      try{
        const tx=db.transaction('books','readwrite')
        tx.objectStore('books').put(item)
        await cacheRequest(tx,'oncomplete')
      }catch{db=null}
    }
    return item
  }
  async function api(path,data){
    if(path==='init'){
      try{await restore()}catch{db=null}
      const project=Array.from(books.values()).at(-1)||await save(info.blank)
      const titles=Array.from(books.values(),p=>[(p.title||'無題')+' · '+p.id.slice(0,6),p.id]).reverse()
      return {...info,project,titles}
    }
    if(path==='projects')return save(data)
    if(path.startsWith('projects/'))return books.get(path.slice(9))
    if(path==='progress')return progress
    if(path==='runtime/start'){
      const {model,context,layers}=data
      return job(path,{model,context,layers})
    }
    if(path==='runtime/stop')return invoke(path)
    if(path==='script/import'||path==='script/export')return invoke(path,data)
    throw Error('Colabでは使えない操作です')
  }
  async function generate({project,start,end,instruction,params,mode,replace,rules},show){
    const {title,genre,characters,background,additional,free_instr}=project
    const body=project.chapters[project.active][1]
    const context=body+additional+instruction
    const lore=project.lore.filter(([,name,aliases,,always])=>name.trim()&&(always||
      [name,...aliases.split(/[,、]/)].some(word=>word.trim()&&context.includes(word.trim()))))
    const settings={title,genre,characters,background,additional,free_instr,lore}
    return job('generate',{body,start,end,instruction,params,mode,replace,rules:replace?rules:null,settings},show)
  }
  Object.assign(window.osuNotebook,{api,generate,cached:()=>!!db})
})();
