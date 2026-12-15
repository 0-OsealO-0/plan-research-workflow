const tabs=['editing','structure','archive','lab','mentor']
let guide,proposal,historyText,experiments=[],csvText='',pending=false
function tool(name,params={}){return api('tool/'+name,{...params,id:doc.id})}
function tab(name){
 for(const t of tabs){
  el(t).classList.toggle('selected',name===t)
  if(t!=='editing')el(t+'Pane').hidden=name!==t
 }
}
let comparison=null
function resetTools(){
 invalidate();el('secret').value=''
 activeMode=-1;lastTurn=null;modeDrafts={};generation++
 clearContext()
 el('sendState').textContent=''
 el('retry').hidden=true
 el('availability').textContent=''

 comparison=null;el('mode').options[3].disabled=true
 tab('editing')
 proposal=null
 csvText=''
 for(const k of ['csv','ref','question','source','excerpt'])el(k).value=''
 el('reply').textContent=''
 el('mode').selectedIndex=0
 el('unit').value='';el('windows').value='1,3,5,7,11';el('rows').textContent=''
 el('column').replaceChildren();el('reference').replaceChildren()
 el('dataset').selectedIndex=0
 for(const k of ['upload','consent','retain'])el(k).hidden=true
}
function headings(){
 return [...el('draft').value.matchAll(/^(#{1,6})[ \t]+(.+)$/gm)]
}
function updateOutline(){
 if(el('structurePane').hidden)return
 const s=el('sections'),i=s.selectedIndex
 s.replaceChildren()
 for(const h of headings())s.add(new Option('　'.repeat(h[1].length-1)+h[2],h.index))
 if(!s.length)s.add(new Option('请用 ## 加空格标记章节',''))
 s.selectedIndex=Math.max(0,Math.min(i,s.length-1))
}
function jump(){
 const d=el('draft'),at=Number(el('sections').value)
 d.focus();d.setSelectionRange(at,at)
 const mirror=d.cloneNode()
 mirror.removeAttribute('id')
 mirror.style.cssText='position:absolute;left:-10000px;top:0;visibility:hidden;height:0;padding:0;border:0'
 mirror.style.width=d.clientWidth+'px'
 mirror.style.font=getComputedStyle(d).font
 mirror.value=d.value.slice(0,at)
 document.body.append(mirror)
 d.scrollTop=Math.max(0,mirror.scrollHeight-48);mirror.remove()
}
async function substitute(value){
 if(value===el('draft').value)return
 await save()
 el('draft').value=value;modified()
 await save(false,true)
}
on('editing',()=>tab('editing'))
on('structure',()=>{tab('structure');updateOutline()})
el('jump').onclick=jump
el('sections').onchange=jump
for(const [id,direction] of [['up',-1],['down',1]])on(id,async()=>{
 const text=el('draft').value,index=el('sections').selectedIndex
 const result=await tool('move',{text,index,direction})
 if(text===result){note('此方向没有同级章节');return}
 const target=headings()[index]
 await substitute(result)
 const next=headings().findIndex(h=>h[0]===target[0])
 if(next>=0)el('sections').selectedIndex=next
 requestAnimationFrame(jump)
})
on('cite',async()=>{
 const d=el('draft'),offset=Array.from(d.value.slice(0,d.selectionStart)).length
 await substitute(await tool('cite',{text:d.value,offset,reference:el('ref').value}))
 el('ref').value=''
})
async function previewVersion(){
 const key=el('history').value
 historyText=key?await tool('versions',{key}):null
 el('past').textContent=key?historyText:'暂无历史快照。'
 el('recover').hidden=!key
}
async function historyList(){
 const rows=await tool('versions'),s=el('history')
 s.replaceChildren()
 for(const [k,d,n] of rows)s.add(new Option(d+'　·　'+n+' 字符',k))
 await previewVersion()
}
on('archive',async()=>{tab('archive');await historyList()})
on('checkpoint',async()=>{await save();await save(false,true);await historyList()})
el('history').onchange=()=>guard(previewVersion)
on('recover',async()=>{if(historyText!==null){await substitute(historyText);tab('editing')}})

el('dataset').onchange=()=>el('upload').hidden=el('dataset').value==='demo'
el('csv').onchange=()=>guard(async()=>{
 csvText='';el('rows').textContent=''
 const f=el('csv').files[0]
 if(!f)return
 if(f.size>4000000)throw Error('CSV 限 4 MB')
 const csv=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer())
 const data=await tool('columns',{csv})
 csvText=csv
 el('rows').textContent=data.count+' 行　·　'+data.names.length+' 列'
 el('column').replaceChildren();el('reference').replaceChildren(new Option('无参考',''))
 for(const n of data.names)for(const id of ['column','reference'])el(id).add(new Option(n,n))
})
function seriesView(){
 el('record').textContent=doc.stage==='write'?'加入实验记录':'转到实验报告并加入记录'
 const run=experiments[el('runs').selectedIndex]
 el('results').hidden=!run
 if(!run)return
 el('origin').textContent=(run.demo?'合成练习，不能作为实测数据':'本地数据')+'　·　'+run.column+'　·　'+(run.samples||'未知')+' 个有效样本'
 const metric=el('metric')
 metric.replaceChildren()
 for(const k of Object.keys(run.metrics[0]))metric.add(new Option(k,k))
 if(run.metrics[0].RMSE)metric.value='RMSE'
 el('baseline').replaceChildren(...measurements().map(([name],i)=>new Option(name,i)))
 el('compareBox').hidden=run.groups.length<2
 plot()
}
function measurements(){
 const run=experiments[el('runs').selectedIndex],k=el('metric').value
 return run.metrics.map((m,i)=>[Object.entries(run.groups[i]).map(([n,v])=>n==='window'?v+' 点':n+'='+v).join(' '),m[k].value,m[k].unit])
}
function compareResults(rows,key){
 const base=el('baseline').selectedIndex
 const [name,value]=rows[base]
 const fmt=n=>Number.isFinite(n)?String(Number(n.toPrecision(6))):'超出范围'
 const lines=[]
 rows.forEach(([label,v,unit],i)=>{
  if(i===base)return
  const diff=v-value
  let line=label+' 相比 '+name+' 的差值为 '+fmt(diff)+' '+unit
  if(key==='RMSE'){
   if(value===0)line+='（基准为零，无法计算百分比）'
   else if(diff===0)line+='（相同）'
   else line+='（'+(diff<0?'降低':'升高')+fmt(Math.abs(diff/value)*100)+'%）'
  }
  lines.push(line)
 })
 el('delta').textContent=lines.join('\n')
}
el('baseline').onchange=plot
function plot(){
 const rows=measurements(),key=el('metric').value
 compareResults(rows,key)
 const peak=Math.max(...rows.map(r=>Math.abs(r[1])))||1
 const best=Math.min(...rows.map(r=>r[1]))
 el('chart').replaceChildren()
 for(const [name,v,unit] of rows){
  const row=document.createElement('div'),band=document.createElement('i'),value=document.createElement('span')
  row.append(name,band,value);band.style.width=100*Math.abs(v)/peak+'%'
  if(key==='RMSE'&&v===best)band.style.background='#b45834'
  value.textContent=Number(v.toPrecision(6))+' '+unit
  el('chart').append(row)
 }
 el('interpret').textContent=key==='RMSE'?'这组数据中，'+rows.filter(r=>r[1]===best).map(r=>r[0]).join('、')+' 的均方根误差最小。':'条形长度表示绝对值。请结合正负号阅读，数值小不一定代表效果好。'
}
async function refreshRuns(){
 experiments=await tool('runs')
 el('runs').replaceChildren()
 for(const r of experiments)el('runs').add(new Option(r.time+'　'+(r.demo?'合成练习':r.column),r.key))
 el('runs').hidden=!experiments.length
 seriesView()
}
on('lab',async()=>{tab('lab');await refreshRuns()})
el('runs').onchange=seriesView
el('metric').onchange=plot
on('run',async()=>{
 const demo=el('dataset').value==='demo'
 if(!demo&&!csvText)throw Error('请先选择 UTF-8 CSV 文件')
 await save()
 note('本机计算中…')
 try{
 await tool('experiment',{demo,csv:demo?'':csvText,column:el('column').value,reference:el('reference').value,unit:el('unit').value,windows:el('windows').value})
 await refreshRuns()
 }finally{note('已保存到本机')}
})
on('record',async()=>{

 const r=experiments[el('runs').selectedIndex]
 const lines=measurements().map(([name,v,u])=>name+el('metric').value+'='+v+u)
 if(doc.stage!=='write'){
  el('phase').value='write'
  el('format').value=doc.kind
  try{await save(true)}catch(error){
   el('phase').value=doc.stage;el('format').value=doc.kind
   throw error
  }
 }
 el('records').value+='\n# '+(r.demo?'合成练习':'实验')+' '+r.key+'\n'+lines.join('\n')
 modified();await save();tab('editing');el('standards').open=true
})
let activeMode=-1,lastTurn=null,modeDrafts={},generation=0
function clearContext(){
 el('shareProgress').checked=false
 el('turns').replaceChildren()
 el('continuity').hidden=true
}
function chosenTurns(){
 return [...el('turns').querySelectorAll('input[data-turn]:checked')].map(input=>({
  turn:input.dataset.turn,answer:input.closest('section').querySelector('.withAnswer').checked
 }))
}
function updateScope(){
 invalidate()
 const chosen=chosenTurns()
 const parts=chosen.map((row,i)=>'R'+(i+1)+(row.answer?' 问答':' 问题'))
 if(el('shareProgress').checked)parts.push('当前进度')
 el('scopeHint').textContent=parts.length?'本轮附加　'+parts.join(' · '):'本轮只包含你填写的问题和固定指令。'
}
function progressChanged(){
 invalidate()
 if(!doc||el('continuity').hidden)return
 const done=doc.done.flatMap((v,i)=>v?[i+1]:[])
 const next=doc.steps[doc.done.indexOf(false)]||['回顾本阶段','记录一个尚未解决的问题，选择下一阶段']
 el('progressText').textContent='已完成 '+done.length+'/4'+(done.length?'（第 '+done.join('、')+' 步）':'')+' · '+next.join(' · ')
 el('advice').textContent=next[0];el('standard').textContent='完成标准　'+next[1]
}
function showTurns(){
 clearContext()
 if(activeMode!==0)return
 el('continuity').hidden=false
 const turns=guide.turns
 el('unresolved').textContent=turns.filter(t=>!t.resolved).length+' 个待解决'
 const list=el('turns')
 if(!turns.length)list.textContent='收到回复后，点「保存本轮并跟踪」即可在这里继续。'
 for(const t of [...turns].reverse()){
  const row=document.createElement('section'),select=document.createElement('input')
  const answer=document.createElement('input'),more=document.createElement('details')
  const summary=document.createElement('summary'),reply=document.createElement('pre')
  const label=document.createElement('label'),include=document.createElement('label')
  const toggle=document.createElement('button')
  select.type=answer.type='checkbox';select.dataset.turn=t.turn
  answer.className='withAnswer';answer.disabled=true
  label.append(select,(t.resolved?'已解决':'待解决')+' · '+t.date+'　'+t.question)
  select.onchange=()=>{
   if(chosenTurns().length>3){select.checked=false;note('最多引用三轮')}
   answer.disabled=!select.checked
   if(!select.checked)answer.checked=false
   updateScope()
  }
  answer.onchange=updateScope
  summary.textContent='查看上一轮回答（待核实）'
  reply.textContent=t.answer
  more.append(summary,reply)
  include.append(answer,'同时引用这条回答')
  toggle.textContent=t.resolved?'重新打开':'标记已解决'
  toggle.onclick=()=>guard(async()=>{
   await save()
   const r=await api('resolve',{id:doc.id,rev:doc.rev,turn:t.turn,resolved:!t.resolved})
   doc.rev=r.rev;guide.turns=r.turns;showTurns()
   note('状态已更新，引用已清空')
  })
  row.append(label,more,include,toggle);list.append(row)
 }
 progressChanged();updateScope()
}
el('shareProgress').onchange=updateScope
function invalidate(){
 proposal=null
 el('consent').hidden=true
 el('pasted').value=''
 el('spec').textContent=el('prefix').textContent=''
}
function localAdvice(){
 invalidate()
 const mode=el('mode').selectedIndex
 if(activeMode!==mode){
  if(activeMode>=0)modeDrafts[activeMode]=el('question').value
  activeMode=mode;generation++;lastTurn=null
  el('question').value=modeDrafts[mode]||''
  el('reply').textContent=el('sendState').textContent=''
  el('retain').hidden=el('retry').hidden=true
 }
 el('retain').textContent=mode===0?'保存本轮并跟踪':'存为待核实建议'
 showTurns()
 el('citation').hidden=mode!==2
 el('experimentContext').hidden=mode!==3
 if(mode===3){
  el('advice').textContent='解读这组实验'
  el('standard').textContent='仅附上所选指标的汇总，不附原始数据、文件名或列名。请核对单位和问题。'
  el('offline').textContent=comparison.metric==='RMSE'?'误差越小，越接近参考序列。换一段信号试试排序是否稳定。':'均值和标准差描述输出分布，不能单独判断重建质量。'
  return
 }
 el('advice').textContent=guide.action
 if(mode===0)progressChanged()
 if(mode!==0)el('standard').textContent='完成标准　'+guide.standard
 el('offline').textContent=mode===2?guide.checks.join('　'):mode===1?guide.topics[0].join('　'):'先列出手头的材料和最不确定的一点，再写下一个能在十分钟内完成的动作。'
}
on('discuss',async()=>{
 const r=experiments[el('runs').selectedIndex]
 comparison={run:r.key,metric:el('metric').value}
 el('mode').options[3].disabled=false
 el('mode').selectedIndex=3
 el('experimentContext').textContent=r.time+' · '+(r.demo?'合成练习':'本地数据')+' · '+comparison.metric+'\n'+measurements().map(([n,v,u])=>n+'   '+v+' '+u).join('\n')
 await openMentor()
})
on('mentor',openMentor)
let apiConfig=null
function channel(){return el('channel').value}
function resetAnswer(){
 generation++;lastTurn=null;invalidate()
 el('reply').textContent=el('sendState').textContent=''
 el('retain').hidden=el('retry').hidden=true
}
async function probe(){
 const current=doc,type=channel()
 el('prepare').textContent=type==='manual'?'预览要复制的内容':'预览发送内容'
 el('apiPanel').hidden=type!=='api'
 el('dshPanel').hidden=type!=='dsh'
 if(type!=='dsh'){
  el('send').disabled=false
  el('availability').textContent=type==='manual'?'不需要安装 DSH。预览任务，复制到你常用的 AI，再把回复粘贴回来。':'仅在你核对预览并确认后连接。'
  return
 }
 const info=await tool('probe')
 if(doc!==current||channel()!==type)return
 el('availability').textContent=info.message
 el('send').disabled=!info.ready
}
on('probe',probe)
el('channel').onchange=()=>guard(async()=>{
 resetAnswer()
 el('secret').value=''
 await probe()
})
function resetConfig(){
 resetAnswer()
 apiConfig=null
 el('testApi').disabled=true
 el('configStatus').textContent='请应用或读取配置。'
}
for(const id of ['endpoint','modelName','secret','persist'])el(id).oninput=resetConfig
async function configure(op){
 resetConfig()
 const fields=op==='set'?{url:el('endpoint').value,model:el('modelName').value,key:el('secret').value,persist:el('persist').checked}:{}
 el('secret').value=''
 const config=await tool('settings',{op,...fields})
 if(op==='forget'){
  el('endpoint').value=el('modelName').value=''
  el('persist').checked=false
  el('configStatus').textContent='已清除本机配置。已发出的请求无法撤回。'
  return
 }
 apiConfig=config
 el('endpoint').value=config.url
 el('modelName').value=config.model
 el('persist').checked=false
 el('configStatus').textContent=(config.saved?'本机加密配置已启用':'临时配置已启用')+' · 尚未连接'
 el('testApi').disabled=false
}
on('applyApi',()=>configure('set'))
on('loadApi',()=>configure('load'))
on('forgetApi',()=>configure('forget'))
on('testApi',()=>prepare(true))
async function openMentor(){
 if(dirty)await save()
 tab('mentor')
 guide=await tool('guide')
 await probe()
 el('saved').textContent=guide.notes.join('\n\n')||'还没有保存建议。'
 localAdvice()
}
el('mode').onchange=localAdvice
for(const k of ['question','source','excerpt'])el(k).oninput=invalidate
function query(){
 const mode=el('mode').selectedIndex
 return {...(mode===0?{history:chosenTurns(),progress:el('shareProgress').checked}:{}),...(mode===3?comparison:{}),mode,question:el('question').value,source:mode===2?el('source').value:'',excerpt:mode===2?el('excerpt').value:''}
}
async function prepare(test=false){
 if(pending)return
 invalidate()
 const type=channel(),manual=type==='manual'
 if(type==='api'&&!apiConfig)throw Error('请先应用或读取配置。')
 if(dirty)await save()
 await probe()
 const request=test?{test:true}:query()
 if(type==='api'){
  request.handle=apiConfig.handle
  proposal=await tool('apiPreview',request)
  el('destination').textContent=(test?'测试连接 · ':'发送至 ')+proposal.url+' · '+apiConfig.model
  el('prefix').textContent='POST · '+(el('endpoint').value.startsWith('http:')?'本机 HTTP · ':'HTTPS · ')+'如已配置密钥，将在认证头中发送。'
  el('spec').textContent=JSON.stringify(proposal.body,null,2)
 }else{
  proposal=await tool(manual?'manual':'prompt',request)
  el('prefix').textContent=manual?'请作为科研导师，仅根据下面的文字回答。不要使用工具或访问其他文件。':proposal.prefix
  const spec=proposal.spec
  el('spec').textContent=manual?[spec.task,...Object.entries(spec.context).map(([k,v])=>k+'　'+(typeof v==='object'?JSON.stringify(v,null,2):v)),spec.accept].join('\n\n'):JSON.stringify(spec,null,2)
  el('destination').textContent=manual?'只复制下面的指令和任务':'发送给 DSH 桌面端，可能调用远程模型'
 }
 Object.assign(proposal,{request,type,test})
 el('privacy').textContent=manual?'请先移除私密信息。剪贴板可能保留或同步内容，粘贴到其他服务前请再次核对。':'请核对完整内容与目的地。可能产生费用，预览 10 分钟内有效，确认一次只发送一次。'
 el('send').hidden=manual
 el('send').textContent=test?'确认发送测试':type==='api'?'确认发送给此服务':'确认发送给 DSH'
 el('copyTask').hidden=el('pastePanel').hidden=!manual
 el('consent').hidden=false
 el('retry').hidden=true
 el('sendState').textContent=el('send').disabled?'本机环境不完整，发送已禁用。修复后可重新检查。':'尚未发送。'
 el('consent').scrollIntoView({block:'nearest'})
}
on('prepare',()=>prepare(false))
on('retry',()=>prepare(false))
el('dismiss').onclick=()=>{invalidate();el('sendState').textContent='已取消本次预览。'}
el('copyTask').onclick=async()=>{
 const current=proposal
 if(current?.type!=='manual')return
 try{
  await navigator.clipboard.writeText(el('prefix').textContent+'\n\n'+el('spec').textContent)
  if(current===proposal)el('sendState').textContent='已复制。研迹未向外发送，请粘贴到你选择的 AI。'
 }catch{
  if(current===proposal)el('sendState').textContent='剪贴板不可用，请手动选中上方指令和任务复制。'
 }
}
function displayReply(request,result,source){
 lastTurn={question:request.question,answer:result.answer,history:request.history||[]}
 if(request.mode===0)showTurns()
 el('sendState').textContent='已收到'+source+'回复。请核对后再使用。'
 el('reply').textContent='待核实　'+request.question+'\n'+result.answer+'\n'+result.note+(request.mode===3?'\n实验记录 '+request.run+'\n'+el('experimentContext').textContent:'')+(request.source?'\n出处　'+request.source:'')
 el('retain').hidden=false
}
on('usePaste',async()=>{
 if(proposal?.type!=='manual')return
 const answer=el('pasted').value.trim()
 if(!answer)throw Error('请粘贴一条回答。')
 const request=proposal.request
 invalidate()
 displayReply(request,{answer,note:'手动带回 · 请自行核对来源与引用。'},'手动粘贴的')
})
el('send').onclick=async()=>{
 if(pending||!proposal||proposal.type==='manual'||el('send').disabled)return
 const {request,type,test,spec,ticket}=proposal,original=doc,token=generation
 const label=type==='api'?'兼容 API':'DSH'
 invalidate();pending=true;el('prepare').disabled=true
 const previousHidden=el('retain').hidden
 el('retain').hidden=true
 const state=el('sendState'),start=Date.now()
 const tick=()=>{if(doc===original&&token===generation)state.textContent='等待 '+label+' 回复 · '+Math.floor((Date.now()-start)/1000)+' 秒。切换项目或方式不会撤回已发送请求。'}
 tick()
 const timer=setInterval(tick,1000)
 try{
  const result=await tool(type==='api'?'apiSend':'ask',{...request,confirmed:spec,ticket})
  if(doc!==original||token!==generation)return
  if(test){
   el('retain').hidden=previousHidden
   el('configStatus').textContent=state.textContent='已收到有效格式的测试回复，未发送项目材料。'
  }else displayReply(request,result,label)
 }catch(e){
  if(doc!==original||token!==generation)return
  el('retain').hidden=previousHidden
  const reason=e instanceof TypeError?'与本地服务连接中断，无法确认本次请求结果。':e.message
  state.textContent=reason+' 未自动重试。'+(el('reply').textContent?'下方保留的是上一次回复。':'仍可使用离线指南。')
  el('retry').hidden=test
 }finally{clearInterval(timer);pending=false;el('prepare').disabled=false}
}
on('retain',async()=>{
 await save()
 if(activeMode===0){
  const r=await api('remember',{id:doc.id,rev:doc.rev,...lastTurn})
  doc.rev=r.rev;guide.turns=r.turns
  guide.notes.push(r.turns.at(-1).text)
  el('saved').textContent=guide.notes.join('\n\n')
  el('retain').hidden=true
  if(el('question').value===lastTurn.question)el('question').value=''
  showTurns();note('已保存本轮，默认待解决')
  return
 }
 const value=el('reply').textContent
 const r=await api('note',{id:doc.id,rev:doc.rev,note:value})
 doc.rev=r.rev;el('retain').hidden=true
 el('saved').textContent=[...guide.notes,value].join('\n\n')
 note('导师笔记已保存')
})


let selection={}
function clearProfile(){
 selection={}
 el('profileFields').replaceChildren()
 el('profilePane').hidden=true
 el('profileHint').textContent='仅在本机处理'
}
el('profile').onclick=()=>{
 if(el('profileFields').childElementCount)el('profilePane').hidden=!el('profilePane').hidden
 else el('profileFile').click()
}
el('profileFile').onchange=()=>guard(async()=>{
 const f=el('profileFile').files[0]
 el('profileFile').value=''
 if(!f)return
 if(f.size>1024*1024)throw Error('画像文件应小于 1 MB')
 const raw=JSON.parse(await f.text())
 const {fields,values}=await api('profile',raw)
 el('profileFields').replaceChildren()
 for(const [key,value] of Object.entries(values)){
  const label=document.createElement('label'),box=document.createElement('input')
  label.style.display='block';label.style.overflowWrap='anywhere'
  box.type='checkbox';box.value=value;box.name=key;box.checked=!['school','interest'].includes(key)
  label.append(box,' '+fields[key]+'　'+value);el('profileFields').append(label)
 }
 el('profilePane').hidden=false
})
on('applyProfile',async()=>{
 const selected=Object.fromEntries([...el('profileFields').querySelectorAll('input:checked')].map(x=>[x.name,x.value]))
 config.topics=await api('recommend',{profile:selected})
 selection=selected;offset=0;topics()
 el('profileHint').textContent='已选 '+Object.keys(selection).length+' 项'
 el('profilePane').hidden=true
})
on('dropProfile',async()=>{clearProfile();offset=0;await home()})
function expirePacket(){
 el('packetView').textContent=''
 el('getPacket').hidden=true
}
function clearPacket(){
 expirePacket()
 el('bridgePane').hidden=true
 for(const k of ['summary','contribution','link','publicTitle'])el(k).value=''
 el('packetType').selectedIndex=0
}
el('bridgePane').oninput=expirePacket
el('bridge').onclick=()=>{
 if(!el('publicTitle').value)el('publicTitle').value=doc.title
 el('bridgePane').hidden=!el('bridgePane').hidden
}
el('closePacket').onclick=()=>el('bridgePane').hidden=true
on('seePacket',async()=>{
 if(dirty)await save()
 const packet=await api('packet',{id:doc.id,rev:doc.rev,title:el('publicTitle').value,summary:el('summary').value,
 contribution:el('contribution').value,link:el('link').value,result:el('packetType').selectedIndex===1})
 el('packetView').textContent=JSON.stringify(packet,null,2)
 el('getPacket').hidden=false
})
on('getPacket',()=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([el('packetView').textContent],{type:'application/json'}))
 a.download='研迹-先见.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
})

