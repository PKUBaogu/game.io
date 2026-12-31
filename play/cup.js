/* BigHead V8.0 • browser tournament state. All references use team or match
 * indices, so JSON.stringify and JSON.parse are sufficient to resume a cup. */
(function (window) {
  'use strict';
  const gameTypes = ['world', 'champions', 'league', 'knockout'];
  const indices = n => Array.from({length:n}, (_,i)=>i);
  const recent = c => c.matches.slice(c.from);
  const isPlayer = (c,m) => m.home===c.user || m.away===c.user;
  function random(c) {
    // Store the generator state as a number, including between the legs of a tie.
    let x = c.rng = (c.rng + 0x6D2B79F5) >>> 0;
    x = Math.imul(x ^ x >>> 15, x | 1);
    x ^= x + Math.imul(x ^ x >>> 7, x | 61);
    return ((x ^ x >>> 14) >>> 0) / 4294967296;
  }
  function shuffle(c, list) {
    const a = list.slice();
    for (let i=a.length-1; i>0; --i) {
      const j = Math.floor(random(c)*(i+1));
      [a[i],a[j]] = [a[j],a[i]];
    }
    return a;
  }
  function groupBy(list, key) {
    const groups = new Map();
    for (const item of list) {
      const k = key(item);
      if (!groups.has(k)) groups.set(k,[]);
      groups.get(k).push(item);
    }
    return groups;
  }
  function setRoster(c, roster, selected, user) {
    c.teams = selected.map(i=>({...roster[i], colors:roster[i].colors.slice(), source:i}));
    c.user = selected.indexOf(user);
    c.draw = shuffle(c,indices(c.teams.length));
  }
  function stage(c, name) {
    c.stage=name;
    c.from=c.matches.length;
  }
  function fixture(c, home, away, round, extra={}) {
    const m = {
      id:c.matches.length, stage:c.stage, home, away, round, group:'',
      ko:false, leg:0, first:-1, score:null, pk:null, winner:-1,
      neutral:c.type==='world'||c.stage==='final', ...extra
    };
    c.matches.push(m);
    return m;
  }
  function roundRobin(c, groups, title, twice=false) {
    const wheels=groups.map(g=>g.slice());
    const days=wheels[0].length-1;
    for (let day=0; day<days; day++) {
      wheels.forEach((wheel,index)=>{
        const group = groups.length===1 ? '' : String.fromCharCode(65+index)+'组';
        for (let i=0;i<wheel.length/2;i++) {
          let a=wheel[i], b=wheel[wheel.length-1-i];
          if ((i||day)%2) [a,b]=[b,a];
          fixture(c,a,b,title+'第'+(day+1)+'轮',{day:day+1, group});
        }
        wheel.splice(1,0,wheel.pop());
      });
    }
    if (twice) {
      for (const m of recent(c)) {
        const day=m.day+days;
        fixture(c,m.away,m.home,title+'第'+day+'轮',{day,group:m.group});
      }
    }
  }
  // Two-legged ties are scheduled in two matchdays. The second leg is
  // always at the other team's ground. There is no away-goals rule.
  function bracket(c, pairs, title, twice=false) {
    const first=pairs.map(([a,b])=>fixture(c,a,b,title+(twice?' · 首回合':''),{ko:true,leg:twice?1:0}));
    if (twice) for (const m of first) {
      fixture(c,m.away,m.home,title+' · 次回合',{ko:true,leg:2,first:m.id});
    }
  }
  function startRound(c,pairs) {
    const size=pairs.length*2;
    stage(c,size===2?'final':'knockout');
    const name=({2:'决赛',4:'半决赛',8:'1/4 决赛',16:'1/8 决赛'})[size];
    bracket(c,pairs,name,size>2&&(c.type==='champions'||c.twoLegs));
  }
  function pairNeighbors(list) {
    return indices(list.length/2).map(i=>list.slice(2*i,2*i+2));
  }
  function drawPots(c, roster, ids, sizes) {
    let remaining=ids;
    const out=[];
    for (let i=0;i<sizes.length;i++) {
      const tag=String(i+1);
      const eligible=remaining.filter(t=>roster[t].pots.includes(tag));
      const fixed=eligible.filter(t=>roster[t].pots.endsWith(tag));
      if (fixed.length>sizes[i] || eligible.length<sizes[i]) return null;
      const extra=shuffle(c,eligible.filter(t=>!fixed.includes(t))).slice(0,sizes[i]-fixed.length);
      const pot=shuffle(c,fixed.concat(extra));
      out.push(pot);
      remaining=remaining.filter(t=>!pot.includes(t));
    }
    return out;
  }

  function drawWorld(c,list,user) {
    const ids=indices(list.length);
    // The 28 direct entrants and any four possible qualifying group winners
    // must fit into eight groups, including the two-UEFA-teams limit.
    for (let attempt=0;attempt<5000;attempt++) {
      const last=shuffle(c,ids.filter(t=>list[t].pots.includes('5'))).slice(0,21);
      const direct=ids.filter(t=>!last.includes(t));
      const omitted=shuffle(c,last.filter(t=>t!==user)).slice(0,5);
      const fifth=last.filter(t=>!omitted.includes(t));
      const groups=indices(4).map(()=>[]);
      const zones=groupBy(fifth,t=>list[t].confed);
      const europe=zones.get('UEFA')||[];
      const places=16-direct.filter(t=>list[t].confed==='UEFA').length;
      const free=shuffle(c,groups).slice(0,Math.min(4,places));
      if (europe.length>free.length*2) continue;
      europe.forEach((t,i)=>free[i%free.length].push(t));
      zones.delete('UEFA');
      for (const [zone, teams] of [...zones].sort((a,b)=>b[1].length-a[1].length)) {
        if (teams.length>4||direct.filter(t=>list[t].confed===zone).length+teams.length>8) break;
        const order=shuffle(c,groups).sort((a,b)=>a.length-b.length);
        teams.forEach((t,i)=>order[i].push(t));
      }
      if (groups.some(g=>g.length!==4)) continue;
      const pots=drawPots(c,list,direct,[8,8,8,4]);
      if (!pots) continue;
      const selected=shuffle(c,direct.concat(fifth));
      setRoster(c,list,selected,user);
      c.pots=pots.map(p=>p.map(t=>selected.indexOf(t)));
      c.seeds=c.pots[0].slice();
      c.preGroups=groups.map(g=>shuffle(c,g).map(t=>selected.indexOf(t)));
      stage(c,'prelim');
      roundRobin(c,c.preGroups,'附加赛');
      return;
    }
    throw new Error('世界杯分组未完成，请重新抽签。');
  }
  function worldMain(c) {
    const winners=groupTables(c,c.preGroups,'prelim').map(rows=>rows[0].team);
    c.pots[3].push(...winners);
    const all=c.pots.flat();
    const europe=shuffle(c,all.filter(t=>c.teams[t].confed==='UEFA'));
    const split=new Set(europe.slice(0,Math.floor(europe.length/2)));
    const zone=t=>split.has(t)?'UEFA-2':c.teams[t].confed;
    // Regular bipartite graph. Each perfect matching picks four teams from
    // four pots and distinct confederation slots; dummy edges fill unused slots.
    const edges=c.pots.map(p=>p.map(t=>[zone(t),t]));
    const gaps=[];
    for (const [key,teams] of groupBy(all,zone)) {
      for (let i=teams.length;i<8;i++) gaps.push([key,-1]);
    }
    const extra=shuffle(c,gaps);
    while(extra.length) edges.push(extra.splice(0,8));
    const groups=[];
    for(let k=0;k<8;k++) {
      const owner=new Map();
      function assign(p,seen) {
        for(const edge of edges[p]) {
          const key=edge[0];
          if(seen.has(key)) continue;
          seen.add(key);
          if(!owner.has(key)||assign(owner.get(key).p,seen)) {
            owner.set(key,{p,edge});
            return true;
          }
        }
        return false;
      }
      for(const p of shuffle(c,indices(edges.length))) {
        edges[p]=shuffle(c,edges[p]);
        if(!assign(p,new Set())) throw new Error('世界杯分组冲突');
      }
      const group=[];
      for(const {p,edge} of owner.values()) {
        edges[p].splice(edges[p].indexOf(edge),1);
        if(edge[1]!==-1) group.push(edge[1]);
      }
      groups.push(shuffle(c,group));
    }
    c.groups=shuffle(c,groups);
    stage(c,'groups');
    roundRobin(c,c.groups,'小组赛');
  }

  function drawChampions(c,list,user) {
    const country=t=>list[t].country;
    const valid=pot=>[...groupBy(pot,country).values()].every(g=>g.length<=4);
    for(let attempt=0;attempt<512;attempt++) {
      const order=shuffle(c,indices(list.length));
      const chosen=new Set([user]);
      for(const [pot,total] of [['1',9],['2',18]]) {
        const eligible=order.filter(t=>list[t].pots.includes(pot));
        eligible.sort((a,b)=>Number(chosen.has(b))-Number(chosen.has(a)));
        for(const t of eligible.slice(0,total)) chosen.add(t);
      }
      for(const t of order) if(chosen.size<40) chosen.add(t);
      const selected=order.filter(t=>chosen.has(t));
      const draw=drawPots(c,list,selected,[9,9,9,5,8]);
      if (!draw || !draw.slice(0,3).every(valid) || !valid(draw[3].concat(draw[4]))) continue;
      if (pairNeighbors(draw[4]).some(([a,b])=>country(a)===country(b))) continue;
      setRoster(c,list,selected,user);
      c.pots=draw.slice(0,4).map(p=>p.map(t=>selected.indexOf(t)));
      c.seeds=c.pots[0].slice();
      stage(c,'prelim');
      bracket(c,pairNeighbors(draw[4].map(t=>selected.indexOf(t))),'资格附加赛',true);
      return;
    }
    throw new Error('欧冠分档未完成，请重新抽签。');
  }
  function swissDays(c) {
    const country=t=>c.teams[t].country;
    const pots=shuffle(c,c.pots.map(p=>shuffle(c,p)));
    const days=indices(8).map(()=>[]);
    function matching(a,b,banned=[]) {
      const edges=new Map(a.map(u=>[u,shuffle(c,b).filter(v=>
        country(u)!==country(v)&&!banned.some(([x,y])=>x===u&&y===v))]));
      const owner=new Map();
      function assign(u,seen) {
        for(const v of edges.get(u)) {
          if (seen.has(v)) continue;
          seen.add(v);
          if (!owner.has(v)||assign(owner.get(v),seen)) {
            owner.set(v,u);
            return true;
          }
        }
        return false;
      }
      if (!a.every(t=>assign(t,new Set()))) return null;
      return [...owner.entries()].map(([v,u])=>[u,v]);
    }
    // Split each pot into a nine-team cycle with no domestic pair, then
    // fill the three spare seats every day from the paired pot.
    function ring(p,balanced) {
      if (!balanced) {
        for(let i=0;i<40;i++) {
          const r=shuffle(c,p);
          if(r.every((t,j)=>country(t)!==country(r[(j+1)%9]))) return r;
        }
      }
      const bins=[...groupBy(p,country).values()].sort((a,b)=>b.length-a.length);
      const r=[];
      bins.flat().forEach((t,i)=>r[2*i%9]=t);
      return r;
    }
    for (const start of [0,2]) {
      let a,b,forward,reverse;
      for (let attempt=0;attempt<35;attempt++) {
        a=ring(pots[start],attempt>=32); b=ring(pots[start+1],attempt>=32);
        if(attempt>32) b=b.slice(attempt-32).concat(b.slice(0,attempt-32));
        const chunk=(arr,d)=>arr.filter((_,i)=>i%3===d);
        forward=indices(3).map(i=>matching(chunk(a,i),chunk(b,i)));
        if(forward.every(Boolean)) {
          reverse=matching(a,b,forward.flat());
          if (reverse) break;
        }
      }
      if (!reverse) throw new Error('欧冠主客场配对冲突');
      for(const cycle of [a,b]) cycle.forEach((t,i)=>days[(i+2)%3].push([t,cycle[(i+1)%9]]));
      forward.forEach((pairs,i)=>days[i].push(...pairs));
      days[3].push(...reverse.map(([a,b])=>[b,a]));
    }
    for(const [day,i,j] of [[4,0,2],[4,1,3],[6,0,3],[6,1,2]]) {
      const first=matching(pots[i],pots[j]);
      const second=matching(pots[i],pots[j],first);
      days[day].push(...first);
      days[day+1].push(...second.map(([a,b])=>[b,a]));
    }
    return shuffle(c,days).map(day=>shuffle(c,day));
  }
  function swissMain(c) {
    c.pots[3].push(...winners(c));
    c.groups=[shuffle(c,c.pots.flat())];
    stage(c,'swiss');
    swissDays(c).forEach((day,k)=>day.forEach(([a,b])=>
      fixture(c,a,b,'瑞士轮第'+(k+1)+'轮',{day:k+1})));
  }
  function swissPlayoff(c) {
    const ranked=table(c).map(r=>r.team);
    const pairs=[];
    for(let rank=0;rank<24;rank+=2) pairs[rank]=shuffle(c,ranked.slice(rank,rank+2));
    const ties=[];
    c.byes=[];
    for (const side of [0,1]) for(const i of [4,2,6,0]) {
      ties.push([pairs[16+i][side],pairs[14-i][side]]);
      c.byes.push(pairs[i][side]);
    }
    stage(c,'playoff');
    bracket(c,ties,'淘汰赛附加赛',true);
  }

  function row(team,group) {
    return {team,group,played:0,win:0,draw:0,loss:0,gf:0,ga:0,gd:0,pts:0};
  }
  function add(r,a,b) {
    ++r.played;
    r.gf+=a; r.ga+=b; r.gd=r.gf-r.ga;
    if (a>b) {r.win++;r.pts+=3;}
    else if (a===b) {r.draw++;r.pts++;}
    else r.loss++;
  }
  function standings(c,teams,games,group='',head=c.headToHead) {
    const rows=teams.map(t=>row(t,group));
    const byId=new Map(rows.map(r=>[r.team,r]));
    const direct=new Map(teams.map(t=>[t,row(t,'')]));
    const matches=games.filter(m=>m.score&&byId.has(m.home)&&byId.has(m.away));
    function count(map,m) {
      add(map.get(m.home),m.score[0],m.score[1]);
      add(map.get(m.away),m.score[1],m.score[0]);
    }
    for (const m of matches) count(byId,m);
    if (head) for (const m of matches) {
      if (byId.get(m.home).pts===byId.get(m.away).pts) count(direct,m);
    }
    rows.sort((a,b)=>{
      const aa=direct.get(a.team),bb=direct.get(b.team);
      return b.pts-a.pts||bb.pts-aa.pts||bb.gd-aa.gd||bb.gf-aa.gf||b.gd-a.gd||b.gf-a.gf;
    });
    rows.forEach((r,i)=>r.rank=i+1);
    return rows;
  }
  function groupTables(c,groups,phase) {
    const games=c.matches.filter(m=>m.stage===phase);
    return groups.map((g,i)=>standings(c,g,games,groups.length===1?'':String.fromCharCode(65+i)+'组',phase!=='prelim'&&c.headToHead));
  }
  function table(c,phase) {
    if (phase==='prelim' || c.stage==='prelim') {
      if (c.type==='world') return groupTables(c,c.preGroups,'prelim').flat();
      const games=c.matches.filter(m=>m.stage==='prelim');
      return standings(c,games.filter(m=>m.leg===1).flatMap(m=>[m.home,m.away]),games);
    }
    if (c.type==='knockout') return ranking(c);
    const regular=({world:'groups',champions:'swiss',league:'league'})[c.type];
    return groupTables(c,c.groups,regular).flat();
  }
  function ranking(c) {
    if (c.type==='league') return table(c);
    const games=c.matches.filter(m=>m.stage!=='prelim');
    const main=c.groups.length?c.groups.flat():c.type==='knockout'?c.draw:[];
    const round=Array(c.teams.length).fill(-1);
    for (const t of main) round[t]=0;
    for (const m of games) if(m.score&&m.ko) {
      const checkpoint=m.stage==='final'?20:m.stage==='bronze'?15:m.stage==='playoff'?1:
        m.round.includes('1/8')?3:m.round.includes('1/4')?5:7;
      round[m.home]=Math.max(round[m.home],checkpoint);
      round[m.away]=Math.max(round[m.away],checkpoint);
      if(m.winner!==-1) round[m.winner]=Math.max(round[m.winner],checkpoint+1);
    }
    const order=standings(c,c.draw,games);
    order.sort((a,b)=>round[b.team]-round[a.team]);
    order.forEach((r,i)=>r.rank=i+1);
    return order;
  }

  function winners(c) { return recent(c).filter(m=>m.leg!==1).map(m=>m.winner); }
  function close(c,champion) {
    c.done=true;
    c.champion=champion;
    stage(c,'done');
  }
  function advance(c) {
    switch (c.stage) {
      case 'prelim':
        if(c.type==='world') worldMain(c); else swissMain(c);
        break;
      case 'league':close(c,table(c)[0].team);break;
      case 'groups': {
        const groups=groupTables(c,c.groups,'groups');
        const ties=[0,2,4,6,1,3,5,7].map(i=>[groups[i][0].team,groups[i^1][1].team]);
        startRound(c,ties);
        break;
      }
      case 'swiss':swissPlayoff(c);break;
      case 'playoff':startRound(c,winners(c).map((t,i)=>[t,c.byes[i]]));break;
      case 'knockout': {
        const nextRound=winners(c);
        if (nextRound.length===2 && c.type==='world') {
          const losers=recent(c).map(m=>m.winner===m.home?m.away:m.home);
          c.finalists=nextRound;
          stage(c,'bronze');
          bracket(c,[losers],'季军赛');
        } else startRound(c,pairNeighbors(nextRound));
        break;
      }
      case 'bronze':c.third=winners(c)[0];startRound(c,[c.finalists]);break;
      case 'final':close(c,winners(c)[0]);break;
      default:throw new Error('无效的赛事阶段');
    }
    if(c.type==='world'||c.type==='champions') {
      const qualified=c.groups.flat();
      if(qualified.length&&!qualified.includes(c.user)) c.prelimOut=true;
    }
  }
  function total(c,m,score) {
    if (m.leg!==2) return score.slice();
    const [a,b]=c.matches[m.first].score;
    return [score[0]+b,score[1]+a];
  }
  function shootout(c,m,score) {
    if (!m.ko||m.leg===1) return false;
    const [a,b]=total(c,m,score);
    return a===b;
  }
  function penalties(c,edge) {
    // Five attempts per team, then equal turns until the first split pair.
    let a=0,b=0;
    for (let i=0;i<5;i++) {
      if (random(c)<.71+edge) a++;
      if (Math.abs(a-b)>(a>b?5-i:4-i)) break;
      if (random(c)<.71-edge) b++;
      if (Math.abs(a-b)>4-i) break;
    }
    while (a===b) {
      if (random(c)<.71+edge) a++;
      if (random(c)<.71-edge) b++;
    }
    return [a,b];
  }
  function play(c,m,score,pk,simulated) {
    m.score=score.slice();
    m.pk=pk?pk.slice():null;
    m.simulated=simulated;
    const result=total(c,m,score);
    if(m.leg===2) m.aggregate=result;
    if(m.leg!==1) {
      const [a,b]=pk||result;
      m.winner=a===b?-1:(a>b?m.home:m.away);
    }
    c.cursor++;
  }
  function simulate(c,m) {
    const diff=(c.teams[m.home].level-c.teams[m.away].level)*.14+(m.neutral?0:.08);
    function goals(rate) {
      const stop=Math.exp(-rate);
      let n=0,u=random(c);
      while (u>stop) {u*=random(c); ++n;}
      return n;
    }
    const score=[goals(1.68*Math.exp(diff)),goals(1.68*Math.exp(-diff))];
    if (shootout(c,m,score)) {
      const extra=[goals(.42*Math.exp(diff)),goals(.42*Math.exp(-diff))];
      m.extra=extra;
      score[0]+=extra[0]; score[1]+=extra[1];
    }
    const pk=shootout(c,m,score)?penalties(c,diff*.09):null;
    play(c,m,score,pk,true);
  }
  function next(c) {
    while (!c.done) {
      if (c.cursor===c.matches.length) {advance(c);continue;}
      const m=c.matches[c.cursor];
      if (isPlayer(c,m)) return m;
      simulate(c,m);
    }
    return null;
  }
  function valid(score) {
    return Array.isArray(score)&&score.length===2&&score.every(v=>Number.isSafeInteger(v)&&v>=0);
  }
  function needsPK(c,score) {
    if(!valid(score)) return false;
    const m=next(c);
    return !!m&&shootout(c,m,score);
  }
  function record(c,score,pk=null) {
    const m=next(c);
    if(!m) return null;
    if(!valid(score)) throw new RangeError('无效比分');
    const required=shootout(c,m,score);
    if (required&&(!valid(pk)||pk[0]===pk[1])) return m;
    play(c,m,score,required?pk:null,false);
    return next(c);
  }
  function skip(c) {
    const m=next(c);
    if (m) simulate(c,m);
    return next(c);
  }
  function create({type='world',team=0,count=2,size=8,seed,homeAway=true,twoLegs=false,headToHead=false}={}) {
    if(!gameTypes.includes(type)) throw new RangeError('未知的赛事类型');
    const roster=type==='world'?window.BHData.nations:window.BHData.clubs;
    if(!Number.isInteger(team)||team<0||team>=roster.length) throw new RangeError('队伍不存在');
    const start=Number.isFinite(seed)?seed>>>0:Math.floor(Math.random()*4294967296);
    const c={version:1,type,count:count===4?4:2,seed:start,rng:start,teams:[],user:-1,
      preGroups:[],groups:[],seeds:[],pots:[],matches:[],cursor:0,from:0,done:false,champion:-1,
      third:-1,prelimOut:false,twoLegs:type==='knockout'&&!!twoLegs,headToHead:!!headToHead};
    if(type==='world') drawWorld(c,roster,team);
    else if(type==='champions') drawChampions(c,roster,team);
    else {
      const n=size===16?16:8;
      const opponents=shuffle(c,indices(roster.length).filter(i=>i!==team)).slice(0,n-1);
      setRoster(c,roster,shuffle(c,[team,...opponents]),team);
      if(type==='league') {
        c.groups=[c.draw.slice()];
        stage(c,'league');
        roundRobin(c,c.groups,'联赛',homeAway);
      } else startRound(c,pairNeighbors(c.draw));
    }
    return c;
  }
  window.BHCup=Object.freeze({create,next,record,needsPK,skip,table,ranking});
})(window);

