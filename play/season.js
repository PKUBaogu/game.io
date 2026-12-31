/* V8.0 browser tournaments. No bundled progress; this device stores its own
 * fixtures, rules and pending extra time independently for each save. */
(() => {
  'use strict';
  const G = window.G, D = window.BHData, Cup = window.BHCup;
  const {esc, icon, $} = G;
  const view = () => $('#content');
  const key = 'v8-cups-1';
  const types = {
    world:     ['世界杯','world','国家队','小组赛 · 淘汰赛','44 支国家队参加，附加赛后 32 强分为 8 组，每组前两名晋级。设季军赛。'],
    champions: ['欧冠','champions','俱乐部','瑞士轮 · 双回合','40 支俱乐部参加，36 强踢 8 轮。前 8 名直进十六强，第 9 至 24 名争夺其余席位。'],
    league:    ['自定义联赛','league','俱乐部','积分排名','每支球队与所有对手交手。胜 3 分，平 1 分，负 0 分，积分最高的球队夺冠。'],
    knockout:  ['自定义淘汰赛','league','俱乐部','逐轮晋级','抽签配对，胜者晋级。决赛为单场，平局先加时，再点球决胜。']
  };
  const styles=['拦截','争顶','反击','高压','劲射','随机'];
  const label = c => types[c.type][0];
  const title = c => c.title || label(c);
  const cupAsset = type => D.cups[types[type][1]];
  const shirt = t => D.kits[t.kit].shirt;
  const sides = (c,m,pair) => m.home===c.user ? pair.slice() : [pair[1],pair[0]];
  const scoreText = pair => pair.join(' : ');
  const mine = (c,m) => m.home===c.user || m.away===c.user;
  const other = (c,m) => c.teams[m.home===c.user ? m.away : m.home];
  const roundName = m => m.group ? m.group+' · '+m.round : m.round;
  const gameTitle = c => c.done ? '已完赛' : phaseName(c,c.matches[c.cursor]);
  const phaseName = (c,m) => roundName(m) + (c.pending ? ' · '+(c.pending.pk?'点球大战':'加时赛') : '');
  const txt = v => esc(String(v));
  const img = (src,alt='',cls='') => '<img class="'+cls+'" src="'+src+'" alt="'+txt(alt)+'" draggable="false">';
  const team = (t,cls='') => '<span class="sc-team '+cls+'">'+img(shirt(t))+'<span>'+txt(t.zh)+'</span></span>';
  const button = (a,name,cls='soft') => '<button type="button" class="'+cls+'" data-sc="'+a+'">'+name+'</button>';
  const option = (value,label,selected) => '<option value="'+txt(value)+'"'+(selected===value?' selected':'')+'>'+txt(label)+'</option>';
  const field = (name,caption,values,current) => '<label><span>'+caption+'</span><select data-sc-field="'+name+'">'+
    values.map(([v,s])=>option(v,s,current)).join('')+'</select></label>';
  const teamTitle=(c,t)=>txt(t.zh)+(c.seeds.includes(c.teams.indexOf(t))?' <b class="sc-seed" title="种子队">★</b>':'');
  const duration=s=>s<60?s+' 秒':(s%60===0?s/60+' 分钟':s+' 秒');
  const format=c=>c.count===2?'1v1':c.duo?'2v2 · 两人同队':'2v2 · 搭档电脑';
  const custom=t=>t==='league'||t==='knockout';

  // Render one screen per dialog, delegating events to its current content.
  function show(heading,html,back,events,wide=true) {
    G.modal(heading,'<section class="sc">'+html+'</section>',back,wide);
    const box=view();
    box.onclick=e=>{
      const el=e.target.closest('[data-sc]');
      if(!el||el.disabled||!box.contains(el))return;
      const [cmd,value]=el.dataset.sc.split(':');
      if(Object.prototype.hasOwnProperty.call(events,cmd))events[cmd](value,el);
    };
  }
  let saves = G.storage.get(key,[]);
  if(!Array.isArray(saves)) saves=[];
  saves=saves.filter(c=>c&&c.version===1&&Object.hasOwn(types,c.type)&&Array.isArray(c.matches)
    && Array.isArray(c.teams)&&c.teams[c.user]&&c.teams.every(t=>t&&D.kits[t.kit]&&D.players[t.player]&&D.players[t.partner])
    &&(c.done?c.teams[c.champion]:c.matches[c.cursor]));
  let ephemeral=false;
  function sync() {
    try {
      G.storage.set(key,saves.length?saves:null);
      const saved=G.storage.get(key,null);
      ephemeral=!!saves.length&&(!Array.isArray(saved)||saved[0]?.updated!==saves[0].updated);
    } catch { ephemeral=true; }
    if(ephemeral)G.toast('浏览器存储不可用，本次进度仅保留到关闭页面。');
  }
  function save(c) {
    c.updated=Date.now();
    saves=[c,...saves.filter(s=>s.uid!==c.uid)];
    sync();
  }
  function remove(c) {
    show('删除赛事','<div class="sc-block"><h3>'+txt(title(c))+'</h3><p>'+txt(c.teams[c.user].zh)+' · '+gameTitle(c)+'</p>'+
      '<p class="sub">将永久删除这届赛事的进度与赛果，不影响其他赛事。</p></div>'+
      '<div class="sc-grid">'+button('cancel','保留赛事','cta ghost')+button('delete','确认删除','cta gold')+'</div>',
      menu,{cancel:menu,delete(){
        saves=saves.filter(s=>s.uid!==c.uid);sync();menu();G.toast('赛事记录已删除');
      }},false);
  }
  function menu() {
    const saved=saves.map((c,i)=>'<article class="sc-save"><button data-sc="load:'+i+'">'+img(shirt(c.teams[c.user]))+
       '<span><strong>'+txt(title(c))+' · '+txt(c.teams[c.user].zh)+'</strong><small>'+format(c)+' · '+gameTitle(c)+'</small></span>'+
       '<b>'+(c.done?'回顾':'继续')+icon('arrow','flip')+'</b></button>'+button('delete:'+i,'删除','small danger')+'</article>').join('');
    const cards=Object.entries(types).map(([type,meta])=>
       '<button class="sc-card sc-'+type+'" data-sc="create:'+type+'">'+img(cupAsset(type))+
       '<strong>'+meta[0]+'</strong><small>'+meta[3]+'</small></button>').join('');
    show('锦标赛',(saves.length?'<div class="sc-title"><h3>我的赛事</h3><span>本机 '+saves.length+' / 6</span></div>'+
       '<div class="sc-saves">'+saved+'</div>':'')+
       '<div class="sc-title"><h3>开始新赛事</h3><span>个人赛 · 团队赛</span></div><div class="sc-cards">'+cards+'</div>'+
       '<p class="sub">'+(saves.length>=6?'存档已满，请先删除一届赛事再创建。':'点击「继续赛事」后自动保存到本浏览器。清除网站数据会移除进度。')+'</p>',
       null,{load:i=>hub(saves[i]),delete:i=>remove(saves[i]),create:type=>{
         if(saves.length>=6)return G.toast('六个存档位已满，请先删除一届赛事。');
         const base=G.config();
         setup({type,team:type==='world'?1:0,count:base.count,duo:false,swap:false,seconds:base.seconds||60,
           size:8,twoLegs:type==='league',headToHead:0,title:'',level:0});
       }});
  }

  function portraits(t,count,swap=false,reverse=false) {
    let pair=[t.player,t.partner];
    if(count===2)pair.pop();
    else if(swap)pair.reverse();
    if(!reverse)pair.reverse();
    return '<span class="sc-faces '+(count===4?'pair ':'')+(reverse?'mirrored':'')+'">'+
      pair.map(i=>img(D.players[i].head,D.players[i].zh)).join('')+'</span>';
  }
  function setup(f) {
    const list=f.type==='world'?D.nations:D.clubs;
    const t=list[f.team], duo=f.count===4;
    const hero='<div class="sc-feature sc-'+f.type+'">'+img(cupAsset(f.type),'','sc-trophy')+
       '<div><h3>'+label(f)+'</h3><p>'+types[f.type][4]+'</p></div></div>';
    const teamChoice='<button data-sc="pick" class="sc-choice">'+img(shirt(t))+
       '<span><small>我的'+types[f.type][2]+'</small><strong>'+txt(t.zh)+' · '+txt(t.nick)+'</strong></span>'+
       '<span>换队 '+icon('arrow','flip')+'</span></button>';
    const person=(id,role)=>'<div class="sc-role">'+img(D.players[id].head)+'<div><small>'+role+'</small><b>'+txt(D.players[id].zh)+'</b></div></div>';
    const pair='<div class="sc-lineup">'+person(f.swap?t.partner:t.player,duo?'P1 · 场员':'P1 · 球员')+
       (duo?button('swap','换位','small')+person(f.swap?t.player:t.partner,f.duo?'P2 · 门将':'CPU · 门将'):'')+'</div>';
    const selectMode='<div class="switch sc-switch">'+[[0,'个人赛'],[1,'搭档电脑'],[2,'两人同队']].map(([i,text])=>
       button('mode:'+i,text,(i===(duo?(f.duo?2:1):0))?'active':'')).join('')+'</div>';
    const extras=custom(f.type)?'<label class="sc-full"><span>赛事名</span><input maxlength="18" id="sc-name" placeholder="'+label(f)+'" value="'+txt(f.title)+'"></label>'+
       field('size','参赛规模',[[8,'8 支球队'],[16,'16 支球队']],f.size)+
       field('twoLegs','赛程',[[0,f.type==='league'?'单循环':'单回合'],[1,f.type==='league'?'主客场双循环':'双回合，决赛单场']],+f.twoLegs):'';
    const times=[...new Set([15,30,60,90,120,180,f.seconds])].sort((a,b)=>a-b);
    show('新建赛事',hero+selectMode+'<div class="sc-block">'+teamChoice+pair+'</div><div class="sc-grid">'+extras+
       field('seconds','每场时间',times.map(n=>[n,duration(n)]),f.seconds)+
       field('level','电脑强度',[[0,'根据队伍实力'],[1,'非常弱'],[2,'弱'],[3,'中等'],[4,'强'],[5,'非常强']],f.level)+'</div>'+
       (f.type==='knockout'?'':'<div class="sc-tiebreak"><span>正赛积分相同</span><div class="switch">'+
         ['净胜球','胜负关系'].map((s,i)=>button('ties:'+i,s,i===f.headToHead?'active':'')).join('')+'</div></div>')+
       '<div class="sc-bottom">'+button('keys','更换键位','soft')+button('start',icon('cup')+'抽签并开始','cta gold')+'</div>',
       menu,{
         pick:()=>pick(f,list),swap:()=>{f.swap=!f.swap;setup(f);},
         ties:v=>{f.headToHead=+v;view().querySelectorAll('.sc-tiebreak button').forEach((el,i)=>el.classList.toggle('active',i===f.headToHead));},
         mode:v=>{f.count=v==='0'?2:4;f.duo=v==='2';if(f.count===2)f.swap=false;setup(f);},
         keys:()=>G.keys(()=>setup(f),2),
         start:()=>{
           const c=Cup.create({type:f.type,team:f.team,count:f.count,size:f.size,twoLegs:f.twoLegs,homeAway:f.twoLegs,headToHead:f.headToHead});
           Object.assign(c,{uid:Date.now().toString(36)+'-'+c.seed.toString(36),title:f.title.trim(),seconds:f.seconds,
             level:f.level,duo:f.duo,swap:f.swap,pending:null});
           Cup.next(c);save(c);hub(c);
         }
       });
    view().onchange=e=>{
      const name=e.target.dataset.scField;
      if(name)f[name]=name==='twoLegs'?Boolean(+e.target.value):+e.target.value;
    };
    view().oninput=e=>{if(e.target.id==='sc-name')f.title=e.target.value;};
  }
  function pick(f,list) {
    show('选择'+types[f.type][2],'<input type="search" id="sc-search" placeholder="搜索队名、简称或球星" aria-label="搜索队伍">'+
      '<div class="sc-pick">'+list.map((t,i)=>'<button class="'+(f.team===i?'chosen':'')+'" data-sc="team:'+i+'">'+
        '<img loading="lazy" src="'+shirt(t)+'" alt=""><span><b>'+txt(t.zh)+'</b><small>'+txt(t.nick)+' · '+txt(D.players[t.player].zh)+'</small></span></button>').join('')+
      '</div><p class="sub" hidden id="sc-empty">没有匹配的队伍</p>',()=>setup(f),
      {team:i=>{f.team=+i;f.swap=false;setup(f);}});
    const buttons=view().querySelectorAll('.sc-pick button');
    $('#sc-search').oninput=e=>{
      const q=e.target.value.toLowerCase().trim();
      let shown=0;
      list.forEach((t,i)=>{
        const names=[t.zh,t.name,t.nick,...[t.player,t.partner].flatMap(id=>[D.players[id].zh,D.players[id].name,D.players[id].nick])];
        buttons[i].hidden=!names.some(n=>n.toLowerCase().includes(q));
        if(!buttons[i].hidden) ++shown;
      });
      $('#sc-empty').hidden=!!shown;
    };
  }

  // Always place the player on the left. Convert scores back to home/away order
  // at the boundary so return legs and penalty shoot-outs aggregate correctly.
  function play(c) {
    const m=Cup.next(c);
    if(!m)return hub(c);
    const ours=c.teams[c.user], theirs=other(c,m), four=c.count===4;
    const left=[ours.player,ours.partner], right=[theirs.player,theirs.partner];
    if(c.swap)left.reverse();
    const both=(a,b)=>four?[a,a,b,b]:[a,b];
    const ai=t=>c.level||t.level;
    const style=t=>styles.indexOf(t.style);
    const cfg=Object.assign(G.config(),{
      count:c.count, keepers:four, players:four?[...left,...right]:[left[0],right[0]],
      kits:both(ours.kit,theirs.kit), styles:both(style(ours),style(theirs)),
      bots:four?[0,c.duo?0:ai(ours),ai(theirs),ai(theirs)]:[0,ai(theirs)],
      mode:c.pending?.pk?'penalty':'time',seconds:c.pending?Math.max(5,Math.round(c.seconds/3)):c.seconds,
      labels:[ours.zh,theirs.zh],cup:types[c.type][1]
    });
    G.close();
    G.begin(cfg,{title:phaseName(c,m),onExit:()=>hub(c),onDone:match=>{
      const score=sides(c,m,match.s.score);
      if(c.pending?.pk) {
        if(score[0]===score[1])return hub(c);
        Cup.record(c,c.pending.score,score);
      } else {
        const total=c.pending?score.map((n,i)=>n+c.pending.score[i]):score;
        if(c.pending)m.extra=score;
        if(Cup.needsPK(c,total)) {
          c.pending={pk:!!c.pending,score:total};
          save(c);
          return hub(c);
        }
        Cup.record(c,total);
      }
      c.pending=null;
      save(c);hub(c);
    }});
  }
  function skip(c) {
    const m=c.matches[c.cursor];
    show('模拟本场','<div class="sc-block"><h3>'+gameTitle(c)+'</h3><p>'+
      txt(c.teams[m.home].zh)+' vs '+txt(c.teams[m.away].zh)+'</p><p class="sub">由电脑模拟本场比赛并保存结果，无法重赛。</p></div>'+
      '<div class="sc-grid">'+button('back','取消','cta ghost')+button('simulate','确认模拟','cta gold')+'</div>',
      ()=>hub(c),{back:()=>hub(c),simulate:()=>{Cup.skip(c);save(c);hub(c);}},false);
  }
  function nextGame(c,m) {
    const home=c.teams[c.user], away=other(c,m);
    const side=(t,rev)=>'<div class="sc-side">'+portraits(t,c.count,!rev&&c.swap,rev)+'<b>'+img(shirt(t))+teamTitle(c,t)+'</b></div>';
    const who=m.neutral?'中立场':m.home===c.user?'本队主场':'本队客场';
    const first=m.first<0?'':' · 首回合 '+scoreText(sides(c,c.matches[m.first],c.matches[m.first].score));
    const current=c.pending?scoreText(sides(c,m,c.pending.score)):'VS';
    const next=c.pending?(c.pending.pk?'开始点球大战':'开始加时赛'):'开始比赛';
    return '<div class="sc-fixture">'+side(home,false)+'<div class="sc-center"><strong>'+current+'</strong><small>'+who+'</small></div>'+side(away,true)+'</div>'+
      '<div class="sc-title sc-match"><b>'+phaseName(c,m)+first+'</b><small>本队在左 · '+format(c)+'</small></div>'+
      '<div class="sc-bottom">'+button('keys','键位')+(c.pending?'':button('skip','模拟本场'))+
       button('play',next,'cta gold')+'</div>';
  }
  function outcome(c) {
    const champ=c.teams[c.champion],rank=Cup.ranking(c).find(r=>r.team===c.user);
    const verdict=c.champion===c.user?'恭喜夺冠！':c.prelimOut?'本队未通过附加赛':'本队 · 第 '+rank.rank+' 名';
    return '<div class="sc-feature sc-'+c.type+'">'+img(cupAsset(c.type),'','sc-trophy')+
      '<div><small>赛事结束 · '+verdict+'</small><h3>冠军　'+txt(champ.zh)+'</h3>'+
      (c.third>=0?'<small>季军　'+txt(c.teams[c.third].zh)+'</small>':'')+'</div></div>'+
      '<div class="sc-title"><b>'+team(c.teams[c.user])+'</b>'+button('menu','返回锦标赛')+'</div>';
  }
  function fixtures(c,onlyUs) {
    const rows=c.matches.filter(m=>!onlyUs||mine(c,m));
    const body=rows.map(m=>{
      const us=mine(c,m),now=c.cursor===m.id;
      const result=m.score?scoreText(m.score):now?'待赛':'–';
      const detail=(m.aggregate?'总 '+scoreText(m.aggregate)+' ':'')+(m.pk?'点 '+scoreText(m.pk):m.extra?'加时':'');
      const cell=i=>'<td'+(i===c.user?' class="sc-us"':'')+'>'+txt(c.teams[i].zh)+'</td>';
      return '<tr class="'+(us?'mine ':'')+(now?'sc-now':'')+'"><td>'+txt(roundName(m))+'</td>'+cell(m.home)+
        '<td><b>'+result+'</b>'+(detail?'<small>'+detail+'</small>':'')+'</td>'+cell(m.away)+'</tr>';
    }).join('');
    return '<table class="sc-results"><thead><tr><th>轮次</th><th>主队</th><th>比分</th><th>客队</th></tr></thead><tbody>'+body+'</tbody></table>';
  }
  function standings(c,tab) {
    const rows=tab==='rank'?Cup.ranking(c):Cup.table(c,tab==='prelim'?'prelim':undefined);
    let group='';
    const body=rows.map(r=>{
      const header=group!==r.group&&r.group?'<tr class="sc-group"><td colspan="9">'+txt(r.group)+'</td></tr>':'';
      group=r.group;
      return header+'<tr class="'+(r.team===c.user?'mine':'')+'"><td>'+r.rank+'</td><td>'+team(c.teams[r.team])+'</td>'+
        [r.played,r.win,r.draw,r.loss,r.gf+'–'+r.ga,r.gd>0?'+'+r.gd:r.gd,r.pts].map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    }).join('');
    return '<table class="sc-rank"><thead><tr>'+['#','球队','场','胜','平','负','进–失','净','分'].map(x=>'<th>'+x+'</th>').join('')+
      '</tr></thead><tbody>'+body+'</tbody></table>';
  }
  function hub(c,active='mine') {
    const tabs={mine:'本队战绩',all:'赛程赛果'};
    if(c.type!=='knockout')tabs.table=c.stage==='prelim'?'附加赛':c.type==='world'?'小组积分':c.type==='champions'?'瑞士轮':'积分榜';
    if(c.type==='world'&&c.stage!=='prelim')tabs.prelim='附加赛';
    if(c.type!=='league'&&c.stage!=='prelim')tabs.rank='总排名';
    const short={mine:'战绩',all:'赛程',table:tabs.table==='小组积分'?'小组':tabs.table,prelim:'附加赛',rank:'排名'};
    const controls='<div class="sc-tabs">'+Object.keys(tabs).map(k=>button('tab:'+k,
      '<span class="sc-fulltab">'+tabs[k]+'</span><span class="sc-mini">'+short[k]+'</span>','chip'+(k===active?' active':''))).join('')+'</div>';
    const stats=c.matches.filter(m=>m.score&&mine(c,m)).reduce((acc,m)=>{
      const [a,b]=sides(c,m,m.score);++acc[a>b?0:a===b?1:2];return acc;
    },[0,0,0]);
    show(title(c),(c.done?outcome(c):nextGame(c,c.matches[c.cursor]))+controls+
       '<div class="sc-title"><small>本队　'+stats[0]+' 胜 · '+stats[1]+' 平 · '+stats[2]+' 负</small>'+
       button('locate','定位本队','small')+'</div><div class="sc-scroll"></div><p class="sub sc-hint"></p>',
       menu,{play:()=>play(c),skip:()=>skip(c),keys:()=>G.keys(()=>hub(c,active),2),menu,locate:()=>locate(true),tab:switchTab});
    const pane=$('.sc-scroll');
    function locate(requested) {
      const rows=pane.querySelectorAll('tr.mine');
      const target=pane.querySelector('.sc-now')||rows[c.done?rows.length-1:0];
      if(!target) {
        if(requested)G.toast('本队未参加此阶段。');
        return;
      }
      const diff=target.getBoundingClientRect().top-pane.getBoundingClientRect().top;
      pane.scrollTop+=diff-pane.clientHeight/2+target.clientHeight/2;
      if(requested)pane.scrollIntoView({block:'nearest'});
    }
    function switchTab(tab) {
      active=tab;
      view().querySelectorAll('.sc-tabs button').forEach(el=>el.classList.toggle('active',el.dataset.sc==='tab:'+tab));
      const games=tab==='all'||tab==='mine';
      pane.innerHTML=games?fixtures(c,tab==='mine'):standings(c,tab);
      pane.scrollTop=0;
      const note=games?'仅显示对手已确定的场次。胜平负不计点球大战。':
        tab==='rank'?'总排名优先按晋级轮次排列，不计附加赛进球。':
        c.type==='world'?(tab==='prelim'||c.stage==='prelim'?'各组第一晋级世界杯正赛。':'各组前两名晋级十六强。'):
        c.type==='champions'?(c.stage==='prelim'?'按两回合总比分确定晋级球队。':'前 8 名直进十六强，第 9 至 24 名进入附加淘汰赛。'):
        '胜 3 分，平 1 分，负 0 分。';
      $('.sc-hint').textContent=note+(tab==='table'&&c.stage!=='prelim'?'同分先看'+(c.headToHead?'胜负关系':'净胜球')+'。':'');
      locate(false);
    }
    switchTab(active);
  }
  G.cupMenu=menu;
})();

