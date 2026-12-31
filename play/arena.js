'use strict';
window.BHArena=(()=>{
 const D=BHData,images=new Map(), sounds=new Map(), colors=['#55c8ff','#ff9a51'],ink='#091b35',gold='#ffe04a',mint='#65f3cb';
 const canvas=document.querySelector('#canvas'),ctx=canvas.getContext('2d',{alpha:false});
 const cache=document.createElement('canvas'); cache.width=1050;cache.height=750;
 const layers=cache.getContext('2d',{alpha:false});
 let backKey='',audioCtx,voice=true,lastNoise=0;
 function image(url){
   if(!url)return null;
   if(!images.has(url)){const i=new Image();i.decoding='async';i.src=url;images.set(url,i)}
   const i=images.get(url);return i.complete&&i.naturalWidth?i:null;
 }
 function shirt(c,i){const kit=D.kits[c.kits[i]];return c.count===4&&c.keepers&&i%2===1?kit.keeper:kit.shirt}
 function stadium(c){return D.stadiums[c.stadium][c.day?'day':'night']}
 function preload(c){
   const urls=[stadium(c),D.balls[c.ball],...D.goals,...c.players.flatMap((id,i)=>{
     const p=D.players[id];return [p.head,shirt(c,i),p.goal,p.lose]
   })];
   return Promise.allSettled(urls.map(u=>{image(u);return images.get(u)?.decode()}))
 }
 function sound(on){
   voice=on;
   if(!on||!window.AudioContext)return;
   try{
     if(!audioCtx){
       audioCtx=new AudioContext();
       Object.entries(D.sounds).forEach(async ([k,url])=>{
         try{const ab=await (await fetch(url)).arrayBuffer();sounds.set(k,await audioCtx.decodeAudioData(ab))}catch{}
       });
     }
     if(audioCtx.state==='suspended')audioCtx.resume().catch(()=>{});
   }catch{}
 }
 function effect(event){
   const key=({start:'kickoff',kick:'kick',bar:'bounce',goal:'goal',header:'bounce',save:'bounce',end:'fulltime'})[event.type];
   if(!voice||!sounds.has(key))return;
   if(key==='bounce'||key==='kick'){if(performance.now()-lastNoise<125)return;lastNoise=performance.now()}
   const node=audioCtx.createBufferSource(),vol=audioCtx.createGain();vol.gain.value=key==='goal'?.43:key==='kick'?.5:.3;
   node.buffer=sounds.get(key);node.connect(vol).connect(audioCtx.destination);node.start()
 }
 function sprite(x,picture,cx,cy,w,h,flip=false){
   const pic=image(picture);if(!pic)return;
   x.save();x.translate(cx,cy);if(flip)x.scale(-1,1);x.drawImage(pic,-w/2,-h/2,w,h);x.restore()
 }
 function person(x,c,i,px,py,z=1,p={},emotion='head'){
   const side=+(i>=c.count/2),d=side?-1:1,body=py-36*z,head=D.players[c.players[i]];
   D.legs(x,px,body,z,d,p.fx,p.fy,side,false,p.k>.86);
   const keeper=c.keepers&&c.count===4&&i%2;
   sprite(x,shirt(c,i),px+d*z,body+10*z,(keeper?115:83)*z,41*z);
   const lean=(p.vx||0)*.00026;
   x.save();x.translate(px,body-24*z);x.rotate(lean);
   sprite(x,image(head[emotion])?head[emotion]:head.head,0,0,76*z,81*z,side===1);
   x.restore()
 }
 function preview(el,c,i){
   const x=el.getContext('2d');
   const paint=()=>{x.clearRect(0,0,320,320);person(x,c,i,160,303,c.count===4&&c.keepers&&i%2?2.64:2.92)};
   const jobs=[D.players[c.players[i]].head,shirt(c,i)].map(u=>{image(u);return images.get(u).decode()});
   paint();Promise.allSettled(jobs).then(paint)
 }
 function oval(x,cx,cy,a,b,color){x.beginPath();x.ellipse(cx,cy,a,b,0,0,Math.PI*2);x.fillStyle=color;x.fill()}
 function box(x,l,t,w,h,r,fill,stroke,line=2){
   x.beginPath();x.roundRect(l,t,w,h,r);x.fillStyle=fill;x.fill();if(stroke){x.strokeStyle=stroke;x.lineWidth=line;x.stroke()}
 }
 function label(text,x,y,size,fill='#fff',max=1000,normal=false){
   ctx.fillStyle=fill;ctx.font=`800 ${size}px ${normal?'BH,Barlow':'Barlow,BH'},"Microsoft Yahei",sans-serif`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(text,x,y,max)
 }
 function grass(x){
   for(let i=0;i<12;i++){x.fillStyle=i%2?'#238968':'#1b805c';x.fillRect(i*87.5,589,88,161)}
   const lines='#c5ffe6';x.lineWidth=5;x.strokeStyle=lines;
   x.beginPath();x.moveTo(0,593);x.lineTo(1050,593);x.moveTo(0,730);x.lineTo(1050,730);x.moveTo(525,593);x.lineTo(525,730);
   for(let i of [-1,1]){x.moveTo(525+i*321,593);x.lineTo(525+i*430,674);x.lineTo(525+i*520,674)}
   x.stroke();x.beginPath();x.ellipse(525,658,102,37,0,0,Math.PI*2);x.stroke();oval(x,525,657,6,3,lines)
 }
 function backdrop(c,g){
   const bg=stadium(c),code=[bg,g.l,g.y,c.cup].join('/');
   if(code===backKey)return;
   const layer=image(bg);layers.fillStyle='#163966';layers.fillRect(0,0,1050,750);
   if(layer)layers.drawImage(layer,0,0,1050,750);
   grass(layers);
   if(c.cup){
     const cup=D.cups[c.cup]||D.cups.league;
     layers.globalAlpha=.52;sprite(layers,cup,525,653,c.cup==='world'?29:36,53);layers.globalAlpha=1;
   }
   const scale=(650-g.y)/210;
   for(let i=0;i<2;i++){
     const goal=image(D.goals[i]);
     if(goal)layers.drawImage(goal,(i?g.r:g.l)-(i?51.71:161.29)*scale,650-224*scale,213*scale,250*scale)
   }
   const sky=layers.createLinearGradient(0,0,0,150);
   sky.addColorStop(0,'#06152eee');sky.addColorStop(1,'#06152e00');layers.fillStyle=sky;layers.fillRect(0,0,1050,150);
   if(layer&&D.goals.every(image)&&(!c.cup||image(D.cups[c.cup])))backKey=code
 }
 function time(t){const s=Math.max(0,Math.ceil(t));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
 function board(c,s,m){
   const z=s.z;
   box(ctx,387,22,276,86,16,ink,mint);
   const title=m.title||({race:'抢分赛 · 先得 '+c.target+' 球',time:'计时赛',penalty:'点球大战',golden:'金球决胜',free:'自由赛'})[c.mode];
   const clock=s.pk?('第 '+s.pk.round+' 轮'):time(s.time);
   label(title,525,43,20,mint,254,true);
   label(clock,525,79,s.pk?33:42,c.mode==='time'&&s.time<=10?'#ff855a':gold,234);
   [0,1].forEach(i=>{
     const l=i?687:101,col=colors[i];
     box(ctx,l,22,262,86,16,i?'#361f27f2':'#133153f2',col);
     const k=c.kits[i*c.count/2],team=D.kits[k];
     box(ctx,l+(i?240:14),41,8,48,4,team.colors[0]);box(ctx,l+(i?240:14),65,8,24,[0,0,4,4],team.colors[1]);
     label(m.names[i],l+(i?169:94),54,25,'#fff',132,true);
     label(c.labels?team.nick:(i?'橙队':'蓝队'),l+(i?169:94),84,20,col,120);
     label(s.score[i],l+(i?50:212),65,60,'#fff',75);
   });
   const w=980/c.count,h=54;
   for(let i=0;i<c.count;i++){
     const side=+(i>=c.count/2),p=s.players[i],l=35+w*i;
     const col=colors[side],b=c.bots[i]?'CPU':'P'+(i+1),pid=D.players[c.players[i]],me=m.online&&i===m.slot;
     box(ctx,l+3,678,w-6,h,11,side?'#272636':'#102f4b',me?gold:col,me?3:2);
     box(ctx,l+12,687,51,36,7,me?gold:col);label(me?'我':b,l+37,705,b==='CPU'?20:23,ink);
     label(pid.zh,l+(w+60)/2,695,19,'white',w-85,true);
     label(m.hints[i],l+(w+60)/2,717,16,col,w-85,true)
   }
 }
 function draw(s,m,echo=false){
   const c=m.c,g=s.g,z=s.z;
   backdrop(c,g);ctx.drawImage(cache,0,0);
   const b=s.ball;
   const shade=(x,y,r)=>oval(ctx,x,650,r*Math.max(.45,1-(650-y)/840),4.8,'#06173466');
   shade(b.x,b.y,b.r*1.1);
   for(const p of s.players)if(!p.hide)shade(p.x,p.y,44*z);
   s.players.forEach((p,i)=>{
     if(p.hide)return;
     const side=+(i>=c.count/2),me=m.online&&m.slot===i;
     person(ctx,c,i,p.x,p.y,z,p,s.phase==='goal'?(s.last===side?'goal':'lose'):'head');
     const text=me?'我':(c.bots[i]?'C':'P')+(i+1),cx=Math.min(1022,Math.max(28,p.x)),cy=p.y-128*z;
     const bg=me?gold:colors[side];
     box(ctx,cx-22,cy-14,44,27,7,bg,ink,2);
     ctx.beginPath();ctx.moveTo(cx-6,cy+12);ctx.lineTo(cx,cy+19);ctx.lineTo(cx+6,cy+12);ctx.fillStyle=bg;ctx.fill();
     label(text,cx,cy,19,ink)
   });
   if(Math.hypot(b.vx,b.vy)>610){
     ctx.save();ctx.strokeStyle='#ffe66999';ctx.lineCap='round';ctx.lineWidth=b.r*.8;
     ctx.beginPath();ctx.moveTo(b.x,b.y);ctx.lineTo(b.x-b.vx*.053,b.y-b.vy*.053);ctx.stroke();ctx.restore()
   }
   ctx.save();ctx.translate(b.x,b.y);ctx.rotate(b.a);sprite(ctx,D.balls[c.ball],0,0,2.08*b.r,2.08*b.r);ctx.restore();
   board(c,s,m);
   if(s.pk){
     s.pk.list.forEach((rounds,side)=>{
       const window=rounds.slice(-5),x=side?760:200;
       for(let i=0;i<5;i++){const value=window[i];oval(ctx,x+i*22,126,8,8,value==null?'#162b4a':Number(value)?mint:'#ff7968')}
     });
     const mine=s.pk.kicker,role='P'+(mine+1)+' 主罚';
     box(ctx,336,153,378,39,12,ink);label(role+'   ·   助跑射门 / 跳跃扑救',525,173,18,colors[s.pk.side],358,true);
   }
   let msg='',sub='',color=gold;
   if(echo){msg='进球回放';color=mint}
   else if(s.phase==='ready'){msg=s.pk?'准备罚球':s.elapsed===0?'准备开球':'重新开球';color='#fff'}
   else if(s.phase==='goal'){
     msg=s.pk?.result==='miss'?'未进球':'GOAL!';sub=s.last>=0&&msg==='GOAL!'?m.names[s.last]+' 进球！':'';color=s.last>=0?colors[s.last]:gold;
     if(msg==='GOAL!'){
       const t=Math.max(0,2-s.timer);for(let i=0;i<68;i++){const f=(t*180*(1+i%7/8)+i*61)%620;ctx.fillStyle=[mint,gold,'#fff',color][i%4];ctx.fillRect((i*83+Math.sin(t*4+i)*39+1050)%1050,f,4+i%4,6+i%6)}
     }
   }
   if(msg){
     const big=msg==='GOAL!',y=s.pk?250:204;
     ctx.save();ctx.shadowColor='#0009';ctx.shadowBlur=14;
     box(ctx,375,y-33,300,big?112:65,18,'#081a35e8',color);label(msg,525,y+(big?7:0),big?70:33,color,270);
     if(sub)label(sub,525,y+56,24,'#fff',260,true);
     ctx.restore()
   }
 }
 return {image,stadium,preload,preview,draw,sound,effect,time,colors};
})();

