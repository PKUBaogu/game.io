'use strict';
((G)=>{
 const {$,$$,copy,esc}=G;
 const freq=[.5,.75,1,1.5,2,2.5],caption=['极低','低','中','高','极高','最高'];
 const keyOk=/^(Key[A-Z]|Digit\d|Numpad\d|Arrow(Up|Down|Left|Right)|Space|Semicolon|Quote|Period|Comma|Slash|BracketLeft|BracketRight|Minus|Equal|Backquote|Backslash|ShiftLeft)$/;
 G.options=()=>{
   if($('#optionsPanel'))return;
   G.hideFast();
   const c=G.config(),root=document.createElement('section');root.id='optionsPanel';root.setAttribute('aria-label','游戏设置');
   document.body.append(root);
   let tab=0,selected=null,keys={2:copy(G.getKeys(2)),4:copy(G.getKeys(4))};
   const all=BHItems.all.map(v=>v.id);
   const btn=(id,t,active='')=>`<button id="${id}" class="${active}">${t}</button>`;
   const toggle=(k,t)=>`<label class="ocontrol"><span>${t}</span><button data-toggle="${k}" aria-pressed="${!!c[k]}">${c[k]?'是':'否'}</button></label>`;
   const num=(k,label,min,max,step,v=c[k])=>`<label class="ocontrol"><span>${label}</span><input type="number" min="${min}" max="${max}" step="${step}" data-number="${k}" value="${v}"></label>`;
   const choose=(k,label,items)=>`<div class="ocontrol"><span>${label}</span><div class="opair">${items.map(([v,t])=>`<button data-key="${k}" data-v='${JSON.stringify(v)}' aria-pressed="${c[k]===v}">${t}</button>`).join('')}</div></div>`;
   function range(k,title,min,max,v,output){
     return `<label class="ocontrol"><span>${title}</span><div class="oslider"><b>${output}</b><input type="range" min="${min}" max="${max}" step="1" value="${v}" data-range="${k}"></div></label>`
   }
   function keyGrid(){
     const four=c.count===4,fixed=four&&c.keepers,mixed=fixed&&c.layout!==4;
     let order=mixed?[[2,0],[0,0],[2,1],[4,3]]:keys[c.count].map((_,i)=>[c.count,i]);
     const rows=order.map(([n,r],i)=>{
       const keeper=fixed&&i%2,actions=n?keys[n][r]:['KeyF','KeyH','KeyT','KeyG'];
       return `<b class="${i<c.count/2?'okBlue':'okOrange'}">P${i+1}${fixed?keeper?' 门将':' 主力':''}</b>${[2,0,1,3].map(j=>keeper&&j<2?'<span>−</span>':`<button data-bind="${n}.${r}.${j}" ${n?'':'disabled'}>${esc(G.keyName(actions[j]))}</button>`).join('')}`
     }).join('');
     return `<div class="okeys"><div class="okgrid"><strong>${four?'四人':'双人'}键位</strong><span>跳跃</span><span>左移</span><span>右移</span><span>射门</span>${rows}</div>
      <p>${mixed?'固定门将只跳跃和射门，P2 固定使用 T / G。':'点击键位后按下新键，冲突时自动交换。N 表示数字小键盘。'}</p></div>`
   }
   function regular(){
     return `<div class="oset okeysBox">${keyGrid()}<div class="okright">
       ${c.count===4?toggle('keepers','固定门将')+`<label class="ocontrol"><span>主力用双人键位</span><button id="pairKeys" aria-pressed="${c.layout!==4}">${c.layout===4?'否':'是'}</button></label>`:''}
       ${choose('shirtNames','名称显示',[[false,'人物名字'],[true,'球衣名字']])}${btn('keyReset','恢复键位','ice')}
      </div></div>
      <div class="oset olegs"><h3>主客场比赛</h3><div class="olegsgrid">${toggle('swapSides','主客场次回合换边')}${toggle('awayGoals','客场进球优先')}<small>换边后键位跟随球员</small>${toggle('extraAwayGoals','加时赛客场进球优先')}</div></div>
      <div class="otwin"><div class="oset oitems">
        <div class="ocontrol"><h3>道具</h3>${btn('itemPick','启用 / 禁用道具')}</div>
        ${range('itemRate','道具频率',0,5,freq.indexOf(c.itemRate),caption[freq.indexOf(c.itemRate)]+'　'+c.itemRate+'×')}
        ${range('itemLimit','可拾取上限',1,10,c.itemLimit,c.itemLimit)}
        ${toggle('keepItems','进球后保留未拾取道具')}
      </div><div class="oset odisplay"><h3>显示与操作</h3>
       <div class="ocontrol"><span>全屏显示</span>${btn('ofull',document.fullscreenElement?'退出全屏':'进入全屏')}</div>
       ${toggle('showPad','始终显示触屏按键')}${toggle('leavePause','鼠标移出球场时暂停')}
      </div></div>`
   }
   function advanced(){
     return `<div class="otwin oadvanced"><div class="oset">
      <h3>比赛设置</h3>${num('ready','开球倒计时（秒）',0,30,1)}${num('goalWait','进球停留（秒）',0,30,.1)}
      ${toggle('halftime','中场休息')}${toggle('stoppage','进球时暂停计时')}
      ${num('speed','游戏速度（默认 24）',12,48,1,Math.round(c.speed*24))}${num('fps','帧率上限',20,240,1)}
     </div><div class="oset">
      <h3>动画</h3>${choose('goalPopup','进球动画',[[false,'横幅'],[true,'弹窗']])}${choose('endPopup','结束动画',[[false,'横幅'],[true,'弹窗']])}
      ${toggle('goalReplay','本机进球回放')}${toggle('trail','足球轨迹')}
      <h3>声音</h3>${toggle('sound','比赛音效')}
     </div></div><div class="oset ofont"><h3>字体</h3><div>
      <button data-key="font" data-v='"BH"' aria-pressed="${c.font!=='ZQ'}">Maple Mono NF CN<br>大头足球　V8.0</button>
      <button data-key="font" data-v='"ZQ"' aria-pressed="${c.font==='ZQ'}">站酷庆科黄油体<br>大头足球　V8.0</button>
     </div><small>键位、道具和显示偏好只保存在当前浏览器中。</small></div>`
   }
   function items(){
     const pool=c.items||all;
     return `<div class="oset opicks"><div class="line">${btn('enable','全部启用')}<strong>已启用 ${pool.length} / ${all.length}</strong>${btn('disable','全部禁用')}</div>
      <div class="opickgrid">${BHItems.all.map(a=>`<button data-pick="${a.id}" aria-pressed="${pool.includes(a.id)}"><img alt="" src="${a.url}"><span>${a.label}${a.neg==null?'':a.neg?' −':' +'}</span></button>`).join('')}</div>
      <small>足球碰到道具后触发。绿色有利于最后触球方，红色有利于对手。</small></div>`
   }
   function size(){
     root.style.setProperty('--k',Math.min(innerWidth/1050,innerHeight/750))
   }
   function draw(){
      selected=null;
      root.innerHTML=`<div id="oboard" style="background-image:${G.backdrop(G.sceneNumber(c)).replaceAll('"',"'")}">
       <div class="obar">${btn('defaultAll','↶　全部默认')}<h2>${['设置','高级设置','道具'][tab]}</h2>${btn('advanced',tab?'返回设置':'高级设置')}</div>
       ${[regular,advanced,items][tab]()}
       <div class="oapply">${btn('applyOptions',tab===2?'返回设置':'应用','yellowBtn')}</div>
      </div>`
   }
   function finish(save){
      if(save){
        for(const n of [2,4])G.bindings[n]=keys[n];
        G.storage.set('keys',G.bindings);
        G.setConfig(c);G.A.sound(c.sound)
      }
      document.removeEventListener('keydown',key,true);window.removeEventListener('resize',size);root.remove();$('#menu').inert=false;
   }
   function key(e){
      if(selected!==null){
        e.stopImmediatePropagation();e.preventDefault();
        if(e.code==='Escape'){draw();return}
        if(!keyOk.test(e.code))return;
        const [n,r,j]=selected;
        if(n===2&&c.keepers&&c.count===4&&['KeyG','KeyT','Numpad5','Numpad8'].includes(e.code)){G.toast('此键已分配给门将');return}
        const old=keys[n][r][j];
        for(const row of keys[n]){const x=row.indexOf(e.code);if(x>=0)row[x]=old}
        keys[n][r][j]=e.code;draw()
      }else if(e.code==='Escape'){e.preventDefault();if(tab){tab=0;draw()}else finish(false)}
   }
   root.oninput=e=>{
      const el=e.target,k=el.dataset.range;
      if(!k)return;
      const v=+el.value;c[k]=k==='itemRate'?freq[v]:v;el.previousElementSibling.textContent=k==='itemRate'?caption[v]+'　'+c[k]+'×':v
   };
   root.onchange=e=>{
      const el=e.target,k=el.dataset.number;if(!k)return;
      const v=Math.max(+el.min,Math.min(+el.max,+el.value||0));el.value=v;c[k]=k==='speed'?v/24:v
   };
   root.onclick=async e=>{
      const b=e.target.closest('button');if(!b)return;
      const {toggle,bind,key,pick}=b.dataset;
      if(toggle){c[toggle]=!c[toggle];if(toggle==='keepers')c.layout=0}
      else if(bind){
         if(selected)draw();selected=bind.split('.').map(Number);
         const el=$('[data-bind="'+bind+'"]',root);el.textContent='按键…';el.classList.add('pending');return
      }else if(key)c[key]=JSON.parse(b.dataset.v);
      else if(pick){
         const a=c.items||all;c.items=a.includes(+pick)?a.filter(n=>n!==+pick):a.concat(+pick)
      }else switch(b.id){
        case 'pairKeys':c.layout=c.layout===4?0:4;break;
        case 'ofull':await G.fullscreen();break;
        case 'advanced':tab=tab?0:1;break;
        case 'itemPick':tab=2;break;
        case 'enable':c.items=null;break;
        case 'disable':c.items=[];break;
        case 'defaultAll':Object.assign(c,copy(G.defaults));c.homeFields=null;keys={2:copy(G.init2),4:copy(G.init4)};break;
        case 'keyReset':keys={2:copy(G.init2),4:copy(G.init4)};break;
        case 'applyOptions':if(tab===2){tab=0;break}return finish(true)
      }
      draw()
   };
   $('#menu').inert=true;document.addEventListener('keydown',key,true);window.addEventListener('resize',size);
   size();draw()
 }
})(window.G);