function clearLedger(){
 el('claims').replaceChildren()
 el('sourceChoice').replaceChildren()
 el('measure').textContent=''
 el('sources').hidden=true
 el('auditState').textContent='点击「刷新证据」核对当前正文和本机实验文件。'
}
async function auditClaims(params={}){
 el('report').hidden=true
 if(dirty)await save()
 const result=await api('ledger',{id:doc.id,rev:doc.rev,...params})
 doc.rev=result.rev
 clearLedger()
 const select=el('sourceChoice')
 for(const c of result.choices)select.add(new Option(c.key.split('/').reverse().join(' · '),c.key))
 if(select.length){
  el('sources').hidden=false
  select.onchange=()=>{el('measure').textContent=result.choices[select.selectedIndex].detail}
  select.onchange()
  on('linkClaim',()=>{
   const d=el('draft'),choice=result.choices[select.selectedIndex]
   return auditClaims({op:'link',quote:d.value.slice(d.selectionStart,d.selectionEnd),key:choice.key,version:choice.version})
  })
 }
 el('auditState').textContent='本次检查 · '+result.entries.length+' 条关联'+(select.length?'':'。没有通过复算的 CSV 移动平均实验，请先完成实验或检查本地文件。')
 result.entries.forEach((item,index)=>{
  const row=document.createElement('article')
  const title=document.createElement('strong'),quote=document.createElement('p'),source=document.createElement('small')
  title.textContent=item.status+(item.checked?' · 上次核对 '+item.checked:'')
  quote.textContent=item.quote
  source.textContent=item.detail
  row.append(title,quote,source,document.createElement('br'))
  function action(label,op){
   const button=document.createElement('button')
   button.textContent=label
   button.onclick=()=>guard(async()=>{
    if(op==='remove'&&!confirm('解除这条关联？正文和实验文件将保留。'))return
    await auditClaims({op,index})
   })
   row.append(button)
  }
  if(item.status==='待核查')action('我已核对原句与数据','verify')
  action('解除关联','remove')
  el('claims').append(row)
 })
}
on('audit',()=>auditClaims())

