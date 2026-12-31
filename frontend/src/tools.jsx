import React,{useRef,useState} from 'react'
import {Plus,Trash2,Upload,Download,Power,Play,Square} from 'lucide-react'
import {api,download,legacy,decodeBook} from './client'

const sliderHelp={
  temperature:'次の語の選び方に変化をつけます。低いほど定番の表現を選びやすく、高いほど意外な表現も出やすくなります。',
  top_k:'次のトークン（語や文字のまとまり）を確率の高い順に何個まで候補にするかを決めます。1なら最も確率の高い候補だけを使います。',
  top_p:'確率の高い候補から順に、合計が指定値に達するまで残します。0.9なら約90％が目安です。下げるほど候補が絞られます。',
  repeat_penalty:'1で補正なし。1より大きくすると直前に使った語が出にくくなります。人名や口調まで不自然に変わるときは1に近づけてください。',
  max_new_tokens:'1回に生成する文章の長さの上限です。トークン数と文字数は異なります。途中で切れる場合は増やしてみてください。'
}

export function Field({label,value,onChange,lines,placeholder,help}){
  const props={value,placeholder,onChange:e=>onChange(e.target.value)}
  return <label title={help}>{label}{lines?<textarea rows={lines} {...props}/>:<input {...props}/>}</label>
}

function UploadFile({label,load,notify,help}){
  return <label className="btn" title={help}><Upload/>{label}<input type="file" hidden accept=".json" onChange={async e=>{
    const file=e.target.files[0];e.target.value=''
    if(file)try{await load(JSON.parse(await file.text()))}catch(err){notify(err.message)}
  }}/></label>
}

function Parameter({label,help,min,max,step,value,change}){
  const [draft,setDraft]=useState(null)
  const limits={min,max,step}
  return <div className="parameter" title={help}>
    <div className="line"><span>{label}</span>
      <input type="number" aria-label={label+' 数値'} aria-description={help} {...limits}
        value={draft??value} onChange={e=>setDraft(e.target.value)}
        onBlur={e=>{
          const n=e.target.valueAsNumber
          if(Number.isFinite(n)){
            const bounded=Math.min(max,Math.max(min,n))
            change(+bounded.toFixed(step===1?0:2))
          }
          setDraft(null)
        }}
        onKeyDown={e=>{
          if(e.key==='Enter')e.currentTarget.blur()
          if(e.key==='Escape')setDraft(null)
        }}/>
    </div>
    <label title={help}><input type="range" aria-label={label} aria-description={help}
      {...limits} value={value} onChange={e=>change(e.target.valueAsNumber)}/></label>
  </div>
}

