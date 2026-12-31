'use strict';
window.G=(()=>{
 const $=(q,el=document)=>el.querySelector(q), $$=(q,el=document)=>Array.from(el.querySelectorAll(q)),D=BHData,A=BHArena;
 const icon=(id,flip=false)=>`<svg class="i${flip?' flip':''}" aria-hidden="true"><use href="#${id}"/></svg>`;
 const esc=t=>String(t??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
 const seed=()=>crypto.getRandomValues(new Uint32Array(1))[0];
 const copy=o=>JSON.parse(JSON.stringify(o));
 const storage={
   get(k,fallback){try{return JSON.parse(localStorage.getItem('bh80.'+k))??fallback}catch{return fallback}},
   set(k,obj){try{if(obj==null)localStorage.removeItem('bh80.'+k);else localStorage.setItem('bh80.'+k,JSON.stringify(obj));return true}catch{return false}}
 };
 const defaults={mode:'time',seconds:60,target:5,day:true,stadium:1,ball:0,keepers:true,layout:0,goal:1,goalLeft:1,goalRight:1,pitch:1,speed:1,sound:true,showPad:false,homeSide:0,homeAdvantage:false,twoLegs:false,swapSides:true,awayGoals:false,extraAwayGoals:false,obstacle:0,shirtNames:false,fps:120,goalWait:1,ready:3,stoppage:true,halftime:false,leavePause:false,itemRate:1,itemLimit:5,keepItems:false,items:null,goalReplay:false,goalPopup:true,endPopup:true,font:'BH',trail:true,trophy:0};
 const modes={time:'计时赛',race:'抢分赛',golden:'金球决胜',penalty:'点球大战',free:'自由赛'};
 const styles=['拦截','争顶','反击','强压','劲射','随机'],levels=['玩家','非常弱','弱','中等','强','非常强'];
 const init2=[['KeyA','KeyD','KeyW','Space'],['ArrowLeft','ArrowRight','ArrowUp','KeyP']];
 const init4=[['KeyA','KeyD','KeyW','KeyS'],['KeyG','KeyJ','KeyY','KeyH'],['KeyL','Quote','KeyP','Semicolon'],['Numpad4','Numpad6','Numpad8','Numpad5']];
 const bindings=storage.get('keys',{})||{};
 function getKeys(n){const d=n===4?init4:init2,b=bindings[n];return Array.isArray(b)&&b.length===d.length&&b.every(t=>Array.isArray(t)&&t.length===4&&t.every(a=>typeof a==='string'))?b:d}
 const keyName=k=>({ArrowLeft:'←',ArrowRight:'→',ArrowUp:'↑',ArrowDown:'↓',Space:'空格',Semicolon:';',Quote:"'",Period:'.',Comma:',',Slash:'/',BracketLeft:'[',BracketRight:']',Minus:'-',Equal:'=',Backquote:'\u0060',Backslash:'\\',ShiftLeft:'左⇧',ControlLeft:'左Ctrl',ControlRight:'右Ctrl'})[k]||k.replace(/^(Key|Digit)/,'').replace('Numpad','N');
 const keyHtml=arr=>arr.map(k=>`<kbd>${esc(keyName(k))}</kbd>`).join('');
 const opt=(value,choices)=>Object.entries(choices).map(([k,t])=>`<option value="${esc(k)}" ${String(k)===String(value)?'selected':''}>${esc(t)}</option>`).join('');
 const grid=(label,key,val,items)=>`<label><span>${esc(label)}</span><select data-option="${key}">${opt(val,items)}</select></label>`;
 const profiles={2:{players:[2,12],kits:[11,60],bots:[0,0],styles:[5,5]},4:{players:[2,0,12,6],kits:[11,11,60,60],bots:[0,0,0,0],styles:[5,5,5,5]}};
 let count=storage.get('count',2)===4?4:2;
 let prefs={...defaults,...storage.get('settings',{})};
 if(![0,1,2,3,4].includes(prefs.stadium)||!D.balls[prefs.ball]||!modes[prefs.mode])prefs={...defaults};
 for(const n of [2,4]){
   const saved=storage.get('lineup'+n);
   if(saved&&['players','kits','bots','styles'].every((k,i)=>saved[k]?.length===n&&Array.isArray(saved[k])&&saved[k].every(id=>Number.isInteger(id)&&id>=0&&id<[D.players.length,D.kits.length,6,6][i])))profiles[n]=saved
 }
 const G={$, $$,lang:storage.get("lang","zh"),getKeys,bindings,defaults,init2,init4,setConfig,setCount,hero,controllers,fullscreen,guide,D,A,icon,esc,storage,seed,copy,opt,grid,modes,levels,styles,keyName,keyHtml,modal,close,toast,keys,config,settings,pick,begin,endView,stop,updateHints,stats,playEvents,room:null,match:null};
 function config(){return {...copy(prefs),...copy(profiles[count]),count,seed:seed()}}
 if(location.protocol==='file:')$('a.return').href='../index.html#v8.0';
 const dialog=$('#panel');let back=null,toastTimer,bind=null,toastEl=$('#message');
 function toast(t,ms=3200){
   if(dialog.open)dialog.append(toastEl);else document.body.append(toastEl);
   toastEl.textContent=t;toastEl.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastEl.hidden=true,ms);
 }
 function close(){bind=null;back=null;if(dialog.open)dialog.close();toastEl.hidden=true}
 function exitModal(){const prev=back;close();prev?.()}
 function modal(title,html,onBack=null,wide=false){
   bind=null;back=onBack;toastEl.hidden=true;
   $('#panelTitle').textContent=title;$('#back').style.visibility=onBack?'visible':'hidden';
   const content=document.createElement('section');content.id='content';content.innerHTML=html;$('#content').replaceWith(content);
   dialog.className=wide?'wide':'';
   if(!dialog.open)dialog.showModal();
   dialog.scrollTop=0;return content
 }
 $('#x').onclick=$('#back').onclick=exitModal;
 dialog.oncancel=e=>{e.preventDefault();if(bind){bind.cancel();return}exitModal()};
 dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientY<r.top||e.clientX>r.right||e.clientY>r.bottom)exitModal()}});
 function persist(){storage.set('lineup'+count,profiles[count]);storage.set('settings',prefs);storage.set('count',count)}
 function setCount(n){count=n===4?4:2;hero()}
 function setConfig(c){
   if(c.count===2||c.count===4)count=c.count;
   for(const k of ['players','kits','styles','bots'])if(Array.isArray(c[k])&&c[k].length===count)profiles[count][k]=c[k].slice();
   for(const k of [...Object.keys(defaults),'homeFields'])if(c[k]!==undefined)prefs[k]=copy(c[k]);
   hero()
 }
 function hero(){
   persist();$('#soundBtn').innerHTML=icon(prefs.sound?'sound':'mute');
   $('#soundBtn').setAttribute('aria-pressed',String(prefs.sound));
   if(G.menu)G.menu(config())
 }
 $('#random').onclick=()=>{
   const p=profiles[count];const pool=D.players.map(v=>v.id);
   for(let i=0;i<count;i++){p.players[i]=pool.splice(seed()%pool.length,1)[0];p.kits[i]=i%2&&count===4?p.kits[i-1]:seed()%D.kits.length}
   hero()
 };
 function controllers(i){
   const p=profiles[count];
   const el=modal('P'+(i+1)+' · 操作方式',`<div class="switch"><button data-bot="0" class="${!p.bots[i]?'active':''}">玩家</button><button data-bot="1" class="${p.bots[i]?'active':''}">电脑</button></div>
     <div class="cols" id="cpu">${grid('电脑强度','bot',p.bots[i]||3,{1:'非常弱',2:'弱',3:'中等',4:'强',5:'非常强'})}${grid('电脑打法','style',p.styles[i],styles)}</div>
     <p class="sub">${count===4?'门将会自动选择扑救和解围策略。只设两位玩家时，按球员编号分配双人键位。':'同屏双人时请用键盘。想在不同设备对战，请选择「在线对战」。'}</p><button class="cta gold" id="apply">确定</button>`);
   let bot=!!p.bots[i];
   const mark=()=>{$('#cpu').hidden=!bot;$$('[data-bot]').forEach(b=>b.classList.toggle('active',!!+b.dataset.bot===bot))};
   mark();el.onclick=e=>{const b=e.target.closest('[data-bot]');if(b){bot=!!+b.dataset.bot;mark()}};
   $('#apply').onclick=()=>{p.bots[i]=bot?+$('[data-option=bot]').value:0;p.styles[i]=+$('[data-option=style]').value;close();hero()}
 }
 function pick(kind,current,done,prev=null){
   const shirt=kind==='kits',pool=D[kind],groups=shirt?['全部','俱乐部','国家队','其他']:['全部','自定义','世界球星'];
   modal(shirt?'选择球衣':'选择球员',`<input id="query" type="search" placeholder="搜索中文名、英文名或简称" autocomplete="off"><div class="chips">${groups.map((n,i)=>`<button class="chip" data-tab="${i}">${n}</button>`).join('')}</div><div class="cards"></div>`,prev,true);
   const query=$('#query'),cards=$('.cards');let tab=0;
   function show(){
     const q=query.value.trim().toLowerCase();
     $$('[data-tab]').forEach(b=>b.classList.toggle('active',+b.dataset.tab===tab));
     cards.innerHTML=pool.filter((p,i)=>(!tab||(shirt?p.category===['','club','nation','other'][tab]:tab===1?i<19:i>=19))&&[p.name,p.zh,p.nick].join(' ').toLowerCase().includes(q)).map(p=>`<button data-choice="${p.id}" class="pick ${p.id===current?'active':''}"><img loading="lazy" alt="" src="${shirt?p.shirt:p.head}"><span>${esc(p.zh)}</span><small>${esc(p.name)}</small></button>`).join('')||'<p class="empty">没有找到匹配项</p>';cards.scrollTop=0
   }
   for(const tabBtn of $$('[data-tab]'))tabBtn.onclick=()=>{tab=+tabBtn.dataset.tab;show()};
   query.oninput=show;
   cards.onclick=e=>{const b=e.target.closest('[data-choice]');if(b){close();done(+b.dataset.choice)}};
   show()
 }
 function settings(previous=null,custom=null,save=null){
   const c=custom||config(),sizes={'.8':'小','1':'标准','1.25':'大'};
   const size={0.8:'小',1:'标准',1.25:'大'};
   const root=modal('比赛设置',`<div class="cols">
    ${grid('赛制','mode',c.mode,modes)}${grid('比赛时长','seconds',c.seconds,Object.fromEntries([3,6,15,30,60,90,120,180,300,600].map(s=>[s,s+' 秒'])))}
    ${grid('抢分目标','target',c.target,Object.fromEntries([1,2,3,5,7,9,10,11,15,21,25,30,40,50,99].map(k=>[k,k+' 球'])))}
    ${grid('球场','stadium',c.stadium,['城市球场','海湾球场','雪山球场','经典球场'])}
    ${grid('光线','day',Number(c.day),['夜晚','白天'])}
    ${grid('足球','ball',c.ball,['标准球','高弹球','低弹球'])}
    ${grid('场地大小','pitch',c.pitch,size)}${grid('左侧球门','goalLeft',c.goalLeft,size)}${grid('右侧球门','goalRight',c.goalRight,size)}
    ${grid('比赛速度','speed',c.speed,Object.fromEntries(Array.from(new Set([.5,.75,1,1.25,1.5,1.75,2,c.speed])).map(k=>[k,k+' ×'])))}
    ${c.count===4?grid('专职门将','keepers',Number(c.keepers),['关闭','开启']):''}
    ${!custom?grid('触屏控制','showPad',+c.showPad,['自动','总是显示']):''}
   </div><p class="sub" id="tip"></p>
   <div class="cols"><button class="soft" id="restore">恢复默认</button><button class="cta gold" id="apply">保存设置</button></div>`,previous);
   const mark=()=>{
     const type=$('[data-option=mode]').value;
     for(const k of ['seconds','target'])$(`[data-option=${k}]`).parentElement.hidden=type!==(k==='seconds'?'time':'race');
     $('#tip').textContent=({golden:'一球定胜负，首个进球直接赢得比赛。',race:'谁先达到目标进球数，谁就获胜。',time:'时间结束时分数高的一方获胜，平局可加时或点球。',penalty:'每队先罚五轮，平局进入突然死亡。向球跑动并按射门，门将按跳跃扑救。',free:'不限时间和进球数，随时从暂停菜单结束。'})[type]
   };
   mark();root.onchange=mark;
   $('#restore').onclick=()=>{$$('[data-option]').forEach(sel=>{const v=defaults[sel.dataset.option];sel.value=String(typeof v==='boolean'?+v:v)});mark()};
   $('#apply').onclick=()=>{
     const patch={};for(const sel of $$('[data-option]')){const k=sel.dataset.option;patch[k]=k==='mode'?sel.value:typeof defaults[k]==='boolean'?!!+sel.value:+sel.value}
     close();if(custom)save({...c,...patch});else{Object.assign(prefs,patch);hero();previous?.()}
   }
 }
 function keys(previous=null,n=0){
   const mode=n||((G.match?.c||config()).bots.filter(x=>!x).length>2?4:2);
   let fresh=copy(getKeys(mode));
   modal('更换键位',`<div class="switch"><button data-keys="2">双人 / 联机</button><button data-keys="4">多人同屏</button></div>
   <div class="keylist"></div><p class="sub">点要修改的按键，再按下新键。冲突时会与原位置交换。在线对战一律用本机第一套键位。</p>
   <div class="cols"><button class="soft" id="restore">恢复默认</button><button class="cta gold" id="apply">保存键位</button></div>`,previous);
   for(const b of $$('[data-keys]')){b.classList.toggle('active',+b.dataset.keys===mode);b.onclick=()=>keys(previous,+b.dataset.keys)}
   const list=$('.keylist');
   function display(){
     bind=null;
     list.innerHTML='<div class="keyrow sub"><span></span><span>左移</span><span>右移</span><span>跳跃</span><span>射门</span></div>'+fresh.map((a,r)=>`<div class="keyrow"><b>${r+1}</b>${a.map((k,i)=>`<button data-k="${r*4+i}">${esc(keyName(k))}</button>`).join('')}</div>`).join('')
   }
   display();
   list.onclick=e=>{
     const b=e.target.closest('[data-k]');if(!b)return;
     const p=+b.dataset.k,r=p>>2,i=p%4;
     for(const btn of $$('[data-k]')){btn.classList.remove('active');btn.textContent=keyName(fresh[+btn.dataset.k>>2][+btn.dataset.k%4])}
     b.classList.add('active');b.textContent='按键…';
     bind={cancel:display,accept(k){
       if(!/^(Key[A-Z]|Digit\d|Numpad\d|Arrow(Up|Down|Left|Right)|Space|Semicolon|Quote|Period|Comma|Slash|BracketLeft|BracketRight|Minus|Equal|Backquote|Backslash|ShiftLeft)$/.test(k)){toast('请使用字母、数字、方向键、标点或空格');return}
       const old=fresh[r][i];
       for(const a of fresh){const j=a.indexOf(k);if(j!==-1)a[j]=old}
       fresh[r][i]=k;display()
     }}
   };
   $('#restore').onclick=()=>{fresh=copy(mode===4?init4:init2);display()};
   $('#apply').onclick=()=>{bindings[mode]=fresh;storage.set('keys',bindings);close();hero();if(G.match)updateHints(G.match);previous?.()}
 }
 function guide(){
   modal('玩法说明',`<div class="guide"><h3>和电脑踢，或一起用同一台设备</h3>
    <p>点左上角的「2人游戏 / 4人游戏」切换人数。用球员上方的箭头选择玩家或电脑打法。点头像选人、点球衣换装，在「单场比赛」里选择赛制和球场。</p>
    <h3>移动、起跳、射门</h3>
    <p>第一位玩家 ${keyHtml(getKeys(2)[0])}，第二位 ${keyHtml(getKeys(2)[1])}。四个按键依次是左移、右移、跳跃、射门。Esc 暂停，Enter 进入赛前设置或继续。手机可横屏操作，触屏只控制第一位真人。</p>
    <h3>邀请朋友</h3><p>两边都打开网页。房主选「在线对战」创建房间，把邀请链接或六位房间号发给朋友。访客加入并准备后由房主开赛。网页房间与 Windows、Mac 下载版分开。</p>
    <h3>锦标赛</h3><p>世界杯、欧冠及自定义赛事的进度只存在当前浏览器。清理站点数据会清除进度。<a href="../v8.0.html" target="_blank" rel="noopener">查看桌面版说明</a></p></div>
    <button class="cta mint" id="openKeys">${icon('keyboard')}更换键位</button>`);
   $('#openKeys').onclick=()=>keys(guide)
 }
 const held=new Set(),touches=new Map();
 function release(){held.clear();touches.clear();$$('[data-touch]').forEach(b=>b.classList.remove('active'))}
 function updateHints(m){
    const c=m.c,humans=c.bots.filter(b=>!b).length;
    const fixed=c.count===4&&c.keepers&&c.layout!==4;
    const four=!m.online&&c.count===4&&(c.layout===4||(!fixed&&humans>2));
    const set=getKeys(four?4:2), pair=getKeys(2);
    let index=0;
    m.controls=c.bots.map((b,i)=>{
       if(m.online)return i===m.slot?pair[0]:null;
       if(b)return null;
       const slot=c.keyOrder?.[i]??i;
       if(fixed){
         const spot=c.swapped?(i+2)%4:i;
         return spot%2?(spot===1?['KeyF','KeyH','KeyT','KeyG']:getKeys(4)[3]):pair[spot>>1]
       }
       return set[four?slot:c.keyOrder?.[i]??index++]||set[0]
    });
    m.hints=c.bots.map((b,i)=>b?'电脑 · '+(c.count===4&&c.keepers&&i%2?'守门':styles[c.styles[i]]) :m.controls[i]?m.controls[i].map(keyName).join('   '):'联机玩家');
    m.names=c.labels?c.labels.slice():[0,1].map(side=>{
       const idx=side*c.count/2;
       if(c.count===2&&c.shirtNames)return D.kits[c.kits[idx]].zh;
         if(c.count===2)return D.players[c.players[idx]].zh;
       return (c.swapped?!side:side)?'橙队':'蓝队'
    });
    $('#pad').hidden=(!prefs.showPad&&!matchMedia('(pointer:coarse)').matches&&!navigator.maxTouchPoints)||!m.controls.some(Boolean);
 }
 function masks(m){
   const primary=m.controls.findIndex(v=>!!v);
   return m.controls.map((set,i)=>{
     if(!set)return m.network?.remote?.[i]||0;
     let n=0;
     for(let k=0;k<4;k++)if(held.has(set[k]))n|=1<<k;
     if(i===primary)for(const t of touches.values())n|=t;
     return n;
   })
 }
 function inputChanged(){
   const m=G.match;if(!m||m.ended||m.paused)return;
   const values=masks(m);
   if(m.guest)m.network.input(values[m.slot],true);
   else values.forEach((v,i)=>m.pending[i]|=v)
 }
 document.addEventListener('keydown',e=>{
   if(bind){if(e.key==='Escape'){e.preventDefault();bind.cancel()}else if(!e.repeat){e.preventDefault();bind.accept(e.code)}return}
   const m=G.match;
   if(dialog.open){
      if(m?.paused&&!e.repeat&&e.code==='Enter'&&$('#continue')){e.preventDefault();resume()}
      return
   }
   if(e.ctrlKey||e.metaKey||e.altKey)return;
   if(!m){
      if($('#pregame')||$('#optionsPanel')||$('#closet')||$('#fastPick'))return;
      if(e.code==='Enter'&&!e.repeat&&!e.target.closest('a,button,input,select')){e.preventDefault();$('#start').click()}
      return
   }
   if(e.code==='Escape'&&!e.repeat){e.preventDefault();if(m.echo)stopReplay(m);else pause();return}
   if(m.controls.some(row=>row?.includes(e.code))){e.preventDefault();if(!e.repeat){held.add(e.code);inputChanged()}}
 });
 document.addEventListener('keyup',e=>{if(held.delete(e.code))inputChanged()});
 for(const btn of $$('[data-touch]')){
   btn.oncontextmenu=e=>e.preventDefault();
   btn.onpointerdown=e=>{e.preventDefault();btn.setPointerCapture(e.pointerId);touches.set(e.pointerId,+btn.dataset.touch);btn.classList.add('active');inputChanged()};
   btn.onlostpointercapture=btn.onpointerup=btn.onpointercancel=e=>{
     touches.delete(e.pointerId);if(![...touches.values()].includes(+btn.dataset.touch))btn.classList.remove('active');inputChanged()
   }
 }
 window.addEventListener('blur',()=>{release();inputChanged()});
 $('.pitch').addEventListener('mouseleave',()=>{const m=G.match;if(m&&!m.online&&m.c.leavePause&&!m.paused&&!m.ended&&!m.echo)pause()});
 document.addEventListener('visibilitychange',()=>{
   const m=G.match;if(!m)return;
   release();inputChanged();if(document.hidden&&!m.online&&!m.echo&&!m.ended&&!m.paused)pause();
   m.prev=performance.now()
 });
 function begin(cfg,opt={}){
   stop();G.hideFast?.();A.sound(prefs.sound);const c=copy(cfg),network=opt.network;
   const m=G.match={c,opt,online:!!network,network,guest:!!network?.guest,slot:network?.slot??0,engine:network?.guest?null:new BHEngine(c),
     title:opt.title||'',log:[],pending:c.bots.map(()=>0),prev:performance.now(),lastEvent:0,frames:[],clip:[],nextSample:0,paused:false,ended:false,loaded:false};
   updateHints(m);$('#menu').hidden=true;$('#field').hidden=false;
   document.body.classList.add('playing');$('#pauseBtn').hidden=m.guest;
   $('#ping').hidden=!m.online;$('#ping').textContent=m.online?'连接中…':'';
   window.scrollTo(0,0);document.activeElement?.blur();
   if(!m.guest){m.s=m.engine.snapshot();A.draw(m.s,m)}
   else if(opt.initial){m.s=opt.initial;A.draw(m.s,m)}
   const start=()=>{if(G.match===m&&!m.loaded){m.prev=performance.now();m.loaded=true;if(m.s)A.draw(m.s,m)}};
   A.preload(c).then(start);setTimeout(start,1300);
   return m
 }
 function stop(){
    release();close();G.match=null;requestAnimationFrame(()=>{if(!G.match)G.refit?.()});
    $('#menu').hidden=false;$('#field').hidden=true;$('#pad').hidden=true;$('#ping').hidden=true;
    document.body.classList.remove('playing')
 }
 function depart(){
   const m=G.match;if(!m)return;
   if(m.online){m.network.returnRoom();return}
   stop();m.opt.onExit?.()
 }
 function playEvents(m,events){
   for(const ev of events){
     if(ev.id<=m.lastEvent)continue;m.lastEvent=ev.id;
     if(ev.type==='goal'||ev.type==='miss'){
       m.log.push({...ev,score:m.s.score.slice()});
       if(ev.type==='goal'){m.clip=[...m.frames,m.s];if(!m.online&&m.c.goalReplay)m.autoReplay=true}
     }
     A.effect(ev)
   }
 }
 function remember(m,s,now){
   if(now<m.nextSample||!['ready','play'].includes(s.phase))return;
   m.nextSample=now+1000/32;m.frames.push(s);
   if(m.frames.length>120)m.frames.shift()
 }
 function drawGuest(m,now){
   if(!m.s)return;
   let s=m.s;
   if(m.old&&s.phase==='play'&&m.old.phase===s.phase){
      const t=Math.min(1,Math.max(0,(now-m.incoming)/m.interval));
      const mix=(a,b)=>a+(b-a)*t;
      const moved=(a,b)=>({...b,x:mix(a.x,b.x),y:mix(a.y,b.y),fx:mix(a.fx,b.fx),fy:mix(a.fy,b.fy)});
      s={...s,ball:{...s.ball,x:mix(m.old.ball.x,s.ball.x),y:mix(m.old.ball.y,s.ball.y)},players:s.players.map((p,i)=>moved(m.old.players[i],p))}
   }
   A.draw(s,m)
 }
 G.receive=(s,events,paused)=>{
   const m=G.match;if(!m||!m.guest||m.ended)return;
   const now=performance.now();
   m.old=m.s;m.s=s;m.interval=Math.min(85,Math.max(20,now-(m.incoming||now)));m.incoming=now;
   remember(m,s,now);playEvents(m,events);
   if(paused!==m.paused){
      m.paused=paused;release();
      if(paused)modal('房主已暂停','<p class="sub">等待房主继续比赛。</p><button id="quit-room" class="soft danger">退出房间</button>',()=>{if(G.match===m)toast('等待房主继续')});
      else if(dialog.open)close();
      if($('#quit-room'))$('#quit-room').onclick=()=>m.network.leave()
   }
   if(s.phase==='end')finish(m)
 };
 function frame(now){
    const m=G.match;if(!m)return;
    if(!m.online&&m.c.fps&&now-m.prev<1000/m.c.fps-.4)return;
    const dt=Math.min(.15,Math.max(0,(now-m.prev)/1000));m.prev=now;
    if(m.echo){const frame=m.clip[Math.floor((now-m.echo)/43)];if(frame)A.draw(frame,m,true);else stopReplay(m);return}
    if(m.ended||!m.loaded)return;
    if(m.online&&(!m.nextPing||now>=m.nextPing)){
      const r=G.room?.stats?.();$('#ping').textContent=G.room?.transport==='local'?'同浏览器':(r?.rtt==null?'联机':r.rtt+' ms');m.nextPing=now+700;
    }
    if(m.paused)return;
    if(m.autoAt){
       const frame=m.clip[Math.floor((now-m.autoAt)/39)];
       if(frame){A.draw(frame,m,true);return}
       m.autoAt=0;$('#pauseBtn').hidden=false;A.draw(m.s,m)
    }
    if(m.guest){m.network.input(masks(m)[m.slot],false);if(m.s)drawGuest(m,now);return}
    const input=masks(m).map((v,i)=>v|m.pending[i]);m.pending.fill(0);
    m.engine.step(dt,input);m.s=m.engine.snapshot();
    remember(m,m.s,now);playEvents(m,m.engine.events);
    if(m.online)m.network.broadcast(m,false);
    if(!document.hidden)A.draw(m.s,m);
    if(m.s.phase==='end')finish(m);
    else if(!m.online&&m.autoReplay&&m.clip.length&&m.s.phase==='play'){
       m.autoReplay=false;m.autoAt=now;release();$('#pauseBtn').hidden=true
    }else if(!m.online&&m.c.halftime&&!m.half&&m.c.mode==='time'&&m.s.phase==='play'&&m.s.elapsed>=m.c.seconds/2){
       m.half=true;m.restartHalf=true;pause();$('#panelTitle').textContent='中场休息'
    }
 }
 function loop(now){requestAnimationFrame(loop);frame(now)}
 requestAnimationFrame(loop);
 setInterval(()=>{if(G.match?.online&&document.hidden)frame(performance.now())},40);
 function resume(){
   const m=G.match;if(!m||m.guest)return;
   if(m.restartHalf){m.restartHalf=false;m.engine.secondHalf();m.s=m.engine.snapshot()}
   close();release();m.paused=false;m.prev=performance.now();
   if(m.online)m.network.broadcast(m,true)
 }
 function pause(){
   const m=G.match;if(!m||m.ended)return;
   if(m.autoAt){m.autoAt=0;$('#pauseBtn').hidden=false;return}
   if(m.guest){askQuit();return}
   release();m.paused=true;if(m.online)m.network.broadcast(m,true);
   const el=modal('比赛暂停',`<div class="scoreline"><span class="blue">${esc(m.names[0])}</span><strong>${m.s.score.join(' : ')}</strong><span class="orange">${esc(m.names[1])}</span></div>
   <p class="sub">${m.controls.map((r,i)=>r?`<span>P${i+1}　${keyHtml(r)}</span> `:'').join('')}</p>
   <button class="cta gold" id="continue">${icon('play')}继续比赛</button>
   <div class="cols"><button class="soft" id="adjust">更换键位</button><button class="soft" id="muteIt">${prefs.sound?'关闭':'开启'}音效</button>
   <button class="soft" id="touchIt">${$('#pad').hidden?'显示':'隐藏'}触屏键</button>
   <button class="soft" id="screen">切换全屏</button></div>
   ${m.c.mode==='free'?'<button class="cta mint" id="settle">结束并查看赛果</button>':''}
   <button class="soft danger" id="exit">${m.online?'全员返回房间':m.opt.onDone?esc(m.opt.exitText||'返回赛事中心'):'返回主菜单'}</button>`,resume);
   $('#continue').onclick=resume;$('#exit').onclick=depart;$('#adjust').onclick=()=>keys(pause);
   $('#muteIt').onclick=()=>{flipSound();pause()};
   $('#touchIt').onclick=()=>{$('#pad').hidden=!$('#pad').hidden;resume()};
   $('#screen').onclick=fullscreen;
   if($('#settle'))$('#settle').onclick=()=>{resume();m.engine.finish();m.s=m.engine.snapshot();finish(m)}
 }
 function askQuit(){
   const m=G.match;if(!m)return;
   if(m.echo){stopReplay(m);return}
   if(!m.guest&&!m.ended){pause();return}
   if(m.ended){endView(m);return}
   release();inputChanged();modal('退出联机比赛？','<p class="sub">离开后，电脑会接管你的位置。</p><div class="cols"><button class="soft" id="stay">留在比赛</button><button class="cta gold" id="quit-room">退出房间</button></div>');
   $('#stay').onclick=close;$('#quit-room').onclick=()=>m.network.leave()
 }
 function finish(m){
   if(m.ended)return;
   m.ended=true;release();A.draw(m.s,m);
   if(m.online&&!m.guest)m.network.broadcast(m,true);
   endView(m)
 }
 function stats(m){
   const s=m.s;
   const lines={shots:'射门',headers:'头球',saves:'扑救',jumps:'跳跃',touches:'触球',possession:'控球率',distance:'跑动距离'};
   const rows=Object.entries(lines).map(([key,text])=>{
      const v=s.stats.map(a=>key==='distance'?Math.round(a[key]/10):a[key]),sum=v[0]+v[1];
      const side=i=>`<span class="${i?'right orange':'left blue'}">${v[i]}${key==='possession'?'%':''}<i style="width:${sum?v[i]*80/sum:0}%"></i></span>`;
      return `<div class="stat">${side(0)}<small>${text}</small>${side(1)}</div>`
   }).join('');
   let timeline=m.log.map(e=>{
      const i=e.slot,idx=i>=0&&i<m.c.count?m.c.players[i]:m.c.players[e.side*m.c.count/2];
      return `<tr><td>${A.time(e.t)}</td><td>${esc(m.c.labels?D.kits[m.c.kits[e.side*m.c.count/2]].nick:D.players[idx].nick)}</td><td>${e.type==='goal'?'进球':'罚失'}</td><td>${e.score.join(' : ')}</td></tr>`
   }).join('');
   return `<div class="scoreline"><span class="blue">${esc(m.names[0])}</span><strong>${s.score.join(' : ')}</strong><span class="orange">${esc(m.names[1])}</span></div>
   <details class="pg-stats"><summary>比赛统计</summary><div class="statbox">${rows}</div></details>${timeline?`<details><summary>比赛事件 · ${m.log.length}</summary><div class="scroll"><table>${timeline}</table></div></details>`:''}`
 }
 function stopReplay(m){m.echo=0;A.draw(m.s,m);$('#pauseBtn').hidden=m.guest;endView(m)}
 function endView(m){
   if(G.match!==m)return;
   const w=m.s.winner,tie=w<0;
   const main=m.opt.onDone?esc(m.opt.doneText||'继续赛事'):m.online?(m.guest?'等待房主':'再来一局'):'再来一局';
   const exit=m.online?m.guest?'退出房间':'全员返回房间':m.opt.onDone?'进入下一场':'返回选人';
   const next=()=>{
     if(m.opt.onDone){stop();m.opt.onDone(m);return}
     if(m.online){if(m.guest)m.network.leave();else m.network.returnRoom();return}
     stop()
   };
   modal(tie?'全场结束 · 平局':m.names[w]+' 获胜',stats(m)+`
     <div class="cols">${m.clip.length?'<button class="soft" id="echo">进球回放</button>':''}
     ${!m.opt.onDone?`<button class="soft" id="out">${exit}</button>`:''}
     </div>
     ${tie&&!m.online&&!m.opt.onDone?'<div class="cols"><button class="soft" id="extra">加时 30 秒</button><button class="soft" id="pk">点球决胜</button></div>':''}
     ${!m.guest?`<button id="again" class="cta gold">${icon(m.opt.onDone?'arrow':'repeat',!!m.opt.onDone)}${main}</button>`:'<p class="sub">等待房主选择再战或返回房间。</p>'}`,next);
   G.portraits?.(m);dialog.classList.toggle('endBanner',m.c.endPopup===false);
   if($('#out'))$('#out').onclick=next;
   if($('#again'))$('#again').onclick=()=>{if(m.opt.onDone)next();else if(m.online)m.network.start();else begin({...m.c,seed:seed()})};
   if($('#extra'))$('#extra').onclick=()=>{const f=begin({...m.c,mode:'time',seconds:30,seed:seed()},{title:'加时赛'});f.engine.score=m.s.score.slice()};
   if($('#pk'))$('#pk').onclick=()=>begin({...m.c,mode:'penalty',seed:seed()});
   if($('#echo'))$('#echo').onclick=()=>{close();m.echo=performance.now();$('#pauseBtn').hidden=true}
 }
 async function fullscreen(){
   try{
     if(document.fullscreenElement)await document.exitFullscreen();
     else if(document.documentElement.requestFullscreen)await document.documentElement.requestFullscreen();
     else toast('请使用浏览器的全屏功能')
   }catch{toast('当前浏览器不可全屏')}
 }
 function flipSound(){prefs.sound=!prefs.sound;A.sound(prefs.sound);hero()}
 $('#soundBtn').onclick=flipSound;$('#theme').onclick=()=>{prefs.day=!prefs.day;hero()};$('#fullBtn').onclick=fullscreen;
 $('#keys').onclick=()=>keys();$('#guide').onclick=guide;$('#setup').onclick=()=>G.options();
 $('#start').onclick=()=>G.single();$('#tournament').onclick=()=>G.cupMenu();
 $('#online').onclick=()=>G.connect();$('#pauseBtn').onclick=pause;$('#leave').onclick=askQuit;
 hero();
 return G
})();

