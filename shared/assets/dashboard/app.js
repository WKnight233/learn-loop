'use strict'
let state={}, page=0, selected=today(), focusId='', month=false, pending, busy=false
let filters={}, draft, query=''
const pages=['工作台','复习计划','知识地图','学习资料','模拟评测','薄弱知识','个人设置']
const labels={open:'未开始',doing:'进行中',partial:'部分完成',paused:'暂停',skipped:'跳过',deferred:'延期',done:'已完成'}
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;').replaceAll('>','&gt;')
function today(){
 const d=new Date()
 return new Date(+d-d.getTimezoneOffset()*60000).toISOString().slice(0,10)
}
function addDay(date,n){
 return new Date(Date.parse(date)+86400000*n).toISOString().slice(0,10)
}
function safeUrl(url){
 return /^(https?:\/\/|\/api\/materials\/[\w-][\w.-]*$)/i.test(url||'')?url:''
}
const percent=(a,b)=>b?Math.round(100*a/b)+'%':'暂无数据'
const button=(title,action,id='')=>`<button type="button" data-action="${action}" data-id="${esc(id)}">${esc(title)}</button>`
const input=(name,title,value='',type='text',attrs='')=>`<label>${title}<input type="${type}" name="${name}" value="${esc(value)}" ${attrs}></label>`
const area=(name,title,value)=>`<label>${title}<textarea name="${name}">${esc(value)}</textarea></label>`
const pick=(name,title,opts,value)=>`<label>${title}<select name="${name}">${Object.entries(opts).map(([k,v])=>`<option value="${esc(k)}" ${String(value)===k?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`
const check=(name,title,value)=>`<label><input name="${name}" type="checkbox" ${value?'checked':''}> ${title}</label>`
const form=(kind,body,title,id='')=>`<form data-kind="${kind}" data-id="${esc(id)}">${body}<button class="primary">${title}</button></form>`
const node=id=>state.nodes.find(n=>n.id===id)
const names=()=>Object.fromEntries(state.nodes.map(n=>[n.id,n.name]))
const done=t=>state.checkins[t.id]?.status==='done'
const due=a=>a.due && a.due<=today()
const historyFor=id=>state.attempts.filter(a=>a.node_id===id).sort((a,b)=>a.date.localeCompare(b.date))
function metrics(tasks){
 const required=tasks.filter(t=>t.required)
 const nodes=state.nodes
 return `<section class="stats"><strong>完成度 ${percent(required.filter(done).length,required.length)}</strong>
 <strong>掌握度 ${percent(nodes.filter(n=>state.mastered.includes(n.id)).length,nodes.length)}</strong>
 未考核 ${nodes.filter(n=>!historyFor(n.id).length).length} 项</section>`
}
function link(r){
 return safeUrl(r.url)?`<a href="${esc(r.url)}${r.url.startsWith('/api/materials/')&&state.goal_id?'?goal_id='+encodeURIComponent(state.goal_id):''}" target="_blank" rel="noopener noreferrer">${esc(r.title||r.url)} ↗</a>`:'资料待补充'
}
function taskCard(t){
 const c=state.checkins[t.id]||{}, n=node(t.node_id)
 const day=c.days?.[selected]||(!c.days?c:{})
 const history=Object.entries(c.days||{}).map(([date,row])=>button(date+' · '+(row.minutes??'未计时')+' 分 · 撤销','undo',JSON.stringify([t.id,date]))).join('')
 return `<article><small>${labels[c.status||'open']} · ${t.required?'必做':'选做'} · ${esc(t.minutes)} 分钟 ${t.locked?'· 已锁定':''}${t.paused?' · 已暂停':''}</small>
 <h3>${esc(t.title)}</h3>${esc(n?.exercise)} <p>${(t.resources?.length?t.resources:n?.resources)?.map(link).join(' · ')||button('补充资料','page',3)}</p>
 <p>验收 · ${esc(t.acceptance||n?.question)}</p>
 ${esc(t.steps?.join?.(' · ')||t.steps)} ${esc(t.xp!=null?'预计 '+t.xp+' XP':'')}
 ${n?`<label><input type="checkbox" name="known" data-id="${esc(n.id)}" ${(state.mastery?.[n.id]??(state.mastered.includes(n.id)?3:0))>=3?'checked':''}> 已掌握</label>`:''}
 ${history||(c.status&&c.status!=='open'?button('撤销打卡','undo',JSON.stringify([t.id,t.date])):'')}
 ${focusId?'':button('专注','focus',t.id)}
 <details ${focusId?'open':''}><summary>打卡与笔记</summary>
 ${form('checkin',input('date','实际学习日',selected,'date','required')+pick('status','进度',labels,day.status)+input('minutes','当日累计分钟（可空）',day.minutes??'','number','min="0" max="1440"')+area('note','笔记与卡点',day.note),'保存打卡',t.id)}</details></article>`
}
const dateBar=()=>button('‹ 前一天','day',addDay(selected,-1))+input('selected','查看日期',selected,'date')+button('今天','day',today())+button('后一天 ›','day',addDay(selected,1))
let globalPage=false, target='', creating=false, palette='indigo', mode='system'
const goalUrl=id=>'/goals/'+encodeURIComponent(id)+'?date='+selected
const statuses={draft:'草稿',active:'进行中',paused:'暂停',completed:'已完成',archived:'归档'}
const manage=g=>form('goal',pick('status','状态',statuses,g.status)+input('priority','优先级',g.priority??1,'number','min="1" required'),'更新目标',g.id)
const records=g=>(g.tasks||[]).map(t=>({...t,c:g.checkins?.[t.id]||{},owner:g.title,gid:g.id}))
const unique=(rows,key)=>[...new Map(rows.map(r=>[key(r),r])).values()]
function sessions(groups){
 return groups.flatMap(records).flatMap(t=>t.c.days?
 Object.entries(t.c.days).map(([date,c])=>({...t,date,c})): [t])
}
function totals(groups,date){
 const days=new Set()
 let minutes=0,xp=0
 for(const t of unique(sessions(groups),t=>t.c.event_id||t.c.learning_event_id||JSON.stringify([t.gid,t.id,t.date]))){
 const d=t.c.date||t.date
 if((!date||d===date)&&(t.c.minutes>0||['done','partial'].includes(t.c.status))){
 days.add(d);minutes+=Number(t.c.minutes||0)
 }
 }
 for(const g of groups)for(const day of g.assessment_days||(g.attempts||[]).filter(a=>a.answer).map(a=>a.date))if(!date||date===day)days.add(day)
 const entries=groups.flatMap(g=>g.ledger||[])
 for(const r of unique(entries,r=>r.event_id||r.id||r))if(!date||date===r.date)xp+=Number(r.delta)
 return {minutes,days:days.size,xp}
}
function summary(groups,date){
 const {minutes,days,xp}=totals(groups,date)
 const tasks=unique(groups.flatMap(records).filter(t=>t.required&&!t.paused&&(!date||t.date===date)),t=>t.shared_id||JSON.stringify([t.gid,t.id]))
 const count=tasks.filter(t=>t.c.status==='done').length
 return `<section class="stats"><b>${date?'每日结算':'已排计划'} · 必做 ${count}/${tasks.length} · ${percent(count,tasks.length)}</b><span>打卡 ${days} 天</span><span>${minutes} 分钟</span><strong>${xp} XP</strong></section>`
}
function phases(g){
 return (g.phases||[]).map(p=>{
 const rows=records(g).filter(t=>t.date>=p.start&&t.date<=p.end&&t.required!==false&&!t.paused)
 const days=[...new Set(rows.map(t=>t.date))].sort()
 const count=rows.filter(t=>t.c.status==='done').length
 const complete=days.filter(d=>rows.every(t=>t.date!==d||t.c.status==='done')).length
 return `<article><details><summary>${esc(p.name)} · ${esc(p.status||(count===rows.length&&count?'已完成':today()<p.start?'未开始':today()>p.end?'已到期':'进行中'))} · ${count}/${rows.length} 项 ${percent(count,rows.length)}<br>${esc(p.start)} — ${esc(p.end)} · 完成 ${complete}/${(Date.parse(p.end)-Date.parse(p.start))/86400000+1} 天</summary>
 <p>${esc(p.description)} 验收 · ${esc(p.acceptance||p.goal)}<br>成就 · ${esc(p.achievement||'暂无')}　奖励 · ${esc(p.reward??'待定')}</p>
 ${!globalPage&&p.id&&!(g.achievements||[]).some(a=>a.phase_id===p.id)?button('确认阶段达成','award',p.id):''}
 ${days.map(d=>button(d+' '+rows.filter(t=>t.date===d).map(t=>t.title).join('、'),'day',d)).join('')||'暂未排期'}</details></article>`
 }).join('')||'暂无阶段'
}
function trail(groups){
 const history=groups.flatMap(g=>(g.ledger||[]).map(r=>({...r,title:g.title}))).sort((a,b)=>b.date.localeCompare(a.date))
 const end=selected>today()?selected:today()
 const active=new Set(sessions(groups).filter(t=>t.c.minutes||['done','partial'].includes(t.c.status)).map(t=>t.c.date||t.date))
 return `<article><h2>学习足迹 · 近 84 天</h2><div class="heat">${Array.from({length:84},(_,i)=>{
 const d=addDay(end,i-83),n=totals(groups,d).minutes
 return `<button data-action="day" data-id="${d}" title="${d} · ${n} 分钟" aria-label="${d} · ${active.has(d)?'已学习':'暂无'} ${n} 分钟" class="${n>=60?'deep':active.has(d)?'lit':''}"></button>`
 }).join('')}</div><small>${addDay(end,-83)} — ${end} · 深色 ≥ 60 分钟</small>
 <h3>成就墙</h3>${groups.flatMap(g=>(g.achievements||[]).map(a=>'<p>◆ '+esc(g.title)+' '+esc(a.title||a.name||a.id||a)+' '+esc(a.date)+'</p>')).join('')||'暂无成就'}
 <details><summary>经验流水 · ${totals(groups).xp} XP</summary>${history.map(r=>button([r.date,r.title,r.source,r.delta,'XP'].join(' '),'day',r.date)).join('')||'暂无'}</details></article>`
}
function key(type){
 return JSON.stringify([state.workspace_id,globalPage?'overview':state.goal_id,selected,type])
}
const activeGoals=()=>state.goals.filter(g=>g.status==='active')
function needsForDay(){
 return Object.fromEntries(activeGoals().map(g=>[g.id,records(g)
 .filter(t=>t.date===selected&&!t.paused&&!['skipped','deferred','paused'].includes(t.c.status))
 .reduce((sum,t)=>sum+Number(t.original_minutes??t.minutes??0),0)]))
}
function readNeeds(){
 const needs=needsForDay()
 for(const el of document.querySelectorAll('[data-need]')){
 if(Object.hasOwn(needs,el.dataset.need))needs[el.dataset.need]=el.valueAsNumber
 }
 return needs
}
function budget(rows){
 const slot=[0,6].includes(new Date(selected).getUTCDay())?'weekend':'weekday'
 const cap=globalPage?(state.limits?.[selected]??(slot==='weekday'?60:240)):Number(typeof localStorage!=='undefined'&&localStorage.getItem(key('budget'))!==null?localStorage.getItem(key('budget')):state.budget?.minutes??state.profile?.[slot]??(slot==='weekday'?60:240))
 const needs=globalPage?needsForDay():{}
 const controls=globalPage?activeGoals().map(g=>input('need-'+g.id,esc(g.title)+' · 需求分钟（已分配 '+esc(state.budgets?.[selected]?.[g.id]??0)+'）',needs[g.id],'number',`min="0" max="1440" required data-need="${esc(g.id)}"`)).join(''):''
 const spent=totals(globalPage?state.goals:[state],selected).minutes
 const remaining=rows.map(t=>t.paused||t.c.status==='done'?0:Math.max(0,(t.original_minutes??t.minutes)-(t.c.minutes||0)))
 const total=remaining.reduce((a,b)=>a+b,0)
 const gap=spent+total-cap
 return `<article><h2>${globalPage?'全局':''}时间分配 · ${globalPage?'每日预算':'本机预算'}</h2>${[30,60,90,120].map(n=>button(n+' 分','budget',n)).join('')}
 ${form('budget',input('minutes','自定义分钟',cap,'number','min="0" max="1440" required')+controls,globalPage?'预览分配':'调整')}
 已学 ${spent} 分钟 · 待学 ${total} 分钟 · ${gap>0?'超出 '+gap+' 分钟，请增加预算、降低任务量或改期':'余量 '+(-gap)+' 分钟'}
 <div class="bar">${[spent,...remaining,Math.max(0,-gap)].map((n,i)=>`<span style="flex:${n};background:${i===rows.length+1?'var(--line)':i?'hsl('+i*71+' 55% 51%)':'var(--accent)'}"></span>`).join('')}</div>
 ${rows.map((t,i)=>remaining[i]?esc(t.owner)+' '+esc(t.title)+' '+remaining[i]+' 分':'').filter(Boolean).join(' · ')}</article>`
}
function note(){
 const text=state.notes?.[selected]
 return form('note',area('text',selected+(globalPage?' 全局复盘':' 复盘与卡点'),text),'保存笔记')
}
function overview(){
 const groups=state.goals,all=groups.flatMap(records),rows=all.filter(t=>t.date===selected)
 return dateBar()+summary(groups)+`<div class="columns"><div>${groups.map(g=>`<article><h2><a href="${goalUrl(g.id)}">${esc(g.title)} ↗</a></h2>${summary([g])}${phases(g)}${manage(g)}</article>`).join('')}
 ${calendar(all)}<h2>全部当日任务</h2>${rows.map(t=>`<article><a href="${goalUrl(t.gid)}">${esc(t.owner)}</a> · ${esc(t.title)} · ${esc(t.minutes)} 分钟 · ${esc(labels[t.c.status]||'未开始')}</article>`).join('')||'暂无任务'}</div>
 <aside>${budget(unique(rows,t=>t.shared_id||t))}${summary(groups,selected)}${trail(groups)}${note()}</aside></div>`
}
function encouragement(p,rows){
 if(!rows.some(done))return ''
 const required=rows.filter(t=>t.required&&!t.paused)
 const next=required.find(t=>!done(t))
 const messages={'目标驱动':next?'下一步 · '+next.title:'今天的必做已完成。','温和陪伴':'这一步已经记下了，按自己的节奏继续。','理性专业':'必做完成 '+required.filter(done).length+'/'+required.length+'，核对一下验收结果。','严格督学':'合上资料，独立复述刚完成的关键步骤。'}
 const quotes=['千里之行，始于足下。——《道德经》','学而时习之，不亦说乎？——《论语》']
 return '<p>'+esc(p.encourage===false?'':messages[p.mentor||'目标驱动'])+' '+esc(p.quotes===false?'':p.motto||quotes[Math.floor(Math.random()*quotes.length)])+'</p>'
}
function routeInfo(profile){
 if(profile.outline_source==='host')return '<p>已使用个性化练习清单</p>'
 if(!Array.isArray(profile.matched_topics))return ''
 return '<p>本地初排 · '+esc(profile.matched_topics.join(' / ')||'暂无匹配知识库')+' · 可请导师按目标核对知识点并补全资料</p>'
}
function home(){
 const p=state.profile,all=records(state),rows=all.filter(t=>t.date===selected)
 return dateBar()+routeInfo(p)+`<p>${esc(p.start)} — ${esc(p.end||'长期')} · 进度仅统计已排任务</p>${summary([state])}
 <div class="columns"><div>${sceneInfo("DOMAIN",state.scenes?.[p.domain]||"场景介绍")}${sceneInfo("achievements","场景达成条件")}<h2>阶段进度</h2>${phases(state)}
 ${button('专题与资料库','page',3)}${button('技能树','page',2)}${button('发起评测','page',4)}
 ${calendar(all)}<h2>${selected} · ${esc(rows[0]?.topic||rows[0]?.title||'自主学习')}</h2>
 ${budget(rows)}<div class="cards">${rows.map(taskCard).join('')||button('安排计划','page',1)}</div>
 <details><summary>＋ 添加任务 / 补录</summary>${form('task',input('title','任务','','text','required')+input('date','学习日',selected,'date','required')+input('minutes','计划分钟',30,'number','min="1" required')+pick('node_id','关联知识',{'':'无',...names()})+input('acceptance','验收标准')+pick('repeat','重复',{none:'不重复',daily:'每天',weekly:'每周'})+input('until','重复截止日','','date')+check('required','必做',true),'添加任务')}</details>
 ${!state.achievements?.some(a=>a.phase_id==='final')?button('确认最终目标达成','award','final'):''}
 ${note()}${summary([state],selected)}${encouragement(p,rows)}</div>
 <aside>${trail([state])}<article><h3>待复测</h3>${state.nodes.filter(n=>due(historyFor(n.id).at(-1)||{})).map(n=>button(n.name,'retest',n.id)).join('')||'暂无'}
 <h3>延期</h3>${all.filter(t=>t.date<today()&&!done(t)&&!t.paused).map(t=>button(t.date+' '+t.title,'day',t.date)).join('')||'暂无'}
 <h3>调整历史</h3>${state.versions.map(v=>button(v.id+' '+v.reason,'restore',v.id)).join('')||'暂无'}</article></aside></div>`
}
function calendar(all){
 const first=selected.slice(0,8)+'01',base=month?first:selected
 const start=addDay(base,-((new Date(base).getUTCDay()+6)%7))
 const jump=n=>month?addDay(first,n<0?-1:32).slice(0,8)+'01':addDay(selected,n*7)
 return button('周历','week')+button('月历','month')+button('上一期','day',jump(-1))+button('下一期','day',jump(1))+
 `<div class="calendar">${Array.from({length:month?42:7},(_,i)=>{
 const d=addDay(start,i),ts=all.filter(t=>t.date===d)
 return `<button data-action="day" data-id="${d}" aria-pressed="${d===selected}">周${'一二三四五六'[i%7]||'日'}<br>${d.slice(5)}<br>${ts.filter(t=>t.c.status==='done').length}/${ts.length} 项</button>`
 }).join('')}</div>`
}
function plan(){
 return calendar(records(state))+dateBar()+`
 ${state.tasks.filter(t=>t.date===selected).map(t=>taskCard(t)+form('move',input('date','改期',selected,'date','required')+check('locked','锁定',t.locked),'预览调整',t.id)).join('')}
 <article><h2>滚动计划</h2>${form('plan',pick('action','操作',{generate:'生成 / 局部重排',shift:'整体顺延',pause:'暂停',resume:'恢复'})+
 input('start','开始',selected,'date','required')+input('end','结束',[state.profile.end||"9999-12-31",addDay(selected,6)].sort()[0],'date','required')+
 pick('mode','强度',{minimum:'保底',light:'轻量',standard:'标准',intensive:'强化'},'standard')+input('days','顺延天数',1,'number','min="1"'),'预览计划')}</article>
 <h2>版本历史</h2>${state.versions.map(v=>button(v.id+' · '+v.reason+' · 预览回退','restore',v.id)).join('')||'暂无版本'}`
}
function knowledge(){
 return state.nodes.map(n=>`<article><h3>${esc(n.name)} · ${state.mastered.includes(n.id)?'稳定掌握':historyFor(n.id).length?'待巩固':'待验证'}</h3>
 前置 · ${esc(n.depends.map(id=>node(id)?.name||id).join('、')||'无')}<p>${esc(n.exercise)} · ${esc(n.minutes)} 分钟</p>${esc(n.question)} ${button('专项复测','retest',n.id)}
 ${form('mastery',input('level','自评等级',state.mastery?.[n.id]??0,'number','min="0" max="5" required'),'保存掌握度',n.id)}${button('恢复自动评估','autoLevel',n.id)}</article>`).join('')+
 form('node',input('id','知识 ID','','text','required')+input('name','名称','','text','required')+input('depends','前置 ID（逗号分隔）')+input('minutes','分钟',30,'number','min="1" required')+input('exercise','练习')+input('question','验收题'),'添加或更新节点')
}
function materials(){
 const edit=(r={},id='',i='')=>form('resource',pick('node_id','绑定知识',names(),id)+input('title','标题',r.title,'text','required')+input('url','网址或授权资料路径',r.url,'text','required'),id?'保存修复':'添加资料',i)
 return sceneInfo('resources','场景资料说明')+form('search',input('q','搜索资料',query),'搜索')+state.nodes.map(n=>n.resources.map((r,i)=>
 [n.name,r.title,r.url].join(' ').toLowerCase().includes(query.toLowerCase())?`<article>${esc(n.name)} · ${link(r)}${edit(r,n.id,i)}</article>`:'').join('')).join('')+(state.nodes.length?edit():button('先添加知识','page',2))
}

function interview(){
 return sceneInfo('assessment','场景评测建议')+`<article>${form('activity',area('order','新建评测 · 每行一道题',''),'固定题序')}
 ${(state.activities||[]).map(a=>'<p>'+esc(a.status)+' · '+(a.index||0)+'/'+a.order.length+'</p>'+a.order.map((q,i)=>i===(a.index||0)&&(!a.status||a.status==='active')?button((i+1)+' · '+q,'item',JSON.stringify([a.id,i])):'<p>'+esc(q)+'</p>').join('')).join('')}</article>
 <article><h2>请宿主开始评测</h2>${form('ai',pick('mode','模式',{训练:'训练 · 逐题纠错',正式:'正式 · 集中讲解'})+input('topic','近期学习、项目或到期错题','近期学习'),'生成待办')}
 ${state.requests.map(r=>`<p>${esc(r.kind)} · ${esc(r.status)} ${esc(r.result)} ${button('复制指令','copy',r.kind)} ${r.status==='failed'?button('重试','retry',r.id):''}</p>`).join('')}</article>
 ${state.nodes.length?form('attempt',pick('node_id','记录考核',names())+input('date','日期',today(),'date','required')+area('question','原题','')+area('answer','回答摘要','')+input('score','评分 / 10','','number','required min="0" max="10"')+area('feedback','评分依据、错因与讲解','')+check('independent','独立回答')+check('critical','关键错误')+input('due','复测日期','','date'),'记录结果'):''}
 <h2>评测报告</h2>${metrics(state.tasks)}未测 · ${esc(state.nodes.filter(n=>!historyFor(n.id).length).map(n=>n.name).join('、')||'无')}
 ${state.attempts.slice().reverse().map(report).join('')}`
}
function report(a){
 return `<article>${esc(a.date)} · ${esc(node(a.node_id)?.name)} · ${esc(a.score)}/10 · ${a.independent?'独立':'提示后'} ${a.critical?'关键错误':''}<h3>${esc(a.question)}</h3>${esc(a.answer)}<p>${esc(a.feedback)}</p>复测 · ${esc(a.due||'待定')}</article>`
}
function weak(){
 return form('filter',pick('module','模块',{'':'全部',...names()},filters.module)+pick('priority','优先级',{'':'全部',high:'高 · 到期或关键错误',normal:'常规'},filters.priority)+check('repeat','仅重复错误',filters.repeat),'筛选')+
 (state.nodes.map(n=>{
 const items=historyFor(n.id), last=items.at(-1), count=items.filter(a=>a.score<8||a.critical).length
 if(!last||state.mastered.includes(n.id))return ''
 const priority=due(last)||last.critical?'high':'normal'
 if(filters.module&&filters.module!==n.id||filters.priority&&priority!==filters.priority||filters.repeat&&count<2)return ''
 return `<article><h3>${esc(n.name)} · ${priority==='high'?'高':'常规'} · 错误 ${count} 次</h3>${button('加入计划待办','schedule',n.id)}${button('专项复测','retest',n.id)}<details><summary>历次结果</summary>${items.map(report).join('')}</details></article>`
 }).join('')||'暂无匹配项')
}
const extra={outcome:'期望成果',acceptance:'验收条件',background:'职业背景',modules:'自定义模块',conditions:'意向条件',milestones:'投递与面试节点',exceptions:'例外日期（每行 YYYY-MM-DD=分钟、假期或工作日）',materials:'资料',preferences:'偏好'}
function sceneInfo(key,title){
 const text=state.scene_docs?.[key]
 return text?'<details><summary>'+esc(title)+'</summary><p style="white-space:pre-wrap">'+esc(text)+'</p></details>':''
}
function settings(){
 const p=draft||state.profile||{}
 return Object.entries(state.scene_errors||{}).map(([id,reason])=>'<p>未加载 '+esc(id)+' · '+esc(reason)+'</p>').join('')+`<article><h2>${state.profile?.role?'目标与偏好':'初始化学习档案'}</h2>
 ${form('profile',input('title','目标名称',p.title||p.role,'text','required')+
 pick('domain','领域',{general:'通用学习',...state.scenes,...(p.domain&&!state.scenes?.[p.domain]?{[p.domain]:p.domain+'（未安装）'}:{})},p.domain||'general')+
 input('role','岗位或角色（可选）',p.role)+input('directions','方向（逗号分隔）',p.directions)+
 input('start','开始',p.start,'date')+input('end','结束',p.end,'date')+input('weekday','工作日分钟',p.weekday,'number','min="0" max="1440"')+input('weekend','休息日分钟',p.weekend,'number','min="0" max="1440"')+
 check('encourage','显示学习鼓励',p.encourage!==false)+
 pick('mentor','导师风格',Object.fromEntries(['目标驱动','温和陪伴','理性专业','严格督学'].map(x=>[x,x])),p.mentor||'目标驱动')+
 check('quotes','显示励志文案',p.quotes!==false)+input('motto','自定义座右铭',p.motto)+
 `<details><summary>更多资料与阶段目标</summary>${Object.entries(extra).map(([k,v])=>area(k,v,k==='exceptions'&&p[k]&&typeof p[k]==='object'?Object.entries(p[k]).map(x=>x.join('=')).join('\n'):p[k])).join('')}
 <div id="stages">${(p.phases||[]).map(stage).join('')}</div>${button('增加阶段','add')}</details>
 ${button('暂存到本机文件','save')}<label>恢复草稿<input type="file" accept=".json" id="load"></label>`,'保存档案')}</article>${state.goal_id?manage(state.goals.find(g=>g.id===state.goal_id)||{id:state.goal_id})+form('import',area('markdown','导入 Markdown 档案',''),'导入'):''}`
}
function stage(s={}){
 return `<fieldset>${input('name','阶段',s.name)+input('from','起始',s.start,'date')+input('to','截止',s.end,'date')+input('goal','验收目标',s.goal)+button('删除阶段','remove')}</fieldset>`
}
const views=[home,plan,knowledge,materials,interview,weak,settings]
const $=s=>document.querySelector(s)
function envelope(kind,payload,g){
 if(globalPage&&['note','budget'].includes(kind))return {
 workspace_id:state.workspace_id,scope:'global',goal_id:null,expected_revision:state.revision,
 request_id:crypto.randomUUID(),kind,payload}
 const create=kind==='create'
 return {workspace_id:state.workspace_id,...create?{}:{goal_id:g?.id??state.goal_id},expected_revision:create?0:g?.revision??state.revision,request_id:crypto.randomUUID(),kind,payload}
}
function appearance(){
 Object.assign(document.documentElement.dataset,{theme:palette,mode})
}
function render(){
 appearance()
 const t=state.tasks?.find(t=>t.id===focusId)
 const single=!globalPage&&state.goal_id&&!creating
 const title=globalPage?'全局看板':single?state.profile.title||state.profile.role:'学习目标'
 $('nav').hidden=!!t
 $('nav').innerHTML=(single?pages.map((p,i)=>button(p,'page',i).replace('<button',`<button aria-current="${page===i?'page':'false'}"`)).join(''):'')+
 `<a href="/overview?date=${selected}">全局看板 ↗</a><a href="/?new=1&date=${selected}">＋ 新建目标</a>`+
 pick('palette','主题',{indigo:'经典靛蓝',pine:'松绿',mono:'极简黑白'},palette)+pick('modeUI','明暗',{system:'跟随系统',light:'浅色',dark:'深色'},mode)
 $('main').innerHTML=t?button('退出专注 · '+selected,'exit')+taskCard(t):
 `<header><h1>${esc(title)}</h1>${button('刷新','refresh')}</header>`+
 (globalPage?overview():single?views[page]():creating||!state.goals.length?settings():state.goals.map(g=>`<article><a href="${goalUrl(g.id)}">${esc(g.title)}</a></article>`).join(''))
 $('main').focus({preventScroll:true})
}
function message(s){$('#status').textContent=s}
let dirty=false, failedWrite
async function api(kind,payload,g,retry){
 if(busy)return false
 busy=true
 let write
 message('读取中…')
 try{
 const url=globalPage?'/api/overview':'/api/state'+(target?'?goal_id='+encodeURIComponent(target):'')
 if(kind){
 const body=retry||envelope(kind,payload,g)
 const signature=JSON.stringify({...body,request_id:null})
 write=failedWrite?.signature===signature?failedWrite:{signature,body}
 }
 const res=await fetch(kind?'/api/commands':url,kind?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(write.body)}:{cache:'no-store'})
 let data=await res.json()
 if(!(res.status>=500)||res.ok){
 if(write&&failedWrite===write)failedWrite=null
 write=null
 }
 if(!res.ok)throw Error(data.error||'请刷新后重试')
 if(globalPage&&kind&&!data.preview&&(kind==='goal'||!Array.isArray(data.goals)||data.revision==null)){
 const fresh=await fetch(url,{cache:'no-store'})
 if(!fresh.ok)throw Error('已保存，请刷新全局页')
 data=await fresh.json()
 }
 if(data.preview){
 pending={...payload,preview_key:data.preview_key??data.preview.preview_key}
 const heading=$('dialog h2')
 if(heading)heading.textContent=kind==='budget'?'全局预算预览':'计划变更预览'
 if(kind==='budget'){
 const {after,shortage}=data.preview
 $('pre').textContent=[payload.date+' · '+payload.minutes+' 分钟',...activeGoals().map(g=>
 g.title+' · '+(state.budgets?.[payload.date]?.[g.id]??0)+' → '+(after[g.id]??0)+' 分钟 · 缺口 '+(shortage[g.id]??0)+' 分钟')].join('\n')
 }else{
 const list=p=>[...p.phases.map(x=>[x.name,x.start,x.end,x.goal].join(' ')),...p.tasks.map(t=>[t.id,t.date,t.title,t.minutes,t.locked?'锁定':'',t.paused?'已暂停':''].join(' '))]
 const before=list(state),after=list(data.preview)
 $('pre').textContent=[...(data.preview.warnings||[]),...before.filter(x=>!after.includes(x)).map(x=>'− '+x),...after.filter(x=>!before.includes(x)).map(x=>'+ '+x)].join('\n')||'任务与阶段无变化'
 }
 $('dialog').showModal()
 message('')
 return
 }
 if(kind==='create'){
 creating=false;target=data.goal_id
 selected=data.profile.start||selected
 history.replaceState(null,'',goalUrl(target))
 }
 if(!globalPage&&!creating&&data.goal_id){
 target=data.goal_id
 if(typeof location!=='undefined'&&location.pathname==='/')history.replaceState(null,'',goalUrl(target))
 }
 if(creating)data={scenes:data.scenes,scene_errors:data.scene_errors,workspace_id:data.workspace_id,goals:data.goals,profile:{}}
 const delta=kind&&!globalPage?totals([data]).xp-totals([state]).xp:0
 state=data
 dirty=false

 if(kind==='profile'){draft=null;page=0;selected=state.profile.start||today()}
 render()
 message(kind?'已保存'+(delta?' · '+(delta>0?'+':'')+delta+' XP':''):'');return true
 }catch(e){
 message(e.message+' · 请检查本地服务或刷新')
 if(write){
 failedWrite=write
 dirty=true
 $('#status').insertAdjacentHTML?.('beforeend',button('重试原请求','resend'))
 }
 return false
 }
 finally{busy=false}
}
const request=(kind,id=crypto.randomUUID())=>api('request',{id,kind,status:'pending',result:''})
function setBudget(minutes,needs){
 if(globalPage)return api('budget',{date:selected,minutes,needs:needs??needsForDay()})
 localStorage.setItem(key('budget'),minutes)
 render()
}
async function saveNote(){
 const box=$('form[data-kind=note] textarea')
 if(!box||box.value===box.defaultValue)return true
 return api('note',{date:selected,text:box.value})

}
async function changeDay(d){
 if(busy||!await saveNote())return
 selected=d
 const url=new URL(location.href)
 url.searchParams.set('date',d)
 history.replaceState(null,'',url)
 render()
}
async function click(e){
 const b=e.target.closest('button[data-action]')
 if(!b||busy)return
 const {action:a,id}=b.dataset
 if(a==='resend'&&failedWrite){
 const {body}=failedWrite
 return api(body.kind,body.payload,null,body)
 }
 if(a==='budget'&&globalPage&&!$('form[data-kind=budget]').reportValidity())return
 const needs=a==='budget'&&globalPage?readNeeds():undefined
 if(!['cancel','confirm','save','remove','add','copy'].includes(a)&&!await saveNote())return
 switch(a){
 case 'budget':return setBudget(Number(id),needs)
 case 'award':if(confirm(id==='final'?'已核对最终验收条件并达成目标？':'已核对阶段验收条件并达成目标？'))return api('achievement',{phase_id:id,date:today(),confirmed:true});return
 case 'autoLevel':return api('mastery',{node_id:id,level:null})
 case 'undo':{
 const [task_id,date]=JSON.parse(id)
 if(confirm('撤销 '+date+' 此任务打卡？'))return api('checkin',{task_id,date,status:'open',minutes:0,note:''})
 return
 }
 case 'item':{
 const [activity_id,item_id]=JSON.parse(id)
 const f=$('form[data-kind=attempt]')
 if(!f)return message('请先添加知识点')
 f.dataset.id=id
 f.elements.question.value=state.activities.find(x=>x.id===activity_id).order[item_id]
 f.elements.question.focus()
 return
 }
 case 'refresh':if(!dirty||confirm('刷新会丢弃未提交修改，继续？'))return api();return
 case 'page':page=Number(id);break
 case 'day':return changeDay(id)
 case 'week':month=false;break
 case 'month':month=true;break
 case 'focus':focusId=id;break
 case 'exit':focusId='';break
 case 'restore':return api('plan',{action:a,version_id:state.versions.find(v=>String(v.id)===id).id,confirm:false})
 case 'confirm':$('dialog').close();return api(globalPage?'budget':'plan',{...pending,confirm:true})
 case 'cancel':return $('dialog').close()
 case 'add':return $('#stages').insertAdjacentHTML('beforeend',stage())
 case 'remove':return b.closest('fieldset').remove()
 case 'save':{
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob([JSON.stringify(fields(b.form))],{type:'application/json'}))
 link.download='profile-draft.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);return
 }
 case 'copy':return navigator.clipboard.writeText(id).then(()=>message('已复制'),()=>message('请手动复制指令'))
 case 'retry':return request(state.requests.find(r=>r.id===id).kind,id)
 case 'schedule':case 'retest':page=4;return request((a==='schedule'?'加入计划':'专项复测')+' '+node(id).name+' '+id)
 }
 render()
}
function fields(f){
 const p={}
 for(const el of f.elements){
 if(!el.name||el.closest('fieldset'))continue
 p[el.name]=el.type==='checkbox'?el.checked:el.type==='number'&&el.value!==''?Number(el.value):el.value.trim()
 }
 if(f.dataset.kind==='profile'){
 p.phases=Array.from(f.querySelectorAll('fieldset'),s=>{
 const [name,start,end,goal]=Array.from(s.querySelectorAll('input'),x=>x.value)
 return {name,start,end,goal}
 })
 }
 for(const key of ['directions','depends'])if(key in p)p[key]=p[key].split(/[,，]/).map(x=>x.trim()).filter(Boolean)
 return p
}
async function submit(e){
 e.preventDefault()
 const f=e.target,{kind,id}=f.dataset,p=fields(f)
 if(kind==='note')return saveNote()
 if(kind==='budget'){
 const needs=globalPage?readNeeds():undefined
 if(await saveNote())return setBudget(p.minutes,needs)
 return
 }
 switch(kind){
 case 'goal':if(!await saveNote())return;return api(kind,p,state.goals.find(g=>g.id===id))
 case 'task':p.id=crypto.randomUUID();if(!p.node_id)delete p.node_id;break
 case 'activity':p.id=crypto.randomUUID();p.order=p.order.split(/\n/).map(x=>x.trim()).filter(Boolean);break
 case 'attempt':if(id)[p.activity_id,p.item_id]=JSON.parse(id);break
 case 'mastery':p.node_id=id;p.level=Number(p.level);break
 case 'search':query=p.q;return render()
 case 'filter':filters=p;return render()
 case 'ai':return request(p.mode+'评测 · '+p.topic)
 case 'resource':{
 const n=node(p.node_id)
 if(!n||!safeUrl(p.url))return message('请选择知识并填写 HTTP(S) 地址或授权资料路径')
 const resources=n.resources.slice()
 resources[id===''?resources.length:Number(id)]={title:p.title,url:p.url}
 return api('node',{...n,resources,replace_resources:true})
 }
 case 'node':return api('node',{resources:[],...node(p.id),...p})
 case 'move':return api('plan',{...p,task_id:id,action:'move',confirm:false})
 case 'plan':p.confirm=false;break
 case 'checkin':p.task_id=id;if(p.minutes==='')p.minutes=null;break
 case 'profile':{
 p.role=p.role||p.title
 if(!p.exceptions&&state.profile?.exceptions)p.exceptions={}
 if(!state.goal_id){
 if(!p.phases.length)delete p.phases
 return api('create',p)
 }
 const old=state.profile||{}
 const diff=Object.keys(p).filter(k=>k in old&&JSON.stringify(old[k])!==JSON.stringify(p[k]))
 if(diff.length&&!confirm('确认修改档案？\n'+diff.map(k=>k+' '+JSON.stringify(old[k])+' → '+JSON.stringify(p[k])).join('\n')))return
 break
 }
 }
 if(!await saveNote())return
 return api(kind,p)
}
if(typeof document!=='undefined'){
 const params=new URLSearchParams(location.search)
 globalPage=location.pathname==='/overview'
 target=decodeURIComponent(location.pathname.match(/^\/goals\/([^/]+)$/)?.[1]||'')
 creating=!globalPage&&!target&&params.has('new')
 const date=params.get('date')
 if(/^\d{4}-\d{2}-\d{2}$/.test(date)&&Number.isFinite(Date.parse(date)))selected=date
 palette=localStorage.getItem('ll.palette')||palette
 mode=localStorage.getItem('ll.mode')||mode
 document.addEventListener('input',e=>{if(e.target.form)dirty=true})
 window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}})
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!dirty&&!$('dialog').open)api()})
 if(location.pathname.endsWith('profile.html'))page=6
 document.addEventListener('click',click)
 document.addEventListener('submit',submit)
 document.addEventListener('change',async e=>{
 const x=e.target
 if(x.name==='palette'||x.name==='modeUI'){
 if(x.name==='palette')palette=x.value
 else mode=x.value
 localStorage.setItem('ll.palette',palette)
 localStorage.setItem('ll.mode',mode)
 appearance()
 }
 if(x.name==='known'){
 const level=x.checked?3:0
 x.checked=!x.checked
 if(await saveNote())api('mastery',{node_id:x.dataset.id,level})
 }
 if(x.name==='date'&&x.form?.dataset.kind==='checkin'){
 const row=state.checkins[x.form.dataset.id]?.days?.[x.value]||{}
 for(const field of ['minutes','note','status'])x.form.elements[field].value=row[field]??(field==='status'?'open':'')
 }
 if(x.name==='selected'&&x.value){const value=x.value;x.value=selected;changeDay(value)}
 if(x.id==='load'&&x.files.length){
 try{
 const data=JSON.parse(await x.files[0].text())
 if(typeof data.role!=='string'||!Array.isArray(data.phases))throw Error()
 draft=data;render()
 }catch{draft=null;message('无法读取档案草稿')}
 }
 })
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&focusId){focusId='';render()}})
 api()
}