function LoreEditor({rows,edit}){
  const dialog=useRef(null)
  const add=()=>edit({lore:[...rows,['人物','','','',false]]})
  function controls(row,i,table){
    const update=(n,v)=>edit({lore:rows.map((r,j)=>j===i?Object.assign([...r],{[n]:v}):r)})
    const kind=<select aria-label="種類" value={row[0]} onChange={e=>update(0,e.target.value)}><option>人物</option><option>世界</option></select>
    const remove=<button title="削除" onClick={()=>edit({lore:rows.filter((_,j)=>j!==i)})}><Trash2/></button>
    const always=<input aria-label="常時適用" type="checkbox" checked={!!row[4]} onChange={e=>update(4,e.target.checked)}/>
    const fields=['名前','別名（読点区切り）','設定'].map((label,k)=>{
      const props={value:row[k+1],onChange:e=>update(k+1,e.target.value),'aria-label':label}
      const input=k===2?<textarea rows={table?2:3} {...props}/>:<input {...props}/>
      return table?<td key={label}>{input}</td>:<label key={label}>{label}{input}</label>
    })
    return table?<tr key={i}><td>{kind}</td>{fields}<td>{always}</td><td>{remove}</td></tr>:
      <section key={i}><div className="row">{kind}{remove}</div>
        <label className="row">{always}常時適用</label>{fields}</section>
  }
  const [open,setOpen]=useState(false)
  return <>
    <button onClick={()=>{setOpen(true);dialog.current.showModal()}}>表形式で編集（{rows.length}件）</button>
    <dialog className="loreSheet" ref={dialog} onClose={()=>setOpen(false)} aria-label="人物・世界の表編集">
      <div className="line"><h3>人物・世界</h3><button onClick={()=>dialog.current.close()}>カードに戻る</button></div>
      <div className="sheetScroll">
        <table><thead><tr>{['種類','名前','別名（読点区切り）','設定','常時適用','削除'].map(h=><th key={h}>{h}</th>)}</tr></thead>
          <tbody>{open&&rows.map((r,i)=>controls(r,i,true))}</tbody>
        </table>
        {!rows.length&&<p>「行を追加」で最初の設定を入力できます。</p>}
      </div>
      <div className="line"><button className="primary" onClick={()=>{
        add()
        requestAnimationFrame(()=>dialog.current?.querySelector('tbody tr:last-child input')?.focus())
      }}><Plus/>行を追加</button><small>変更はカードにも反映されます</small></div>
    </dialog>
    {!open&&rows.map((r,i)=>controls(r,i,false))}
    <button onClick={add}><Plus/>設定を追加</button>
  </>
}

function PortableUpdates({updater,run}){
  const {prefs,changePrefs,checking,checkUpdate,release}=updater
  return <section className="appUpdate">
    <h3>本体の更新</h3>
    <label className="row"><input type="checkbox" disabled={checking} checked={prefs.automatic}
      onChange={e=>changePrefs({automatic:e.target.checked})}/>起動時にGitHubで更新を確認</label>
    <label className="row"><input type="checkbox" disabled={checking} checked={prefs.preview}
      onChange={e=>changePrefs({preview:e.target.checked})}/>プレリリースも含める</label>
    <button disabled={checking} onClick={()=>checkUpdate()}>{checking?'確認中…':'本体の更新を確認'}</button>
    {release&&<>
      <strong>{release.tag}　{(release.size/1048576).toFixed(1)} MB</strong>
      <details open><summary>リリースノート</summary>
        <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',maxHeight:'28vh',overflow:'auto',font:'inherit'}}>{release.notes||'説明はありません'}</pre>
      </details>
      <p>KoboldCppを停止してから更新してください。旧版はEXEの隣に保存します。</p>
      <button disabled={checking} className="primary" onClick={()=>run('portable')}>更新して再起動</button>
    </>}
  </section>
}