async function preflight(exporting){
 const report=el('report')
 report.hidden=true
 clearLedger()
 el('ledger').open=false
 if(dirty)await save()
 const review=await api('review',snapshot())
 const result=await api('ledger',{id:doc.id,rev:doc.rev})
 const issues=result.entries.filter(item=>item.status!=='本人已核对')
 if(exporting&&!issues.length)return false
 report.replaceChildren()
 const heading=document.createElement('strong')
 heading.textContent=result.entries.length?
  '已关联 '+result.entries.length+' 条 · '+issues.length+' 条需复核（仅检查已关联原句）':
  '尚未关联实验原句。若报告包含实验结果，可到「结论与证据」添加。'
 report.append(heading)
 for(const item of issues){
  const row=document.createElement('div'),label=document.createElement('p')
  label.textContent=item.status+'　「'+item.quote+'」 · '+item.key
  row.className='reviewIssue'
  row.append(label)
  const draft=el('draft'),start=draft.value.indexOf(item.quote)
  if(start>=0&&start===draft.value.lastIndexOf(item.quote)){
   const locate=document.createElement('button')
   locate.textContent='定位原句'
   locate.onclick=()=>{
    draft.focus()
    draft.setSelectionRange(start,start+item.quote.length)
    draft.scrollIntoView({block:'center'})
   }
   row.append(locate)
  }
  const open=document.createElement('button')
  open.textContent='去核对证据'
  open.onclick=()=>guard(async()=>{
   el('ledger').open=true
   await auditClaims()
   el('ledger').scrollIntoView({block:'start'})
  })
  row.append(open)
  report.append(row)
 }
 const details=document.createElement('p')
 details.textContent=review
 report.append(details)
 if(exporting){
  offerWordCopy(report,'保留待核查项，仍导出原文')
 }
 report.hidden=false
 report.scrollIntoView({block:'nearest'})
 return issues.length>0
}

function offerWordCopy(report,label){
 const proceed=document.createElement('button')
 proceed.id='exportAnyway'
 proceed.textContent=label
 proceed.onclick=()=>guard(downloadWord)
 report.append(proceed)
}
