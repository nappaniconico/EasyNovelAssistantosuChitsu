const headers = {'X-Editor':'local','Content-Type':'application/json'}

async function request(path, data) {
  const res = await fetch('/api/'+path, {headers, method:data?'POST':'GET',body:JSON.stringify(data)})
  if(!res.ok){
    const detail = (await res.json().catch(()=>({}))).detail
    throw Error(typeof detail==='string'?detail:'入力内容またはファイル形式を確認してください')
  }
  return res
}

export async function api(path,data){
  if(window.osuNotebook)return window.osuNotebook.api(path,data)
  return (await request(path,data)).json()
}

export async function generate(data,show){
  if(window.osuNotebook)return window.osuNotebook.generate(data,show)
  const stream = (await request('generate',data)).body.pipeThrough(new TextDecoderStream())
  let pending='', applied=null, text=''
  for await (const chunk of stream) {
    const lines=(pending+chunk).split('\n')
    pending=lines.pop()
    for (const line of lines){
      const item=JSON.parse(line)
      if(item.error)throw Error(item.error)
      if(item.done)applied=item.applied
      else {text=item.text; show(text)}
    }
  }
  if(!applied || !text)throw Error('生成結果を受信できませんでした')
  return {text,applied}
}

export function download(name,value){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([typeof value==='string'?value:JSON.stringify(value,null,2)],{type:'text/plain;charset=utf-8'}))
  a.download=name
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}

export function legacy(p,params,engine,history){
  return {main:p.chapters[p.active][1],title:p.title,genre:p.genre,characters:p.characters,
    background:p.background,add:p.additional,inst:p.free_instr,
    params:{temp:params.temperature,top_k:params.top_k,top_p:params.top_p,repeat:params.repeat_penalty,tokens:params.max_new_tokens},
    koboldcpp:{modelname:engine.model,layers:engine.layers,context:engine.context},dolist:history}
}

export function archive({id,revision,...project},params,{model,layers,context},mode,replace,rules,histories){
  return {format:'osuChitsu',version:1,project,params,engine:{model,layers,context},mode,replace,rules,
    histories:project.chapters.map((_,i)=>histories[i]??{undo:[],redo:[]})}
}

function validHistory(h){
  return [h?.undo,h?.redo].every(a=>Array.isArray(a)&&a.every(v=>typeof v==='string'))
}

export function decodeBook(data,models){
  const invalid=()=>{throw Error('作品JSONの形式または設定値が不正です')}
  if(!data||typeof data!=='object')invalid()
  if(data.format===undefined){
    if(Array.isArray(data.chapters))return {project:data}
    return decodeLegacy(data,models)
  }
  if(data.format!=='osuChitsu'||data.version!==1)throw Error('未対応の作品JSON形式です')
  const {project,params,engine,mode,replace,rules,histories}=data
  const range=(v,min,max)=>Number.isFinite(v)&&v>=min&&v<=max
  if(!Array.isArray(project?.chapters)||!Array.isArray(histories)||
     histories.length!==project.chapters.length||!histories.every(validHistory)||
     !['シンプル','AI圧縮'].includes(mode)||typeof replace!=='boolean'||
     !range(params?.temperature,0,1)||!range(params.top_p,0,1)||!range(params.repeat_penalty,0,2)||
     !Number.isInteger(params.top_k)||!range(params.top_k,1,64)||
     !Number.isInteger(params.max_new_tokens)||!range(params.max_new_tokens,1,2048)||
     typeof engine?.model!=='string'||!Number.isInteger(engine.layers)||engine.layers< -1||
     !Number.isInteger(engine.context)||!range(engine.context,512,262144))invalid()
  if(rules!==null&&(!rules||typeof rules!=='object'||Array.isArray(rules)||
     !Object.values(rules).every(a=>Array.isArray(a)&&a.every(v=>typeof v==='string'))))invalid()
  const {model,layers,context}=engine
  const missing=model&&!Object.hasOwn(models,model)
  return {project,params,engine:{model:missing?'':model,layers,context},mode,replace,rules,histories,missing}
}

function decodeLegacy(data,models){
  const k=data.koboldcpp||data.llamacpp, a=data.params
  if(typeof data.main!=='string'||!k||!a)throw Error('作品JSONを指定してください')
  const {title,genre,characters,background,add,inst,main}=data
  const history = data.dolist||{undo:[],redo:[]}
  if(!validHistory(history))throw Error('履歴の形式が不正です')
  return {project:{title,genre,characters,background,additional:add,free_instr:inst,chapters:[['第1章',main]]},
    params:{temperature:a.temp,top_k:a.top_k,top_p:a.top_p,repeat_penalty:a.repeat,max_new_tokens:a.tokens},
    engine:Object.hasOwn(models,k.modelname)?{model:k.modelname,layers:k.layers,context:k.context}:{},histories:[history]}
}