export function Tools({tab,p,edit,params,setParams,mode,setMode,engine,configure,info,run,installed,updater,exportBook,
                       rules,setRules,replace,setReplace,notify,histories,loadBook}){
  const [key,setKey]=useState(''),[words,setWords]=useState('')
  const [allChapters,setAllChapters]=useState(false)
  const model=info.models[engine.model]
  const field=(label,k,lines,placeholder)=><Field {...{label,lines,placeholder}} value={p[k]} onChange={v=>edit({[k]:v})}/>
  const slider=(label,k,min,max,step,engineField=false)=>{
    const value=(engineField?engine:params)[k]
    if(!engineField)return <Parameter key={k} {...{label,min,max,step,value}} help={sliderHelp[k]} change={n=>setParams(prev=>({...prev,[k]:n}))}/>
    return <label title={sliderHelp[k]}><span className="line">{label}<output>{value}</output></span>
      <input type="range" aria-description={sliderHelp[k]} {...{min,max,step,value}} onChange={e=>configure({[k]:+e.target.value})}/></label>
  }
  if(tab==='構成')return <>
    <h3>作品の設定</h3>
    {info.colab&&<p>Colab 版です。セルの再実行・終了前に必ず「JSON保存」で端末にダウンロードしてください。</p>}
    {field('タイトル','title',0,'作品名を入力')}
    {field('ジャンル','genre',0,'例：現代ファンタジー')}
    {field('登場人物','characters',4,'名前、性格、口調など')}
    {field('舞台背景','background',4,'時代や場所、世界のルール')}
    {field('続きの展開','additional',3,'次の場面で起こること')}
    <details className="instruction" open>
      <summary>自由指示</summary>
      <textarea aria-label="自由指示" rows={10} placeholder="文体や視点など、AIへの指示" value={p.free_instr} onChange={e=>edit({free_instr:e.target.value})}/>
    </details>
  </>
  if(tab==='人物・世界')return <>
    <h3>人物・世界</h3>
    <p>本文・続きの展開・書き直し指示に名前や別名が出た設定を追加します。常時適用なら一致は不要です。名前は必須です。</p>
    <LoreEditor rows={p.lore} edit={edit}/>
  </>
  if(tab==='生成設定')return <>
    <h3>生成設定</h3>
    {slider('表現の幅 · temperature','temperature',0,1,.01)}
    {slider('候補数 · top_k','top_k',1,64,1)}
    {slider('累積確率 · top_p','top_p',0,1,.01)}
    {slider('繰り返し抑制','repeat_penalty',0,2,.01)}
    {slider('生成量（トークン）','max_new_tokens',64,2048,1)}
    <label title="本文が長すぎるときの処理です。「シンプル」は古い部分を省いて直近の文章を残します。「AI圧縮」は古い部分をAIで要約するため、処理に時間がかかります。">コンテキスト圧縮<select aria-label="コンテキスト圧縮" value={mode} onChange={e=>setMode(e.target.value)}><option>シンプル</option><option>AI圧縮</option></select></label>
    <h3>ガタライズスクリプト</h3>
    <label className="row" title="生成後に、ルールに一致した文字列を変換候補からランダムに選んだ文字列に置き換えます。"><input type="checkbox" checked={replace} onChange={e=>setReplace(e.target.checked)}/>生成結果を変換する</label>
    <label className="row" title="オンにすると標準ルールの代わりに自作ルールを使います。オフにすると編集中のルールが消えるため、必要なら先にJSON保存してください。"><input type="checkbox" checked={!!rules} onChange={e=>setRules(e.target.checked?{}:null)}/>オリジナルを使用・編集</label>
    {rules&&<>
      <UploadFile label="スクリプトを読み込む" help="保存したJSONを読み込み、編集中の変換ルールを置き換えます。" notify={notify} load={async data=>setRules(await api('script/import',data))}/>
      {Object.entries(rules).map(([k,v])=><div className="line" key={k}>{k} → {v.join('、')}<button title="この文字列の変換ルールを削除します。" onClick={()=>{const copy={...rules};delete copy[k];setRules(copy)}}><Trash2/></button></div>)}
      <Field label="変換前" help="生成された文章から探す文字列を入力します。" value={key} onChange={setKey}/><Field label="変換候補（カンマ区切り）" help="置き換え先を半角カンマで区切ります。例：微笑んだ,笑みを浮かべた" value={words} onChange={setWords}/>
      <button title="入力した候補を変換ルールに追加します。同じ変換前の文字列があれば候補を追記します。" disabled={!key.trim()||!words.trim()} onClick={()=>{
        setRules({...rules,[key]:[...(Object.hasOwn(rules,key)?rules[key]:[]),...words.split(',').filter(Boolean)]})
        setKey('');setWords('')
      }}>追加</button>
      <button title="編集中の変換ルールをJSONファイルとしてダウンロードします。" onClick={async()=>{try{download('gscript.json',await api('script/export',rules))}catch(e){notify(e.message)}}}>JSON保存</button>
    </>}
  </>
  if(tab==='KoboldCpp')return <>
    <h3>{info.colab?'Colab でAIを起動':'KoboldCpp'}</h3>
    {info.colab&&<p>生成時は現在の章・構成・適用する人物や世界の設定を Colab に送ります。Google Drive は使用しません。</p>}
    <p>モデルを選び「起動」を押してください。初回はモデルと実行ファイルを自動取得します。</p>
    <label>モデル<select aria-label="モデル" value={engine.model} onChange={e=>configure({model:e.target.value,layers:-1})}>
      <option value="">モデルを選択</option>{Object.keys(info.models).map(m=><option key={m}>{m}</option>)}
    </select></label>
    <div className="row"><button className="primary" onClick={()=>run('start')}><Play/>{engine.exe?'起動':'接続'}</button><button onClick={()=>run('stop')}><Square/>停止</button></div>
    {slider('GPUレイヤー','layers',-1,model?.max_gpu_layer||0,1,true)}
    {slider('コンテキスト長','context',2048,262144,2048,true)}
    {info.colab?<p>最初は動作確認用モデルをお試しください。CPU 使用時は GPU レイヤーを 0 にします。</p>:<>
    <p>メモリ不足の場合は両方の値を下げてください。外部起動時は実行ファイル欄を空にします。</p>
    <Field label="実行ファイル" value={engine.exe} onChange={exe=>configure({exe})}/>
    <Field label="接続先 URL" value={engine.url} onChange={url=>configure({url})}/>
    <h3>バージョン管理</h3><p>同梱版　{installed}</p>
    <div className="row"><button onClick={()=>run('check')}>最新版を確認</button><button onClick={()=>run('install')}>同梱版を更新</button></div>
    <p>本体　{info.version}</p>
    {info.linux&&info.portable&&<p>Linux版の本体更新は配布用tar.gzを展開し、終了後に実行ファイルを入れ替えてください。</p>}
    {info.portable&&updater.prefs&&<PortableUpdates updater={updater} run={run}/>}
    {!info.portable&&<div className="row"><button onClick={()=>run('git')}>更新を確認</button><button onClick={()=>run('update')}>本体を更新</button></div>}
    </>}
  </>
  return <>
    <h3>書き出し</h3>
    <button className="primary" onClick={exportBook}><Download/>作品JSON保存（推奨）</button>
    <p>全章、人物・世界、生成設定、モデル設定、自作の変換ルール、作品を開いてからの各章の採用履歴を保存します。接続先と実行ファイルのパスは含みません。</p>
    <label>テキストの範囲<select aria-label="テキストの範囲" value={allChapters?'all':'current'} onChange={e=>setAllChapters(e.target.value==='all')}>
      <option value="current">現在の章（本文のみ）</option><option value="all">全章（章タイトル付き）</option>
    </select></label>
    <button onClick={()=>allChapters
      ?download((p.title||'作品')+'.txt',p.chapters.map(([name,text],i)=>(name||'第'+(i+1)+'章')+'\n\n'+text).join('\n\n'))
      :download((p.chapters[p.active][0]||'本文')+'.txt',p.chapters[p.active][1])}><Download/>本文を TXT 保存</button>
    <h3>旧形式（互換用）</h3>
    <p>現在の章と採用履歴、一部の設定を保存します。「人物・世界」の個別設定は含みません。</p>
    <button onClick={()=>download((p.title||'作品')+'.json',legacy(p,params,engine,histories[p.active]??{undo:[],redo:[]}))}><Download/>旧形式の JSON 保存</button>
    <h3>読み込み</h3>
    <p>新旧の形式を自動判別します。ファイルに含まれる生成設定も反映されます。</p>
    <UploadFile label="JSONを別作品として開く" load={data=>loadBook(decodeBook(data,info.models))} notify={notify}/>
    {info.colab?<p>JSON保存後、「接続」でAIを停止し、Colabのランタイムを切断してください。</p>:<>
    <h3>終了</h3>
    <button onClick={()=>run('exit')}><Power/>保存して終了</button></>}
  </>
}
