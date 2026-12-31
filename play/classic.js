'use strict';
((G)=>{
 const {$,$$,D,esc,storage,A}=G,desk=$('#desk'),people=$('#people');
 const zh=(a,b)=>G.lang==='en'?b:a, cycles=[3,0,1,2],names=['世界冠军杯','欧洲冠军杯','英超冠军杯'];
 let version=0,hoverTimer,closeTimer,held=false;
 const wrap=(x,n)=>(x%n+n)%n;
 const pic=(p)=>esc(zh(p.zh,p.name));
 const theme=i=>i?'#ff9e53':'#56c2ff';
 function accentOf(hex){
   const rgb=hex.slice(1).match(/../g).map(a=>parseInt(a,16));
   const brightness=([r,g,b])=>r*.25+g*.64+b*.11;
   const light=brightness(rgb);
   if(light>=164)return hex;
   const gain=Math.min(164/Math.max(1,light),255/Math.max(1,...rgb));
   const bright=rgb.map(x=>Math.round(x*gain)),v=brightness(bright);
   const k=Math.max(0,(164-v)/(255-v));
   return 'rgb('+bright.map((x,i)=>Math.round(x+( [249,252,255][i]-x)*k)).join(',')+')'
 }
 const cpu=['Sweep','Aerial','Counter','Press','Striker','Random'];
 const levels=['Player','Very weak','Weak','Medium','Strong','Very strong'];
 const arrow=(k,d,label)=>`<button data-step="${d}" data-what="${k}" aria-label="${(d<0?'上一个':'下一个')+label}" class="move ${d<0?'prev':'next'}"></button>`;
 const action=(k,label,html)=>`<button data-act="${k}" aria-label="${label}">${html}</button>`;
 function sceneNumber(c){return 2*Math.max(0,cycles.indexOf(c.stadium))+(c.day?1:2)}
 G.sceneNumber=sceneNumber;
 function backdrop(n){return 'url("assets/menu/s'+n+'.png")'}
 G.backdrop=backdrop;
 function setScene(n){G.setConfig({stadium:cycles[(n-1)>>1],day:n%2===1})}
 function resize(){
   const mobile=innerWidth<730&&innerHeight>innerWidth;
   $('#menu').classList.toggle('tall',mobile);
   if(G.refit&&!G.match)requestAnimationFrame(G.refit);
   desk.style.setProperty('--scale',Math.min(innerWidth/1050,innerHeight/750));
   if(mobile){
     const k=Math.min(innerWidth/390,innerHeight/753);
     const h=Math.max(753,Math.min(990,innerHeight/k));
     desk.style.setProperty('--portrait',k);desk.style.setProperty('--h',h+'px');desk.style.setProperty('--extra',(h-753)+'px')
   }
 }
 addEventListener('resize',resize);resize();
 function trophy(d){
   const c=G.config();c.trophy=wrap(c.trophy+d,3);G.setConfig(c)
 }
 function shift(i,what,d){
   const c=G.config();
   if(what==='bots'){
      const a=wrap((c.bots[i]?c.styles[i]+1:0)+d,7);
      c.bots[i]=a?(c.bots[i]||5):0;if(a)c.styles[i]=a-1
   }else if(what==='difficulty')c.bots[i]=1+wrap(c.bots[i]-1+d,5);
   else c[what][i]=wrap(c[what][i]+d,D[what].length);
   G.setConfig(c)
 }
 function select(i,kind,id){
   const c=G.config();if(!D[kind]?.[id]||i>=c.count)return;
   c[kind][i]=id;G.setConfig(c)
 }
 function lineup(c){
   const squad=c.count===4;
   const positions=squad?(c.keepers?[295,110,755,940]:[110,295,755,940]):[205,845];
   let html=squad?`<div class="teamBar" style="--cx:202;--team:#56c2ff">${zh('蓝队','Blue')}</div><div class="teamBar" style="--cx:848;--team:#ff9e53">${zh('橙队','Orange')}</div>`:'';
   for(let i=0;i<c.count;i++){
      const p=D.players[c.players[i]],kit=D.kits[c.kits[i]],bot=c.bots[i],keeper=squad&&c.keepers&&i%2;
      const identity=c.shirtNames?kit:p,col=identity.color||identity.colors?.[0]||'#6ccaff';
      const accent=squad?theme(i>=2):accentOf(col);
      const who=bot?`<b>${zh('电脑','CPU')}</b> ${zh(G.styles[c.styles[i]],cpu[c.styles[i]])}`:squad?zh('玩家','Player'):zh(['玩家一','玩家二'][i],'Player '+(i+1));
      const role=`<div class="ribbon">${arrow('bots',-1,'操作方式')}${action('bot','P'+(i+1)+' 更换控制方式',who)}${arrow('bots',1,'操作方式')}</div>`;
      const lev=bot?`<div class="strength">${arrow('difficulty',-1,'强度')}<span>${zh(squad?'强度':'电脑强度',squad?'':'Level')}</span><b>${zh(G.levels[bot],levels[bot])}</b>${arrow('difficulty',1,'强度')}</div>`:'';
      html+=`<div class="slot" data-slot="${i}" style="--cx:${positions[i]};--col:${col};--team:${accent};order:${positions[i]}">
       ${squad?`<b class="num">P${i+1}</b>`:''}
       ${role}${lev}
       <div class="portrait"><canvas width="220" height="237"></canvas>
       <div class="headSel">${arrow('players',-1,'球员')}${action('players','选择球员 '+pic(p),'')}${arrow('players',1,'球员')}</div>
       <div class="kitSel">${arrow('kits',-1,'球衣')}${action('kits','选择球衣 '+pic(kit),'')}${arrow('kits',1,'球衣')}</div>
       ${keeper?`<b class="gk">${zh('门将','GK')}</b>`:''}</div>
       <div class="nameplate">${action(c.shirtNames?'kits':'players','选择'+pic(identity),pic(identity))}${action(c.shirtNames?'players':'kits','更换'+pic(c.shirtNames?p:kit),pic(c.shirtNames?p:kit))}</div>
      </div>`
   }
   people.innerHTML=html;
   const rev=++version;
   const repaint=()=>{
      if(rev!==version)return;
      for(const el of $$('.slot',people)){
        const cv=$('canvas',el),ctx=cv.getContext('2d'),i=+el.dataset.slot;ctx.clearRect(0,0,220,237);
        if(A.lineup)A.lineup(ctx,c,i,110,squad?222:225,squad?1.32:1.5);
        else A.preview(cv,c,i)
      }
   };
   function fit(){
     if(rev!==version)return;
     for(const b of $$('.nameplate button,.ribbon button[data-act]',people)){
        b.style.fontSize='';let f=parseFloat(getComputedStyle(b).fontSize);
        while(b.scrollWidth>b.clientWidth+1&&f>10){b.style.fontSize=(--f)+'px'}
     }
   }
   repaint();A.preload(c).then(repaint);document.fonts.ready.then(fit);
   G.refit=fit;
 }
 G.menu=c=>{
    const n=sceneNumber(c);
    document.documentElement.lang=zh('zh-CN','en');
    document.documentElement.style.setProperty('--classic',c.font==='ZQ'?'ZQ,BH,sans-serif':'BH,system-ui,sans-serif');
    desk.classList.toggle('multi',c.count===4);desk.classList.toggle('english',G.lang==='en');
    if(desk.dataset.scene!==String(n)){
       desk.dataset.scene=n;desk.style.backgroundImage=backdrop(n);
       $('#menu').style.setProperty('--backdrop',backdrop(n))
    }
    $('#scenes').innerHTML=Array.from({length:8},(_,i)=>`<button data-scene="${i+1}" title="${zh('球场 ','Stadium ')}${i+1}" aria-pressed="${i+1===n}"></button>`).join('');
    $('#prizeIcon').src='assets/menu/cup'+c.trophy+'.png';$('#prizeIcon').alt=names[c.trophy];
    $('#teams img').src='assets/menu/'+(c.count===2?'two':'four')+'.png';
    for(const [sel,cn,en] of [['#credit','苞谷作品','A DJ YuQirui Product'],['#logo','大头足球','Big Head Football'],['#start','单场比赛','Single game'],['#tournament','锦标赛','Tournament'],['#online','在线对战','Online game'],['#customs','自定义球员','Customs'],['#setup','设置','Settings'],['#language span','切换语言','Language'],['#theme span','白天 / 夜晚','Day / Night'],['#teams span',c.count+'人游戏',c.count===4?'2 vs 2':'1 vs 1'],['.return span','退出','Exit'],['#guide span','帮助','Help']])$(sel).textContent=zh(cn,en);
    lineup(c)
 };
 function hideFast(){
    clearTimeout(hoverTimer);clearTimeout(closeTimer);$('#fastPick')?.remove()
 }
 G.hideFast=hideFast;
 function quick(slot,kind){
    hideFast();if(G.match||$('#panel').open||$('#pregame')||$('#optionsPanel'))return;
    const c=G.config(),face=kind==='players',index=c[kind][slot],pool=D[kind];
    const tabs=face?['自定义球员','世界球星']:['国家队','俱乐部','自定义球衣'];
    const group=p=>face?+(p.id>=19):p.category==='nation'?0:p.category==='club'?1:2;
    let tab=group(pool[index]),page=Math.floor(pool.filter(p=>group(p)===tab).findIndex(p=>p.id===index)/12);
    const box=document.createElement('div');box.id='fastPick';
    const center=+$('.slot[data-slot="'+slot+'"]').style.getPropertyValue('--cx');
    box.style.left=(center>525?center-456:center+48)+'px';
    desk.append(box);
    function render(){
       const list=pool.filter(p=>group(p)===tab),total=Math.max(1,Math.ceil(list.length/12));
       page=wrap(page,total);
       box.innerHTML=`<div class="ftabs">${tabs.map((n,j)=>`<button data-f="${j}" class="${j===tab?'current':''}">${n}</button>`).join('')}</div><div class="fgrid">${list.slice(page*12,page*12+12).map(p=>`<button data-id="${p.id}" class="${p.id===index?'current':''}" title="${pic(p)}"><img alt="" src="${face?p.head:p.shirt}">${pic(p)}</button>`).join('')}</div>
       <div class="fpager"><button data-turn="-1">‹</button>${page+1} / ${total}<button data-turn="1">›</button></div>`
    }
    render();
    box.onpointerenter=()=>clearTimeout(closeTimer);
    box.onpointerleave=()=>{closeTimer=setTimeout(hideFast,130)};
    box.onwheel=e=>{e.preventDefault();page+=Math.sign(e.deltaY);render()};
    box.onclick=e=>{
       const b=e.target.closest('button');if(!b)return;
       if(b.dataset.id){hideFast();select(slot,kind,+b.dataset.id)}
       else if(b.dataset.f){tab=+b.dataset.f;page=0;render()}
       else{page+=+b.dataset.turn;render()}
    }
 }
 people.onpointerover=e=>{
   const b=e.target.closest('.portrait [data-act]');
   if(!b||e.pointerType!=='mouse'||$('#menu').classList.contains('tall')||held)return;
   clearTimeout(hoverTimer);hoverTimer=setTimeout(()=>quick(+b.closest('.slot').dataset.slot,b.dataset.act),360)
 };
 people.onpointerout=e=>{clearTimeout(hoverTimer);if($('#fastPick'))closeTimer=setTimeout(hideFast,260)};
 people.onclick=e=>{
    const b=e.target.closest('button');if(!b)return;
    hideFast();held=true;setTimeout(()=>held=false,300);
    const i=+b.closest('.slot').dataset.slot,k=b.dataset.act;
    if(b.dataset.step)shift(i,b.dataset.what,+b.dataset.step);
    else if(k==='bot')G.controllers(i);
    else if(k)G.pick(k,G.config()[k][i],v=>select(i,k,v))
 };
 $('#teams').onclick=()=>G.setCount(G.config().count===2?4:2);
 $('#language').onclick=()=>{G.lang=zh('en','zh');storage.set('lang',G.lang);G.hero()};
 $('#theme').onclick=()=>setScene(sceneNumber(G.config())%8+1);
 $('#scenes').onclick=e=>{if(e.target.dataset.scene)setScene(+e.target.dataset.scene)};
 for(const b of $$('[data-cup]'))b.onclick=()=>trophy(+b.dataset.cup);
 document.addEventListener('keydown',e=>{
   if(G.match||$('#panel').open||$('#pregame')||$('#optionsPanel')||e.repeat||e.ctrlKey||e.metaKey||e.altKey)return;
   if(e.code==='Escape')hideFast();
   if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();hideFast();trophy(e.code==='ArrowLeft'?-1:1)}
 });
 function closet(){
    let slot=0,kind='players',tab=0;
    G.modal(zh('自定义球员','Customs'),`<div class="line" id="who"></div><div id="dress" class="chips"></div><div id="rack"></div><div class="line"><button class="soft" id="switchDress">球衣</button><button id="returnMenu" class="soft mint-text">主菜单</button></div>`,null,true);
    function render(){
      const c=G.config(),head=kind==='players';
      $('#who').innerHTML=c.players.map((p,i)=>`<button class="chip ${i===slot?'active':''}" data-person="${i}">P${i+1} ${pic(D.players[p])}</button>`).join('');
      $('#dress').innerHTML=(head?['自定义球员','世界球星']:['国家队','俱乐部','自定义球衣']).map((n,i)=>`<button class="chip ${i===tab?'active':''}" data-rack="${i}">${n}</button>`).join('');
      $('#rack').innerHTML=D[kind].filter(p=>head?+(p.id>=19)===tab:(p.category==='nation'?0:p.category==='club'?1:2)===tab).map(p=>`<button class="pick ${c[kind][slot]===p.id?'active':''}" data-piece="${p.id}"><img loading="lazy" src="${head?p.head:p.shirt}" alt=""><span>${pic(p)}</span></button>`).join('');
      $('#switchDress').textContent=head?'更换球衣':'自定义球员'
    }
    $('#content').onclick=e=>{
       const b=e.target.closest('button');if(!b)return;
       if(b.id==='returnMenu')return G.close();
       if(b.id==='switchDress'){kind=kind==='players'?'kits':'players';tab=0}
       else if(b.dataset.person)slot=+b.dataset.person;
       else if(b.dataset.rack)tab=+b.dataset.rack;
       else if(b.dataset.piece)select(slot,kind,+b.dataset.piece);
       render()
    };render()
 }
 $('#customs').onclick=closet;
 G.hero()
})(window.G);

