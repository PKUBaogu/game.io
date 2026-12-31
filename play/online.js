'use strict';
((G,Net)=>{
 const {$,$$,D,esc,icon,modal,toast}=G;
 const int=(v,n)=>Number.isInteger(v)&&v>=0&&v<n;
 const arr=(a,n,test)=>Array.isArray(a)&&a.length===n&&a.every(test);
 const nums=(o,fields)=>o&&fields.split(' ').every(k=>Number.isFinite(o[k])&&Math.abs(o[k])<1e9);
 const picks={players:D.players.length,kits:D.kits.length,bots:6,styles:6};
 const choices={mode:Object.keys(G.modes),seconds:[3,6,15,30,60,90,120,180,300,600],target:[1,2,3,5,7,9,10,11,15,21,25,30,40,50,99],pitch:[.8,1,1.25],goal:[.8,1,1.25],goalLeft:[.8,1,1.25],goalRight:[.8,1,1.25],stadium:[0,1,2,3,4],itemRate:[.5,.75,1,1.5,2,2.5],ball:[0,1,2]};
 // Only send match settings. Keys, audio and touch preferences belong to each device.
 function gameConfig(raw,n){
   if(!raw||raw.count!==n||!int(raw.seed,2**32))return;
   const c={count:n,seed:raw.seed,keepers:!!raw.keepers,day:!!raw.day};
   for(const [k,min,max] of [['ready',0,30],['goalWait',0,30],['speed',.5,2],['itemLimit',1,10],['obstacle',0,15],['homeSide',0,2],['trophy',0,2]]){
     if(!Number.isFinite(raw[k])||raw[k]<min||raw[k]>max||(['itemLimit','obstacle','homeSide','trophy'].includes(k)&&!Number.isInteger(raw[k])))return;
     c[k]=raw[k]
   }
   if(raw.items!=null&&(!Array.isArray(raw.items)||raw.items.length>BHItems.all.length||!raw.items.every(i=>int(i,BHItems.all.length))))return;
   c.items=raw.items||null;
   for(const k of ['trail','stoppage','keepItems','goalPopup','endPopup','shirtNames','homeAdvantage'])c[k]=!!raw[k];
   for(const [k,v] of Object.entries(choices)){
      if(!v.includes(raw[k]))return;c[k]=raw[k]
   }
   for(const [k,limit] of Object.entries(picks)){
      if(!arr(raw[k],n,id=>int(id,limit)))return;c[k]=raw[k].slice()
   }
   return c
 }
 function snapshot(s,n){
   if(!s||!['ready','play','goal','end'].includes(s.phase)||!nums(s,'timer time elapsed z last winner')||s.z<=0||s.z>4||
     !arr(s.score,2,k=>int(k,1e8))||!BHItems.check(s.items)||!nums(s.g,'l r y radius y2 radius2')||s.g.radius<=0||!nums(s.ball,'x y r a vx vy')||s.ball.r<=0||
     !arr(s.players,n,p=>nums(p,'x y vx vy k j fx fy hide r')&&p.r>0&&p.r<200)||
     !arr(s.stats,2,x=>nums(x,'shots headers jumps touches saves distance possession')))return false;
   const p=s.pk;
   return p===null||(nums(p,'remaining round')&&int(p.kicker,n)&&int(p.keeper,n)&&int(p.side,2)&&
     ['','goal','miss'].includes(p.result)&&arr(p.list,2,a=>Array.isArray(a)&&a.every(k=>k==='1'||k==='0')))
 }
 function events(a,n){
    return Array.isArray(a)?a.slice(-8).filter(e=>nums(e,'id t x y')&&(e.slot===-1||int(e.slot,n))&&
      (int(e.side,2)||(e.side===-1&&e.type!=='goal'&&e.type!=='miss'))&&['jump','kick','bar','header','save','goal','miss','start','end'].includes(e.type)):[]
 }
 G.connect=(invite='',warning='')=>{
   const n=G.config().count;
   modal('好友联机',`<div class="connect">
    <div class="line"><strong>创建房间</strong><div id="capacity"><button class="chip" data-size="2">1 对 1</button><button class="chip" data-size="4">2 对 2</button></div></div>
    <button id="host" class="cta mint">${icon('net')}创建房间</button>
    <div class="room-divider">或加入好友的房间</div>
    <form id="joinForm" class="row"><input id="code" type="text" inputmode="numeric" aria-label="六位房间码" autocomplete="off" placeholder="六位房间码" maxlength="6" value="${esc(invite)}"><button class="cta gold" id="join">加入</button></form>
    <p class="sub">好友也需打开 V8.0 网页版。请保持房主页面在前台。通过 PeerJS 建立 WebRTC 连接，仅向好友分享房间码。若网络限制直连，请尝试更换网络。</p>
    <label class="local-option"><input type="checkbox" id="onlyLocal">仅在同一浏览器的多个标签页中联机</label>
    </div>`);
   let size=n;
   function choose(v){size=v;for(const el of $$('[data-size]'))el.classList.toggle('active',+el.dataset.size===v)}
   for(const b of $$('[data-size]'))b.onclick=()=>choose(+b.dataset.size);
   choose(size);
   const code=$('#code');
   code.oninput=()=>code.value=code.value.replace(/\D/g,'');
   $('#host').onclick=()=>open(true,size,'',$('#onlyLocal').checked);
   $('#joinForm').onsubmit=e=>{e.preventDefault();if(!/^\d{6}$/.test(code.value)){toast('请输入 6 位数字房间码');code.focus();return}
     open(false,size,code.value,$('#onlyLocal').checked)};
   if(warning)toast(warning,6000)
 };
 function open(host,size,code,local){
   if(!Net)return toast('联机模块未载入，请刷新页面后重试');
   if(host&&size!==G.config().count)G.setCount(size);
   let c=gameConfig(G.config(),size),round=0,playing=false,alive=true,started=false;
   if(host&&!c)return toast('请在比赛设置中恢复默认后重试');
   let seats=[0,...Array(size-1).fill(-1)],ready=[true,false,false,false];
   let room,handshake;
   const exit=(message='')=>{
     if(!alive)return;
     alive=false;clearTimeout(handshake);room?.close();G.room=null;G.stop();
     if(message)G.connect(code,message)
   };
   const cancel=()=>exit();
   modal(host?'创建房间':'加入房间',`<div class="connecting"><div class="spinner"></div><p id="waitLine">正在连接…</p><button id="abort" class="soft">取消</button></div>`,cancel);
   $('#abort').onclick=cancel;
   try{room=G.room=Net[host?'host':'join']({size,code,local,onEvent:handle})}
   catch{exit('无法使用联机服务，请刷新后重试。')}
   function lobbyUpdate(force=false){
     if(!alive||playing)return;
     if(host)room.send({t:'lobby',c,seats,ready});
     if(force||$('#roomCode')&&$('#panel').open)lobby()
   }
   function readyToPlay(){return seats.some(id=>id>0)&&seats.every(id=>id<1||ready[id])}
   function change(id,q){
     const i=seats.indexOf(id);if(i<0||playing)return;
     if(q.t==='ready'&&id>0)ready[id]=!!q.v;
     else if(q.t==='seat'&&int(q.v,size)&&seats[q.v]===-1){
       seats[q.v]=id;seats[i]=-1;
       for(const k of ['players','kits'])[c[k][i],c[k][q.v]]=[c[k][q.v],c[k][i]];
       ready[id]=!id
     }else if(['players','kits'].includes(q.t)&&int(q.v,picks[q.t])){
       c[q.t][i]=q.v;ready[id]=!id
     }
     lobbyUpdate()
   }
   function act(t,v){
     if(!alive||playing)return;
     if(host)change(0,{t,v});else room.send({t,v})
   }
   function lobby(){
     if(!alive||playing)return;
     const idx=seats.indexOf(room.id),isLocal=room.transport==='local';
     const side=i=>i<size/2?'蓝':'橙';
     const rows=seats.map((id,i)=>{
       const p=D.players[c.players[i]],k=D.kits[c.kits[i]];
       const who=id<0?'空位':id===0?'房主':ready[id]?'已准备':'未准备';
       const tag=size===4&&c.keepers&&i%2?'门将':side(i)+'队';
       return `<div class="room-slot ${i<size/2?'blue':'orange'} ${idx===i?'mine':''}">
        <b>P${i+1}<small>${tag}</small></b>
        <img alt="" src="${esc(p.head)}"><div><b>${esc(p.zh)}${idx===i?' · 我':''}</b><small>${esc(k.zh)}</small></div>
        ${id<0?`<button class="small" data-seat="${i}">换至此位</button>`:`<span class="${ready[id]?'mint-text':'sun-text'}">${who}</span>`}
        </div>`
     }).join('');
     const rule=G.modes[c.mode]+(c.mode==='time'?' · '+c.seconds+' 秒':c.mode==='race'?' · '+c.target+' 球':'');
     modal(`${size===2?'1 对 1':'2 对 2'} · 好友房间`,`<div class="lobby">
       <div class="line">
        <div><small>${isLocal?'同浏览器房间码':'房间码'}</small><b id="roomCode">${room.code}</b></div>
        <button id="invite" class="soft">${icon('copy')}复制邀请链接</button>
       </div>
       ${isLocal?'<strong class="sun-text">仅同一浏览器的其他标签页可加入，无法跨设备。</strong>':''}
       <div class="line"><b>${rule}</b>${host?'<button class="small" id="rules">比赛设置</button>':'<small>由房主设置</small>'}</div>
       <div class="room-list">${rows}</div>
       <div class="room-edit"><button class="soft" id="playerPick">换球员</button><button class="soft" id="kitPick">换球衣</button><button class="soft" id="roomKeys">键位</button></div>
       <small>${seats.includes(-1)?'空位由电脑补齐，至少两位玩家才能开赛。':'所有人均已入场。'}每人使用本机 P1 键位。</small>
       <div class="row"><button id="quitLobby" class="soft danger">${host?'解散':'退出'}</button>
       ${host?`<button id="launch" class="cta gold" ${readyToPlay()?'':'disabled'}>${readyToPlay()?'开始比赛':seats.some(id=>id>0)?'等待准备':'等待好友加入'}</button>`:`<button class="cta ${ready[room.id]?'ghost':'mint'}" id="ready">${ready[room.id]?'取消准备':'准备就绪'}</button>`}
       </div></div>`,confirmLeave);
     $('#quitLobby').onclick=confirmLeave;
     $('#invite').onclick=async()=>{
       try{const url=new URL(location.href);url.hash='room='+room.code;
          await navigator.clipboard.writeText(url.href);toast('邀请链接已复制')}
       catch{toast('请把房间码 '+room.code+' 发给好友')}
     };
     for(const b of $$('[data-seat]'))b.onclick=()=>act('seat',+b.dataset.seat);
     const pick=k=>G.pick(k,c[k][idx],id=>{act(k,id);lobby()},lobby);
     $('#playerPick').onclick=()=>pick('players');$('#kitPick').onclick=()=>pick('kits');
     $('#roomKeys').onclick=()=>G.keys(lobby,2);
     if(host){
       $('#rules').onclick=()=>G.settings(lobby,G.copy(c),v=>{
         const next=gameConfig(v,size);
         if(next){for(const k of Object.keys(choices).concat('day','keepers','speed'))c[k]=next[k];ready.fill(false,1)}
         lobbyUpdate(true)
       });
       $('#launch').onclick=start
     }else $('#ready').onclick=()=>act('ready',!ready[room.id]);
     G.A.preload(c)
   }
   function confirmLeave(){
     modal(host?'解散房间？':'退出房间？',`<p class="sub">${host?'其他玩家也会离开房间。':'之后可用房间码重新加入。'}</p><div class="cols"><button class="soft" id="stayRoom">返回房间</button><button class="soft danger" id="bye">确认${host?'解散':'退出'}</button></div>`,lobby);
     $('#stayRoom').onclick=lobby;$('#bye').onclick=cancel
   }
   function returnRoom(){
     if(!host)return exit();
     playing=false;G.stop();ready.fill(false,1);lobbyUpdate(true)
   }
   function start(){
     if(!host||!alive)return;
     if(!readyToPlay())return returnRoom();
     round++;playing=true;
     const cfg=G.copy(c);cfg.seed=G.seed();cfg.bots=seats.map((id,i)=>id<0?c.bots[i]||4:0);
     const m=G.begin(cfg,{network:network()});
     room.send({t:'start',c:cfg,seats,round,s:m.s})
   }
   function network(){
     let lastMask=-1,lastAt=0,frameAt=0;
     return {slot:seats.indexOf(room.id),guest:!host,remote:Array(size).fill(0),returnRoom,leave:cancel,start,
       input(mask,force){
         const now=performance.now();
         if(!alive||!playing||(!force&&mask===lastMask&&now-lastAt<130))return;
         lastMask=mask;lastAt=now;room.send({t:'input',round,mask})
       },
       broadcast(m,force){
         const now=performance.now();
         if(!alive||!playing||(!force&&now-frameAt<32))return;
         frameAt=now;
         room.send({t:'frame',round,s:m.s,events:m.engine.events.slice(-8),paused:m.paused},undefined,!force&&m.s.phase!=='end')
       }
     }
   }
   function fromHost(q){
     if(q.t==='busy')return exit('这间房正在比赛，请等本局结束再加入。');
     if(q.t==='lobby'||q.t==='start'){
       const cfg=gameConfig(q.c,size);
       if(!cfg||!arr(q.seats,size,x=>x===-1||int(x,size))||!q.seats.includes(room.id)||!q.seats.includes(0)||
          new Set(q.seats.filter(x=>x>=0)).size!==q.seats.filter(x=>x>=0).length)return;
       if(q.t==='lobby'){
         if(!arr(q.ready,4,x=>typeof x==='boolean'))return;
         const show=!started||playing;
         if(playing)G.stop();
         clearTimeout(handshake);started=true;playing=false;c=cfg;seats=q.seats;ready=q.ready;lobbyUpdate(show)
       }else if(int(q.round,1e9)&&q.round>round&&snapshot(q.s,size)){
         seats=q.seats;round=q.round;playing=true;
         G.begin(cfg,{network:network(),initial:q.s})
       }
     }else if(playing&&q.round===round&&G.match){
       if(q.t==='frame'&&snapshot(q.s,size))G.receive(q.s,events(q.events,size),!!q.paused);
       if(q.t==='cpu'&&int(q.slot,size)&&q.slot!==G.match.slot)cpu(q.slot)
     }
   }
   function cpu(i){
     const m=G.match;if(!m)return;
     m.c.bots[i]=4;if(m.engine)m.engine.bots[i]=4;
     m.network.remote[i]=0;m.pending[i]=0;G.updateHints(m);toast('P'+(i+1)+' 已离开，电脑接管')
   }
   function handle(e){
     if(!alive)return;
     if(e.type==='status'){
       if(!started&&$('#waitLine'))$('#waitLine').textContent=e.message;else toast(e.message);
     }else if(e.type==='close'||e.type==='error')exit(e.message||'房间已关闭');
     else if(e.type==='ready'){started=true;lobbyUpdate(true)}
     else if(e.type==='connected'){
       size=room.size;
       handshake=setTimeout(()=>{if(!started)exit('房间信息未同步，请重新加入')},9000)
     }else if(e.type==='join'&&host){
       if(playing)return room.send({t:'busy'},e.id);
       const i=(size===2?[1,0]:[2,1,3,0]).find(j=>seats[j]===-1);
       if(i===undefined)return;
       seats[i]=e.id;ready[e.id]=false;lobbyUpdate()
     }else if(e.type==='leave'&&host){
       const i=seats.indexOf(e.id);if(i<0)return;
       seats[i]=-1;ready[e.id]=false;
       if(playing){cpu(i);room.send({t:'cpu',round,slot:i})}else lobbyUpdate()
     }else if(e.type==='data'&&e.data&&typeof e.data==='object'){
       const q=e.data;
       if(!host)return fromHost(q);
       const i=seats.indexOf(e.id);if(i<0)return;
       if(!playing){if(['ready','players','kits','seat'].includes(q.t))change(e.id,q);return}
       const m=G.match;
       if(q.t==='input'&&q.round===round&&int(q.mask,16)&&m&&!m.ended){
         m.network.remote[i]=q.mask;
         if(!m.paused)m.pending[i]|=q.mask
       }
     }
   }
 }
 const invite=/^#room=(\d{6})$/.exec(location.hash);
 if(invite)G.connect(invite[1]);
 window.addEventListener('pagehide',()=>{if(G.room){G.room.close();G.room=null;G.stop()}})
})(window.G,window.BHNet);

