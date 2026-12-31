'use strict';
window.BHItems=(()=>{
 const skills=[
   ['Biggoal','球门变大',1],['Jump','跳跃提升'],['Speed','速度提升'],['Powershoot','强力射门'],
   ['Bigplayer','球员变大'],['Smallplayer','球员变小',1],['Freeze','冰冻',1],['Disable','受伤',1],['Wind','顺风']
 ];
 const field=[['Bigball','大球'],['Bouncyball','高弹球'],['Dullball','低弹球'],['Rain','下雨'],['Slippery','湿滑'],['Moonwalk','月球重力']];
 const all=skills.flatMap(([tag,label,opp])=>[0,1].map(neg=>({tag,label,opp:!!opp!==!!neg,file:tag+(neg?'neg':'pos'),neg}))).concat(field.map(([tag,label])=>({tag,file:tag,label})));
 for(const [id,p] of all.entries()){p.id=id;p.url='assets/items/'+p.file+'.png'}
 const state=new WeakMap();
 const valid=id=>Number.isInteger(id)&&!!all[id];
 function init(e,c){
   if(e.pk||c.mode==='penalty'||typeof e.setBall!=='function')return;
   const pool=Array.isArray(c.items)?c.items.filter(valid):all.map(a=>a.id);
   if(!pool.length)return;
   let seed=(c.seed^0x3516c42c)>>>0;
   state.set(e,{pool,rand:()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296),time:0,
     rate:c.itemRate??1,max:c.itemLimit??5,keep:!!c.keepItems,list:[],buffs:[],initial:c.ball||0,ball:c.ball||0});
   if(typeof Image!=='undefined')pool.forEach(id=>window.BHArena?.image(all[id].url))
 }
 function reset(e){
   const d=state.get(e);if(!d)return;
   d.buffs=[];d.toast=null;d.ball=d.initial;if(!d.keep)d.list=[];
   e.setFloor();e.setGravity()
 }
 function recalc(e,d){
   const has=(tag,side=-1)=>d.buffs.some(b=>b.tag===tag&&b.side===side);
   const rain=has('Rain'),slip=has('Slippery');
   e.setGravity(has('Moonwalk')?70/3:70,has('Wind',0)?40:has('Wind',1)?-40:0);
   e.setFloor(2.5*(slip?.1:rain?1.2:1),rain?.24:.4);
   d.ball=has('Bouncyball')?1:has('Dullball')?2:d.initial;
   const ball=[{}, {mass:.5,elasticity:2.4,friction:.05},{mass:2,elasticity:.6,friction:.2}][d.ball];
   e.setBall({...ball,scale:has('Bigball')?1.5:1});
   for(const side of [0,1])e.setGoal(side,has('Biggoal',side)?1.25:1);
   for(const p of e.players){
     const on=t=>has(t,p.side),injury=on('Disable'),freeze=on('Freeze');
     e.setPlayer(p.slot,{scale:on('Bigplayer')?1.5:on('Smallplayer')?.75:1,
       acc:freeze?0:on('Speed')?5/3:1,vmax:injury?.6:on('Speed')?1.6:1,
       jump:injury?.6:on('Jump')?1.4:rain?.8:1,shoot:injury?0:on('Powershoot')?2.5:1})
   }
 }
 function use(e,d,id){
   const a=all[id],tag=a.tag,side=a.neg===undefined?-1:a.opp?1-e._lastTeam:e._lastTeam;
   const other={Bouncyball:'Dullball',Dullball:'Bouncyball',Bigplayer:'Smallplayer',Smallplayer:'Bigplayer'};
   d.buffs=d.buffs.filter(b=>!(b.tag===tag&&(side===b.side||tag==='Wind')||b.tag===other[tag]&&side===b.side));
   d.buffs.push({tag,side,id,end:d.time+10});
   d.toast={id,side,end:d.time+1.25};recalc(e,d)
 }
 function tick(e){
   const d=state.get(e);if(!d)return;
   d.time+=1/120;
   if(d.buffs.some(a=>a.end<=d.time)){
     d.buffs=d.buffs.filter(a=>a.end>d.time);recalc(e,d)
   }
   if(d.toast?.end<d.time)d.toast=null;
   if(d.list.length<d.max&&d.rand()<6*d.rate/120){
     const id=d.pool[Math.floor(d.rand()*d.pool.length)];
     for(let tr=0;tr<26;tr++){
        const x=Math.floor(200+d.rand()*651),y=Math.floor((e.config.obstacle?285:200)+d.rand()*(e.config.obstacle?266:351));
        if(d.list.some(a=>(a.x-x)**2+(a.y-y)**2<10000))continue;
        const [posts,rails]=BHEngine.layouts?.[e.obstacle]||[[],[]];
        if(posts.some(([u,v,r])=>(x-u)**2+(y-v)**2<(r+52)**2))continue;
        if(rails.some(([x1,y1,x2,y2,r])=>{
          const dx=x2-x1,dy=y2-y1;
          const t=Math.max(0,Math.min(1,((x-x1)*dx+(y-y1)*dy)/(dx*dx+dy*dy||1)));
          return (x-x1-t*dx)**2+(y-y1-t*dy)**2<(r+52)**2
        }))continue;
        d.list.push({x,y,id,end:d.time+10});break
     }
   }
   for(let i=d.list.length-1;i>=0;--i){
     const a=d.list[i],reach=40+e.ball.r;
     if(a.end<=d.time)d.list.splice(i,1);
     else if(e._lastTeam>=0&&Math.abs(a.x-e.ball.x)<reach&&Math.abs(a.y-e.ball.y)<reach){use(e,d,a.id);d.list.splice(i,1)}
   }
 }
 function snapshot(e){
    const d=state.get(e);if(!d)return null;
    return {list:d.list.map(a=>[a.x,a.y,a.id]),active:d.buffs.map(a=>[a.id,a.side,Math.ceil(a.end-d.time)]),notice:d.toast?[d.toast.id,d.toast.side]:null,ball:d.ball}
 }
 function check(s){
   const side=i=>i===-1||i===0||i===1;
   return s==null||([0,1,2].includes(s.ball)&&Array.isArray(s.list)&&s.list.length<=10&&
     s.list.every(p=>Array.isArray(p)&&p.length===3&&Number.isFinite(p[0])&&Number.isFinite(p[1])&&valid(p[2]))&&
     Array.isArray(s.active)&&s.active.length<=30&&s.active.every(p=>Array.isArray(p)&&p.length===3&&valid(p[0])&&side(p[1])&&Number.isFinite(p[2]))&&
     (!s.notice||Array.isArray(s.notice)&&valid(s.notice[0])&&side(s.notice[1])))
 }
 function icon(ctx,id,x,y,w){
   const pic=window.BHArena?.image(all[id].url);
   if(pic?.naturalWidth)ctx.drawImage(pic,x-w/2,y-w/2,w,w)
 }
 function draw(ctx,s){
   if(!s.items||s.phase!=='play')return;
   ctx.save();
   for(const [x,y,id] of s.items.list)icon(ctx,id,x,y,100);
   const n=[0,0,0];
   for(const [id,t] of s.items.active){
     const i=++n[t+1],x=t<0?525+(i-(s.items.active.filter(b=>b[1]<0).length+1)/2)*35:t?975-i*38:75+i*38;
     icon(ctx,id,x,129,36)
   }
   ctx.restore()
 }
 function overlay(ctx,s,m){
   const it=s.items;if(!it||s.phase!=='play')return;
   ctx.save();
   for(const [id,t] of it.active){
     const tag=all[id].tag;
     if(tag==='Rain'){
        ctx.strokeStyle='#cbdffd80';ctx.lineWidth=1.7;ctx.beginPath();
        for(let i=0;i<95;i++){
          const y=(i*133.2+s.elapsed*620)%642,x=(i*227.7+y*.18)%1050;
          ctx.moveTo(x,y);ctx.lineTo(x+3,y+13)
        }
        ctx.stroke()
     }
   }
   if(it.notice){
     const [id,t]=it.notice;
     ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='800 22px BH,sans-serif';
     ctx.lineWidth=5;ctx.strokeStyle='#0b1e36';ctx.fillStyle=t===0?'#5dceff':t===1?'#ffb75e':'#fff700';
     const label=(t<0?'':(m.names[t]+' · '))+all[id].label;
     ctx.strokeText(label,525,171,408);ctx.fillText(label,525,171,408)
   }
   ctx.restore()
 }
 return {all,check,init,reset,tick,snapshot,draw,overlay}
})();

