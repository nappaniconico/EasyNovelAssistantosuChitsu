import React,{useState,useRef,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {BookOpen,Feather,FileText,Plus,PanelLeft,PanelRight,Save,Undo2,Redo2,Check,
  Sparkles,PenLine,SlidersHorizontal,Users,NotebookPen,FolderOpen,Cpu,X,ChevronRight,LayoutList} from 'lucide-react'
import {api,generate,archive,download} from './client'
import {useLibrary} from './library'
import {Tools} from './tools'

const emptyHistory={undo:[],redo:[]}
const tabs=[['構成',NotebookPen],['人物・世界',Users],['生成設定',SlidersHorizontal],['KoboldCpp',Cpu],['ファイル',FolderOpen]]
const count=s=>Array.from(s).length.toLocaleString()

function Elapsed(){
  const [seconds,setSeconds]=useState(0)
  useEffect(()=>{
    const start=Date.now()
    const timer=setInterval(()=>setSeconds(Math.floor((Date.now()-start)/1000)),1000)
    return ()=>clearInterval(timer)
  },[])
  return <small style={{color:'inherit',whiteSpace:'nowrap'}}>開始から {seconds} 秒</small>
}

function App({info}){
  const {p,titles,status,edit,save,open,switching}=useLibrary(info)
  const [tab,select]=useState('構成'),[left,setLeft]=useState(innerWidth>940),[right,setRight]=useState(innerWidth>720)
  const [engine,setEngine]=useState({model:info.suggested||'',exe:'koboldcpp',url:'http://127.0.0.1:5001',context:2048,layers:-1})
  const [params,setParams]=useState({temperature:.7,top_k:40,top_p:.95,repeat_penalty:1.1,max_new_tokens:512})
  const [rules,setRules]=useState(null),[replace,setReplace]=useState(false),[mode,setMode]=useState('シンプル')
  const [installed,setInstalled]=useState(info.installed),[connected,connect]=useState(false)
  const [prefs,setPrefs]=useState(info.updates),[release,setRelease]=useState(null)
  const [checking,setChecking]=useState(false)
  const [busy,wait]=useState(''),[message,notify]=useState(''),[closed,close]=useState(false)
  const [histories,setHistories]=useState([]),[instruction,instruct]=useState('')
  const [target,aim]=useState(null),[items,list]=useState([]),[index,choose]=useState(0)
  const [preview,show]=useState(''),[compare,toggle]=useState(false)
  function exportBook(){
    download((p.title||'作品')+'.osuchitsu.json',archive(p,params,engine,mode,replace,rules,histories))
  }
  const editor=useRef(null), [name,body]=p.chapters[p.active]
  const history=histories[p.active]??emptyHistory
  function remember(value){
    const next=[...histories]
    next[p.active]=value
    setHistories(next)
  }
  const configure=change=>{setEngine({...engine,...change});connect(false)}
  const chapter=(title,text)=>edit({chapters:p.chapters.map((c,i)=>i===p.active?[title,text]:c)})
  const disabled=!!busy||switching
  const pane=value=>{select(value);setRight(true);if(innerWidth<=940)setLeft(false)}
  const clear=()=>{aim(null);list([]);choose(0);toggle(false);show('')}
  const reset=()=>{clear();instruct('');if(editor.current)editor.current.scrollTop=0}
  async function loadBook(data){
    const {id,revision,...project}=data.project
    await open(null,project)
    reset();setHistories(data.histories??[])
    if(data.params){setParams(data.params);configure(data.engine)}
    if(data.mode){setMode(data.mode);setRules(data.rules);setReplace(data.replace)}
    notify('別の作品として読み込みました'+(data.missing?'。モデルが見つからないため選択し直してください':''))
  }
  async function switchBook(key){
    try{await open(key);setHistories([]);reset();if(!key)pane('構成')}catch(e){notify(e.message)}
  }
  function switchChapter(active){
    const chapters=[...p.chapters]
    if(active===chapters.length)chapters.push(['第'+(active+1)+'章',''])
    edit({active,chapters});reset()
    if(innerWidth<=940)setLeft(false)
  }
  async function checkUpdate(silent=false){
    setChecking(true)
    try{
      const result=await api('portable/check')
      setRelease(result)
      if(result)notify(result.tag+' を利用できます。「接続」の本体更新を確認してください。')
      else if(!silent)notify('利用できる新しいバージョンはありません')
    }catch(e){if(!silent)notify(e.message)}
    finally{setChecking(false)}
  }
  useEffect(()=>{
    if(info.rolled_back)notify('更新に失敗したため旧版に戻しました。EXEの隣の更新ログを確認してください。')
    else if(info.updates?.automatic)checkUpdate(true)
  },[])
  async function changePrefs(change){
    setChecking(true)
    const next={...prefs,...change}
    setPrefs(next)
    try{
      await api('portable/settings',next)
      if('preview' in change)setRelease(null)
    }catch(e){setPrefs(prefs);notify(e.message)}
    finally{setChecking(false)}
  }
  const updater={prefs,changePrefs,checking,checkUpdate,release}
  async function run(action){
    if(disabled)return
    if(info.colab&&action==='start')connect(false)
    const updating=action==='portable'
    if(updating&&!confirm(release.tag+' に更新して再起動しますか？\n作品は保存されます。未採用の候補・採用履歴・生成設定は失われます。必要なら先に作品JSONを保存してください。'))return
    wait(updating?'本体を更新中…':action==='start'?'起動準備中…':'処理中…');notify('')
    let finished=false
    const timer=setInterval(async()=>{
      try{const text=await api('progress');if(text&&!finished)notify(text)}catch{}
    },900)
    try{
      await save()
      if(updating){
        const result=await api('portable/install',{tag:release.tag,digest:release.digest})
        notify(result.message);close(true);return
      }
      const res=await api('runtime/'+action,engine)
      notify(res.message);setInstalled(res.installed)
      if(action==='start'||action==='stop')connect(action==='start')
      if(action==='exit')close(true)
    }catch(e){notify(e.message)}
    finally{finished=true;clearInterval(timer);wait('')}
  }
  async function draft(rewrite){
    if(info.colab&&!connected){pane('KoboldCpp');notify('モデルを選択して「起動」を押してください');return}
    const el=editor.current
    const a=rewrite?el.selectionStart:body.length,b=rewrite?el.selectionEnd:body.length
    if(rewrite&&a===b){notify('書き直す部分を本文で選択してください');return}
    const same=target&&target.body===body&&target.a===a&&target.b===b
    const candidates=same?items:[]
    wait('生成中…');show('');notify('');toggle(false)
    try{
      const candidate=await generate({project:p,engine,params,mode,replace,rules,
        start:Array.from(body.slice(0,a)).length,end:Array.from(body.slice(0,b)).length,
        instruction:rewrite?instruction:''},show)
      connect(true);aim({a,b,body});list([...candidates,candidate]);choose(candidates.length)
    }catch(e){notify('生成失敗　'+e.message);if(!connected)pane('KoboldCpp')}
    finally{wait('');show('')}
  }
  function adopt(){
    if(target.body!==body){notify('本文が変わりました。再生成してください');return}
    const next=body.slice(0,target.a)+items[index].text+body.slice(target.b)
    remember({undo:[...history.undo,body].slice(-30),redo:[]})
    chapter(name,next);clear()
    const pos=target.a+items[index].text.length
    requestAnimationFrame(()=>{editor.current.focus();editor.current.setSelectionRange(pos,pos)
      if(pos===next.length)editor.current.scrollTop=editor.current.scrollHeight})
  }
  function undo(from,to){
    const old=history[from]
    if(!old.length)return
    remember({[from]:old.slice(0,-1),[to]:[...history[to],body]})
    chapter(name,old.at(-1));clear()
  }
  useEffect(()=>{
    function resize(){if(innerWidth<=940)setLeft(false);if(innerWidth<=720)setRight(false)}
    addEventListener('resize',resize)
    return ()=>removeEventListener('resize',resize)
  },[])
  if(closed)return <div className="closed">{message}</div>
  return <div className="app">
    <header>
      <div className="brand"><b><Feather/></b>ENACCHI</div>
      <button title="作品一覧" onClick={()=>{setLeft(!left);if(innerWidth<=940)setRight(false)}}><PanelLeft/></button>
      <div className="crumb">{p.title||'無題の作品'}<ChevronRight/>{name}</div>
      <div className="spacer"/>
      <span className="saved">{status==='保存済み'&&<Check/>}{info.colab&&status==='保存済み'?(window.osuNotebook.cached()?'ブラウザに一時保存':'画面内のみ'):status}</span>
      {info.colab?<button title="作品JSONをダウンロード" onClick={exportBook}><Save/>JSON保存</button>:
        <button title="保存 Ctrl+S" onClick={()=>save().catch(e=>notify(e.message))}><Save/></button>}
      <button className="connection" onClick={()=>pane('KoboldCpp')}><i className={connected?'online':''}/>{connected?'接続済み':'AI接続'}</button>
      <button title="執筆ツール" onClick={()=>right?setRight(false):pane(tab)}><PanelRight/></button>
    </header>
    <main>
      {left&&<aside className="library"><fieldset disabled={disabled}>
        <h4><BookOpen/>作品</h4>
        <select aria-label="作品" value={p.id} onChange={e=>switchBook(e.target.value)}>{titles.map(([t,id])=><option key={id} value={id}>{id===p.id?(p.title||'無題の作品'):t}</option>)}</select>
        <button className="new" onClick={()=>switchBook(null)}><Plus/>新しい作品</button>
        <h4><LayoutList/>章一覧<span>{p.chapters.length}</span></h4>
        {p.chapters.map(([title,text],i)=><button className={'chapter '+(i===p.active?'active':'')} key={i} onClick={()=>switchChapter(i)}>
          <FileText/><strong>{title||'無題'}</strong><small>{count(text)} 字</small>
        </button>)}
        <button className="new" onClick={()=>switchChapter(p.chapters.length)}><Plus/>章を追加</button>
      </fieldset>
      <footer><span>作品全体</span><strong>{p.chapters.reduce((n,c)=>n+Array.from(c[1]).length,0).toLocaleString()} 字</strong></footer></aside>}
      <article>
        <div className="bar"><PenLine/>本文<span className="spacer"/><small>{count(body)} 字</small>
          <button title="採用を戻す" disabled={!history.undo.length||disabled} onClick={()=>undo('undo','redo')}><Undo2/></button>
          <button title="やり直す" disabled={!history.redo.length||disabled} onClick={()=>undo('redo','undo')}><Redo2/></button>
        </div>
        <div className="paper">
          <input className="chapterName" aria-label="章タイトル" value={name} disabled={switching||busy==='本体を更新中…'} onChange={e=>chapter(e.target.value,body)}/>
          <textarea ref={editor} aria-label="本文" placeholder="ここから物語を書き始めましょう。" spellCheck={false}
            value={body} readOnly={switching||busy==='本体を更新中…'} onChange={e=>{chapter(name,e.target.value);if(history.redo.length)remember({...history,redo:[]})}}/>
        </div>
        <div className="composer">
          {(items.length>0||busy==='生成中…')&&<section className="draft">
            {busy==='生成中…'?<><strong>生成中…</strong><pre>{preview}</pre></>:<>
              <div className="row"><select aria-label="候補" value={index} onChange={e=>choose(+e.target.value)}>{items.map((_,i)=><option key={i} value={i}>候補 {i+1} / {items.length}</option>)}</select>
                <button onClick={()=>toggle(!compare)}>{compare?'編集':'比較'}</button>
                <button onClick={()=>{list(items.filter((_,i)=>i!==index));choose(0);toggle(false)}}>破棄</button>
                <button className="primary" disabled={disabled||!items[index].text||target.body!==body} onClick={adopt}>採用</button>
              </div>
              <p>適用した人物・世界　{items[index].applied.join('、')||'なし'}</p>
              {target.body!==body&&<p>本文が変更されました。候補を生成し直してください。</p>}
              {compare?<div className="compare">{items.map((v,i)=><button key={i} onClick={()=>{choose(i);toggle(false)}}>案 {i+1}　{v.text}</button>)}</div>:
              <textarea aria-label="候補の編集" value={items[index].text} onChange={e=>list(items.map((v,i)=>i===index?{...v,text:e.target.value}:v))}/>}
            </>}
          </section>}
          <input aria-label="書き直し指示" placeholder="書き直しの指示（例：情景を詳しく）" value={instruction} onChange={e=>instruct(e.target.value)}/>
          <div className="row"><button disabled={disabled} onClick={()=>draft(true)}><PenLine/>選択範囲を書き直す</button>
            <button className="primary" disabled={disabled} onClick={()=>draft(false)}><Sparkles/>続きを生成</button></div>
        </div>
      </article>
      {right&&<aside className="tools">
        <nav>{tabs.map(([value,Icon])=><button title={value} className={tab===value?'selected':''} key={value} onClick={()=>select(value)}><Icon/>{value==='KoboldCpp'?'接続':value}</button>)}</nav>
        <fieldset disabled={disabled}><Tools {...{tab,p,edit,params,setParams,mode,setMode,engine,configure,info,run,installed,updater,exportBook,rules,setRules,replace,setReplace,notify,histories,loadBook}}/></fieldset>
      </aside>}
    </main>
    {(message||busy)&&<div role="status">{message||busy}{busy==='起動準備中…'&&<Elapsed/>}{!busy&&<button aria-label="閉じる" onClick={()=>notify('')}><X/></button>}</div>}
  </div>
}
const root=createRoot(document.getElementById('root'))
api('init').then(info=>root.render(<App info={info}/>)).catch(e=>root.render(<p>起動失敗　{e.message}</p>))
