'use strict';
((G)=>{
 const {$,D,esc,A}=G;
 // The order, time limits and score stops match Game._mode in the desktop edition.
 const TIMES=[3,6,15,30,60,90,120,180,300,600],TARGETS=[2,3,5,7,9,11,15,21,25,30,40,50,99];
 const MODES=['time','legs','race','penalty','golden','free'],SIZES=[.8,1,1.25],TEAM=[1,1.25,1.5];
 const obstacleNames=[
   ['无障碍','None'],['中央大圆','Center circle'],
   ...Array(3).fill(['对称 · 低密度','Symmetric · Low']),['对称 · 高密度','Symmetric · High'],
   ...Array(2).fill(['对称挡板','Symmetric boards']),['不对称挡板','Asymmetric boards'],
   ['错位闸门','Offset gates'],['风车','Pinwheel'],['低位双翼','Low wings'],['低位阶梯','Low steps'],
   ['低位错落','Low offset'],['降低顶棚 · 30%','Low ceiling · 30%'],['无顶场地','Open ceiling']
 ];
 const tr=(zh,en)=>G.lang==='en'?en:zh;
 const cycle=(list,value,delta)=>list[(list.indexOf(value)+list.length+delta)%list.length];
 const nearest=(list,value)=>list.reduce((a,b)=>Math.abs(b-value)<Math.abs(a-value)?b:a);
 const wrap=(n,limit)=>(n+limit)%limit;
 const clamp=(n,lo,hi)=>Math.min(hi,Math.max(lo,n));
 const goalKey=i=>i===0?'goalLeft':'goalRight';
 const sizeOf=(value,four)=>four?TEAM[SIZES.indexOf(value)]:value;
 const venues=[3,0,1,2];
 const bgIndex=c=>2*Math.max(0,venues.indexOf(c.stadium))+(c.day?0:1);
 const fixed=c=>c.count===4&&c.keepers&&c.layout!==4;
 function keyLayout(c){
   const humans=c.bots.filter(x=>!x).length;
   return c.count===4&&!fixed(c)&&(c.layout===4||humans>2)?4:2
 }
 function keyIndices(c){
   const four=keyLayout(c)===4;
   let next=0;
   return c.bots.map((bot,i)=>bot?null:four?i:next++)
 }
 function teamName(c,side){
   if(c.count===2)return 'P'+(side+1);
   return side===0?tr('蓝队','Blue'):tr('橙队','Orange')
 }
 function color(c,i){
   if(c.count===4)return i?'#ff9b49':'#59c2ff';
   const raw=D.players[c.players[i]].color;
   if(!/^#[a-fA-F0-9]{6}$/.test(raw))return i?'#ff8687':'#ff9831';
   const rgb=raw.slice(1).match(/../g).map(hex=>parseInt(hex,16));
   const light=([r,g,b])=>r*.25+g*.64+b*.11;
   if(light(rgb)>=164)return raw;
   const factor=Math.min(164/Math.max(1,light(rgb)),255/Math.max(1,...rgb));
   const bright=rgb.map(n=>Math.round(n*factor)),l=light(bright);
   return 'rgb('+bright.map(n=>Math.round(n+Math.max(0,(164-l)/(255-l))*(255-n))).join(',')+')'
 }
 function applyField(c,[bg,obstacle]){
   c.stadium=venues[Math.floor(bg/2)];c.day=!(bg%2);c.obstacle=obstacle
 }
 // Reuse the physics geometry for a scaled diagram, including the two different goal openings.
 function mini(c,index){
   const team=c.count===4,scale=sizeOf(c.pitch,team),w=team?188*scale/1.5:150*scale,h=team?116*scale/1.5:93*scale;
   const [points,rails]=BHEngine.layouts?.[index]||[[],[]];
   const top=index===14?192:0;
   const goals=[0,1].map(i=>{
     const x=i?1050:0,d=i?-1:1,y=650-210*sizeOf(c[goalKey(i)],team)/scale;
     return `<path d="M ${x} ${y} h ${d*94/scale} V650" fill="none" stroke="white" stroke-width="7"/>`
   }).join('');
   return `<svg width="${w}" height="${h}" viewBox="0 0 1050 650" preserveAspectRatio="none" aria-hidden="true">
    <path d="M525 0v650" stroke="#75a7bc" stroke-width="7"/><path d="M0 640h1050" stroke="#1d886b" stroke-width="13"/>
    ${goals}<g fill="#0b1e36" stroke="#0b1e36">
     ${index===15?'<path d="M525 188V25m-49 50 49-53 49 53" fill="none" stroke-width="19"/>':`<path d="M0 ${150+top} V0H1050V${150+top}L900 ${top}H150Z"/>`}
     ${points.map(([x,y,r])=>`<circle cx="${x}" cy="${y}" r="${r}"/>`).join('')}
     ${rails.map(([x,y,u,v,r])=>`<path d="M${x} ${y}L${u} ${v}" stroke-linecap="round" stroke-width="${2*r}"/>`).join('')}
    </g></svg>`
 }
 G.single=()=>{
   if($('#pregame')||G.match||G.room)return;
   G.hideFast?.();
   const c=G.config(),team=c.count===4;
   c.seconds=nearest(TIMES,c.seconds);c.target=nearest(TARGETS,c.target);
   c.pitch=nearest(SIZES,c.pitch);c.goalLeft=nearest(SIZES,c.goalLeft||c.goal||1);c.goalRight=nearest(SIZES,c.goalRight||c.goal||1);
   c.homeSide=[0,1,2].includes(c.homeSide)?c.homeSide:0;
   c.layout=[0,2,4].includes(c.layout)?c.layout:0;
   c.obstacle=obstacleNames[c.obstacle]?c.obstacle:0;
   c.homeFields=[0,1].map(i=>{
     const [bg,idx]=Array.isArray(c.homeFields?.[i])?c.homeFields[i]:[];
     return [Number.isInteger(bg)&&bg>=0&&bg<8?bg:bgIndex(c),obstacleNames[idx]?idx:c.obstacle]
   });
   let mode=c.twoLegs?'legs':c.mode,field=0,dirtyBg=true,closed=false;
   const levels=c.bots.map(v=>v||3),modes={
      time:()=>tr('计时赛','Time')+' '+c.seconds+'"',race:()=>tr('先得 '+c.target+' 分','First to '+c.target),
      golden:()=>tr('金球决胜','Golden Ball'),free:()=>tr('自由赛','Free Game'),
      penalty:()=>tr('点球大战','Penalties'),legs:()=>tr('主客场比赛','Home & Away')
   };
   const host=document.createElement('section');host.id='pregame';
   host.setAttribute('aria-label',tr('单场比赛设置','Match setup'));
   host.innerHTML=`<div class="pg-frame"><div class="pg-screen ${team?'pg-team':'pg-duel'}">
    <canvas id="pgField" width="1050" height="750"></canvas>
    <div class="pg-ui"></div><span class="pg-tip" hidden></span></div></div>`;
   document.body.append(host);document.body.classList.add('preparing');
   const menu=$('#menu'),wasInert=menu.inert;menu.inert=true;
   const frame=$('.pg-frame',host),screen=$('.pg-screen',host),ui=$('.pg-ui',host),canvas=$('#pgField',host),hint=$('.pg-tip',host);
   screen.classList.toggle('pg-en',G.lang==='en');
   function resize(){
     const w=host.clientWidth,h=host.clientHeight;
     const narrow=w<h;
     const width=narrow?726:1050,height=narrow?1108:750;
     const factor=narrow?w/width:Math.min(w/width,h/height);
     frame.style.width=width*factor+'px';frame.style.height=height*factor+'px';
     screen.classList.toggle('pg-port',narrow);screen.style.transform='scale('+factor+')';
   }
   const observer=new ResizeObserver(resize);observer.observe(host);resize();
   const button=(id,text,label,cls='',extra='')=>`<button type="button" data-pg="${id}" class="${cls}" aria-label="${esc(label)}" ${extra}>${text}</button>`;
   const arrows=(key,label,value,cls='',extra='')=>{
     const arrow=delta=>button(key,`<i></i>`,label+(delta===1?tr('下一项',' next'):tr('上一项',' previous')),'pg-arrow',`data-dir="${delta}"`);
     return `<div data-wheel="${key}" class="pg-choose ${cls}" ${extra}>${arrow(-1)}${value}${arrow(1)}</div>`
   };
   const toggle=(key,label,value)=>button(key,`<i></i>${value?tr('是','Yes'):tr('否','No')}`,label,'pg-toggle',`aria-pressed="${!!value}"`);
   const fit=(text,limit=5)=>`<span style="font-size:${Math.min(100,Math.round(100*(G.lang==='en'?limit*1.55:limit)/Math.max(1,text.length)))}%">${esc(text)}</span>`;
   const role=i=>{
     const bot=c.bots[i],key=keyIndices(c)[i],isKeeper=team&&i%2&&(c.keepers||mode==='penalty');
     const kind=(isKeeper?tr('门将','GK')+(bot?' CPU':''):bot?'CPU':tr('玩家','Human'));
     const name='P'+(i+1)+' '+kind;
     const actions=fixed(c)?(i%2?(i===1?['KeyF','KeyH','KeyT','KeyG']:G.getKeys(4)[3]):G.getKeys(2)[i>>1]):G.getKeys(keyLayout(c))[key]||[];
     const cap=(n,cls)=>{
       const key=actions[n]==='Space'?tr('空格','SP'):G.keyName(actions[n]);
       return `<span class="pg-key ${cls}">${fit(key,/[\u4e00-\u9fff]/.test(key)?1.3:2)}</span>`
     };
     const style=tr(G.styles[c.styles[i]],['Block','Headers','Counter','Press','Power','Random'][c.styles[i]]);
     const level=tr(G.levels[bot],['Player','Very weak','Weak','Medium','Strong','Very strong'][bot]);
     const keys=!bot?`${cap(0,'pg-l')}${cap(1,'pg-r')}${cap(2,'pg-j')}${cap(3,'pg-k')}<span class="pg-shoot">${tr('射门','Shoot')}</span>`:'';
     const cpu=bot?`<b>${fit(isKeeper?tr('守门','Keeper'):style,5)}</b><span class="pg-dots">
        ${Array.from({length:6},(_,r)=>`<i class="${r===c.styles[i]?'pg-on':''}"></i>`).join('')}</span>`:'';
     const tip=tr('点击切换玩家和电脑，箭头切换打法，点击难度可调整电脑水平。','Click to switch CPU. Arrows change tactics. Click difficulty to adjust CPU skill.');
     return `<div class="pg-seat" data-tip="${tip}">
       <div class="pg-bank">
         ${arrows('role'+i,name,button('bot'+i,fit(name,5),name),'pg-player')}
         ${button('bot'+i,bot?cpu:keys,name,'pg-control')}
       </div>
       ${bot?button('level'+i,fit(level,7),tr('调整难度','CPU level')+' P'+(i+1),'pg-level',`data-wheel="level${i}"`):''}
      </div>`
   };
   function sides(){
     return [0,1].map(i=>{
       const name=teamName(c,i);
       return `<div class="pg-side pg-side${i}" style="--side:${color(c,i)}">
        <div class="pg-banner">${fit(name,5)}</div>
        ${team?role(2*i)+role(2*i+1):role(i)}</div>`
     }).join('')
   }
   function venue(){
     let item=`<span>${tr('中立场地','Neutral')}</span>`;
     if(c.homeSide)item=[0,1].map(i=>{
       const home=c.homeSide===i+1;
       return `<span class="${home?'home':''}">${fit(teamName(c,i),5)}${team?'<br>':' '}${home?tr('主场','Home'):tr('客场','Away')}</span>`
     }).join('');
     return `<div class="pg-venue pg-box">
       <b>${field?tr('第 1 回合','Leg 1'):tr('主客场','Venue')}</b>
       ${arrows('homeSide',tr('主客场','Venue'),button('homeSide',item,tr('选择主场','Select venue'),'pg-venue-value'),'pg-host')}
       <b>${tr('主场优势','Home advantage')}</b>${toggle('homeAdvantage',tr('主场优势','Home advantage'),c.homeAdvantage)}
      </div>`
   }
   function modeBar(){
     const arrow=d=>button('mode',`<svg viewBox="0 0 58 40" width="57" height="40"><path stroke="#060b13" stroke-width="2.1" fill="currentColor" d="M2 19L26 2V13C44 12 55 21 56 37Q47 26 26 27V38Z"/></svg>`,d<0?tr('上个赛制','Previous mode'):tr('下个赛制','Next mode'),'pg-turn',`data-dir="${d}"`);
     return `<div class="pg-mode" data-wheel="mode">${arrow(-1)}<strong id="pgTitle">${esc(modes[mode]())}</strong>${arrow(1)}</div>`
   }
   function ruleBar(){
     if(mode==='time'||mode==='race'){
       const timed=mode==='time',list=timed?TIMES:TARGETS,value=timed?c.seconds:c.target,at=list.indexOf(value);
       const marks=list.map((_,idx)=>`<i style="left:${idx*100/(list.length-1)}%" class="${idx<=at?'pg-past':''}"></i>`).join('');
       const slider=`<div class="pg-time"><span>${timed?'3"':'2'}</span><div class="pg-track" style="--stop:${at*100/(list.length-1)}%">${marks}
         <input id="pgRange" type="range" min="0" max="${list.length-1}" step="1" value="${at}" aria-label="${tr(timed?'时长':'目标进球数',timed?'Seconds':'Goals')}" aria-valuetext="${value}"></div><span>${timed?'600"':'99'}</span></div>`;
       return arrows('length',tr('比赛长度','Match length'),slider,'pg-slider')
     }
     if(mode==='legs'){
       const duration=arrows('length',tr('每回合时长','Duration per leg'),`<b>2×${c.seconds}"</b>`,'pg-legtime');
       if(!field)return `<div class="pg-legs pg-box">${duration}<span>${c.swapSides===false?tr('第二回合保持原有站位。','Keep the same ends.'):tr('第二回合换边，按总比分决胜。','Switch ends for the second leg.')}</span></div>`;
       const tab=i=>{
         const who=i===0?c.homeSide:3-c.homeSide;
         return button('field'+who,`<i></i><b>${fit(teamName(c,who-1),4)} ${tr('主场','home')}</b><span>${tr('第 '+(i+1)+' 回合','Leg '+(i+1))}</span>`,tr('设置主场','Home settings')+' '+who,'pg-tab',`aria-pressed="${field===who}"`)
       };
       return `<div class="pg-legs pg-box">${tab(0)}${duration}${tab(1)}</div>`
     }
     const tips={free:tr('不限时间和进球数，暂停后可结束本局游戏。','No time or goal limit. Pause to end the match.'),golden:tr('率先进球的一方直接获胜。','The first goal wins the match.'),penalty:tr('五轮点球后若战平，进入单轮决胜。','Best of five kicks, then sudden death.')};
     return `<div class="pg-rule">${tips[mode]}</div>`
   }
   function sizeLabel(value){
     return (tr(team?['小','中','大']:['小','标准','大'],['Small',team?'Medium':'Standard','Large']))[SIZES.indexOf(value)]+' '+Math.round(100*sizeOf(value,team))+'%'
   }
   function pitch(cfg){
     const index=cfg.obstacle;
     function row(id,title,txt,sub='',hint=''){
       const value=button(id,fit(txt,11)+(hint?`<small>${hint}</small>`:''),title,'pg-choice');
       return `<div class="pg-row" data-wheel="${id}"><b>${title}${sub?`<small>${sub}</small>`:''}</b>${arrows(id,title,value)}</div>`
     }
     return `<div class="pg-pitch pg-box">
      <div>${row('pitch',tr('球场大小','Pitch size'),sizeLabel(c.pitch))}
      ${field?row('stadium',tr('球场背景','Stadium'),tr(cfg.day?'日间':'夜间',cfg.day?'Day':'Night')+' '+(venues.indexOf(cfg.stadium)+1)):''}
      ${row('obstacle',tr('场地障碍','Obstacles'),tr(...obstacleNames[index]),index?index+' / 15':'',index===15?tr(mode==='penalty'?'踢出界算罚失':'踢出界重新开球',mode==='penalty'?'Out of play = miss':'Restart on ball out'):'')}</div>
      ${button('obstacle',mini(c,index),tr('切换场地障碍','Change obstacles'),'pg-mini','data-wheel="obstacle"')}
     </div>`
   }
   function goals(){
     const hint=tr('个人赛标准 = 100%　小 100%　·　中 125%　·　大 150%','1v1 standard = 100% · Small 100% · Medium 125% · Large 150%');
     return `<div class="pg-goals" ${team?`data-tip="${hint}"`:''}>${[0,1].map(i=>{
       const id=goalKey(i),name=teamName(c,i)+tr(' 球门',' goal');
       return `<div style="--side:${color(c,i)}" data-wheel="${id}"><b>${fit(name,5)}</b>${arrows(id,name,button(id,sizeLabel(c[id]),name))}</div>`
     }).join('')}</div>`
   }
   function render(){
     if(closed)return;
     const focus=document.activeElement,was=ui.contains(focus)&&focus.dataset.pg,dir=focus?.dataset?.dir;
     c.twoLegs=mode==='legs';c.mode=c.twoLegs?'time':mode;
     if(c.twoLegs&&(c.awayGoals||c.extraAwayGoals)&&!c.homeSide)c.homeSide=1;
     field=c.twoLegs&&c.homeSide?(field||c.homeSide):0;
     const cfg={...c};if(field){applyField(cfg,c.homeFields[field-1]);cfg.homeSide=field}
     const key=keyLayout(c);
     const keyName=fixed(c)?tr('场员双人键位','2P & GK'):tr((c.layout===0?'自动 · ':'')+(key===2?'双人':'四人')+(c.layout?'键位':''),(c.layout===0?'Auto · ':'')+key+'P'+(c.layout?' keys':''));
     ui.innerHTML=`<h2>${tr('单场比赛','Single game')}${team?' 2v2':''}</h2>
       ${team?`<div class="pg-keeper pg-box"><span>${tr('启用门将','Keepers')}</span>${toggle('keepers',tr('启用门将','Keepers'),c.keepers)}</div>`:''}
       ${sides()}${team?button('layout',keyName,tr('键位布局','Key layout'),'pg-layout','data-wheel="layout"'):''}
       ${button('keys',tr('更改键位','Edit keys'),tr('更改键位','Edit keys'),'pg-edit')}
       <div class="pg-center">${venue()}${modeBar()}${ruleBar()}${pitch(cfg)}${goals()}</div>
       <div class="pg-cta">${button('back',tr('主菜单','Menu'),tr('主菜单','Menu'),'','id="pgBack"')}
       ${button('start',tr('开始比赛','Start'),tr('开始比赛','Start'),'','id="kickoff"')}</div>`;
     if(was&&focus.matches(':focus-visible'))ui.querySelector('[data-pg="'+was+'"]'+(dir?'[data-dir="'+dir+'"]':''))?.focus({preventScroll:true});
     if(dirtyBg){
       if(A.pregame)A.pregame(canvas,cfg);
       else canvas.style.background='url("assets/menu/s'+(bgIndex(cfg)+1)+'.png") center/cover';
       dirtyBg=false
     }
   }
   function lengthStep(d){
     const race=mode==='race',list=race?TARGETS:TIMES,name=race?'target':'seconds';
     c[name]=list[clamp(list.indexOf(c[name])+d,0,list.length-1)]
   }
   function step(key,d=1){
     dirtyBg=!['length','layout','keys'].includes(key);
     const seat=Number(key.at(-1));
     if(key==='back'||key==='start'){leave(key==='start');return}
     if(key==='keys'){G.keys(render,keyLayout(c));return}
     if(key==='mode'){mode=cycle(MODES,mode,d);field=0}
     if(key==='length')lengthStep(d);
     if(key==='keepers'||key==='homeAdvantage')c[key]=!c[key];
     if(key==='homeSide'){c.homeSide=cycle(mode==='legs'&&(c.awayGoals||c.extraAwayGoals)?[1,2]:[1,0,2],c.homeSide,d);field=0}
     if(key==='goalLeft'||key==='goalRight'||key==='pitch')c[key]=cycle(SIZES,c[key],d);
     if(key==='obstacle'){
       if(field)c.homeFields[field-1][1]=wrap(c.homeFields[field-1][1]+d,16);
       else c.obstacle=wrap(c.obstacle+d,16)
     }
     if(key==='stadium'&&field)c.homeFields[field-1][0]=wrap(c.homeFields[field-1][0]+d,8);
     if(key.startsWith('field'))field=seat;
     if(key.startsWith('level'))levels[seat]=c.bots[seat]=wrap(c.bots[seat]-1+d,5)+1;
     if(key.startsWith('bot'))c.bots[seat]=c.bots[seat]?0:levels[seat];
     if(key.startsWith('role')){
       const value=wrap((c.bots[seat]?c.styles[seat]+1:0)+d,7);
       c.bots[seat]=value?levels[seat]:0;if(value)c.styles[seat]=value-1
     }
     if(key==='layout'){
       if(!team){G.keys(render,2);return}
       const humans=c.bots.filter(v=>!v).length;
       c.layout=cycle(humans<=2&&!c.keepers?[0,2,4]:[0,4],c.layout,d)
     }
     if(c.layout===2&&c.bots.filter(v=>!v).length>2)c.layout=0;
     render()
   }
   function leave(start){
     if(closed)return;
     closed=true;observer.disconnect();window.removeEventListener('keydown',keydown,true);
     host.remove();menu.inert=wasInert;document.body.classList.remove('preparing');
     c.goal=c.goalLeft;G.setConfig(c);
     if(start){
       if(c.twoLegs)series(c);
       else G.begin(c)
     }
   }
   function keydown(e){
     if($('#panel').open||e.metaKey||e.ctrlKey||e.altKey)return;
     const key=e.code;
     if(!['Enter','NumpadEnter','Escape','ArrowLeft','ArrowRight','PageUp','PageDown'].includes(key))return;
     e.stopImmediatePropagation();
     if(e.target.type==='range'&&key.startsWith('Arrow'))return;
     if(key==='Enter'&&e.target.matches('button:focus-visible')&&host.contains(e.target))return;
     e.preventDefault();
     if(key==='Escape'||key.includes('Enter')){if(!e.repeat)leave(key!=='Escape');return}
     const d=key==='ArrowLeft'||key==='PageDown'?-1:1;
     const picker=ui.querySelector('[data-wheel]:focus-within')||ui.querySelector('[data-wheel]:hover');
     if(picker&&key.startsWith('Arrow'))step(picker.dataset.wheel,d);
     else if(['time','legs','race'].includes(mode))step('length',key.startsWith('Page')?10*d:d)
   }
   window.addEventListener('keydown',keydown,true);
   ui.addEventListener('input',e=>{
     if(e.target.id!=='pgRange')return;
     const i=+e.target.value;
     if(mode==='race')c.target=TARGETS[i];else c.seconds=TIMES[i];
     e.target.setAttribute('aria-valuetext',mode==='race'?c.target:c.seconds);
     const track=e.target.parentElement;
     track.style.setProperty('--stop',i*100/+e.target.max+'%');
     track.querySelectorAll('i').forEach((el,j)=>el.classList.toggle('pg-past',j<=i));
     $('#pgTitle',ui).textContent=modes[mode]()
   });
   ui.addEventListener('click',e=>{
     const btn=e.target.closest('[data-pg]');if(!btn)return;
     step(btn.dataset.pg,Number(btn.dataset.dir)||1)
   });
   ui.addEventListener('wheel',e=>{
     const wheel=e.target.closest('[data-wheel]');
     if(wheel&&e.deltaY){e.preventDefault();step(wheel.dataset.wheel,e.deltaY<0?-1:1)}
   },{passive:false});
   ui.addEventListener('pointermove',e=>{
     const tip=e.pointerType==='mouse'&&e.target.closest('[data-tip]')?.dataset.tip;
     hint.hidden=!tip;if(tip)hint.textContent=tip
   });
   ui.addEventListener('pointerleave',()=>hint.hidden=true);
   render()
 };
 // Character images are taken from the actual match lineup, including the two keepers.
 G.portraits=m=>{
   const line=$('#content .scoreline');if(!line||line.querySelector('.pg-faces'))return;
   const count=m.c.count/2,w=m.s.winner;
   const label=m.c.mode==='penalty'?tr('点球大战','Penalties'):m.c.mode==='golden'?tr('金球决胜','Golden Ball'):tr('全场结束','Full time');
   const tag=document.createElement('i');tag.className='pg-whistle';tag.textContent=m.title||label;
   const score=line.querySelector('strong');
   score.textContent=m.s.score.join(' - ');
   score.prepend(tag);
   if(m.s.score[0]>=10||m.s.score[1]>=10)score.classList.add('pg-wide-score');
   line.dataset.winner=w;
   if(w===-1)$('#panelTitle').textContent=tr('双方战平','Draw');
   line.querySelectorAll(':scope > span').forEach((s,side)=>{
      const faces=document.createElement('i');faces.className='pg-faces';
      for(let j=0;j<count;j++){
        const p=D.players[m.c.players[side*count+j]];
        const head=document.createElement('img');head.alt='';
        head.src=(w<0?p.head:w===side?p.goal:p.lose)||p.head;
        head.onerror=()=>{head.onerror=null;head.src=p.head};
        faces.append(head)
      }
      s.prepend(faces)
   })
 };
 // Keep totals in original home-screen order, even when sides change for leg two.
 function series(base){
   const total=[0,0],away=[0,0],log=[];
   const first=base.homeSide,swap=base.swapSides!==false;
   const names=[0,1].map(i=>base.count===4?teamName(base,i):D.players[base.players[i]].zh);
   const phaseText=[tr('第 1 回合','Leg 1'),tr('第 2 回合','Leg 2'),tr('加时赛','Extra time'),tr('点球大战','Penalties')];
   const exit=()=>G.single();
   function play(leg){
     const c=G.copy(base),flipped=leg>0&&swap;
     const home=leg===0||!first?first:3-first;
     if(home)applyField(c,c.homeFields[home-1]);
     c.homeSide=flipped&&home?3-home:home;
     c.mode=leg===3?'penalty':'time';c.seed=G.seed();
     c.aggregate=flipped?[total[1],total[0]]:total.slice();
     if(leg===2)c.seconds=Math.max(1,Math.floor(base.seconds/3));
     if(flipped){
       c.keyOrder=keyIndices(c);c.swapped=true;
       for(const k of ['players','kits','bots','styles','keyOrder'])c[k]=c[k].slice(c.count/2).concat(c[k].slice(0,c.count/2));
       [c.goalLeft,c.goalRight]=[c.goalRight,c.goalLeft]
     }
     G.begin(c,{title:phaseText[leg],onExit:exit,exitText:tr('返回赛前设置','Match setup'),doneText:leg===0?tr('第二回合','Second leg'):tr('查看总比分','Aggregate'),onDone(m){
       const score=m.s.score.slice();if(flipped)score.reverse();
       log.push(score);
       if(leg<3){
         total[0]+=score[0];total[1]+=score[1];
         if(home)away[2-home]+=score[2-home]
       }
       if(leg===0)return play(1);
       const diff=leg===3?score[0]-score[1]:total[0]-total[1];
       if(diff!==0)return recap(diff>0?0:1,leg===3?tr('点球获胜','on penalties'):tr('获胜','wins'));
       if((leg===1?c.awayGoals:c.extraAwayGoals)&&away[0]!==away[1])return recap(away[0]>away[1]?0:1,tr('凭客场进球获胜','on away goals'));
       recap(-1,'',leg+1)
     }})
   }
   function recap(winner,why,next){
     const title=winner<0?tr('两回合战平','Aggregate draw'):names[winner]+' '+why;
     const rows=log.map((score,i)=>`<div class="line"><span>${phaseText[i]}</span><b>${score.join(' : ')}</b></div>`).join('');
     const scoreline=`<div class="scoreline"><span class="blue">${esc(names[0])}</span><strong>${total.join(' : ')}</strong><span class="orange">${esc(names[1])}</span></div>`;
     G.modal(title,scoreline+rows+`<div class="cols"><button class="soft" id="legBack">${tr('主菜单','Menu')}</button><button class="cta gold" id="legContinue">${winner<0?phaseText[next]:tr('再来一局','Replay')}</button></div>`);
     $('#legBack').onclick=()=>G.close();
     $('#legContinue').onclick=()=>{G.close();if(winner<0)play(next);else series(base)}
   }
   play(0)
 }
})(window.G);

