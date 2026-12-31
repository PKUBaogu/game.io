'use strict';
/* Native V8.0 playfield. All geometry is in the same 1050 x 750 units as
   Environment, FieldArt, PlayerArt, TeamPlay and Timing on the desktop. */
window.BHArena=(()=>{
 const D=BHData,images=new Map(),sounds=new Map();
 const colors=['#57c3ff','#ff9d4f'],navy='#0b1e36',rim='#7396ad',mint='#5cefbb',gold='#ffdd4b',yellow='#fff700',white='#f9fcff',red='#ff9ba6';
 const canvas=document.querySelector('#canvas'),ctx=canvas.getContext('2d',{alpha:false});
 const cache=document.createElement('canvas');cache.width=1050;cache.height=750;
 const layers=cache.getContext('2d',{alpha:false});
 const asset=n=>'assets/field/'+n+'.webp';
 const clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
 const rnd=Math.round,PI=Math.PI;
 const palettes=new Map(),bright=new Map();
 const bytes=hex=>[1,3,5].map(i=>parseInt(hex.substr(i,2),16));
 const rgb=a=>'#'+a.map(v=>clamp(rnd(v),0,255).toString(16).padStart(2,'0')).join('');
 function mix(a,b,t){
    const key=a+b+t;
    if(palettes.has(key))return palettes.get(key);
    const right=bytes(b),result=rgb(bytes(a).map((k,i)=>k*(1-t)+right[i]*t));
    if(palettes.size<1024)palettes.set(key,result);
    return result
 }
 function accent(col){
   if(bright.has(col))return bright.get(col);
   const light=([r,g,b])=>r*.25+g*.64+b*.11;
   const pixel=bytes(col),y=light(pixel);if(y>=164)return col;
   const factor=Math.min(164/Math.max(y,1),255/Math.max(1,...pixel));
   const next=pixel.map(v=>rnd(v*factor)),y2=light(next);
   const result=mix(rgb(next),white,Math.max(0,(164-y2)/(255-y2)));
   bright.set(col,result);return result
 }
 // The original custom players have separate photos for the right side.
 // Chin / shirt collar offsets are measured from their source alpha masks.
 const geo={"chin":[64,63,62,63,65,64,58,64,65,45,67,61,50,56,53,67,61,58,65,65,64,61,63,63,64,63,62,61,59,65,64,62,61,63,59,61,60,61,64,64,64,62,64,65,64,62,64,58,64,62,63,64,65,65,62,64,65,63,64,62,65,62,64,62,64,63,63,64,62,62,62,61,61,61,59,63,63,64,63,63,63,62,61,61,64,63,64,63,61,61,64,61,62,63,63,62,60,52,63,63,64,64,57,62,63,56,62,63,63,61,61,60,60,63,62,64,63,64,64,64,64,65,64,60,62,63,63,63,63,64,62,63,62,63,63,63,63,63,61,62,61,63,64,64,63,64,64,62,64,65,64,63,64,64,63,65,64,64,64,64,62,64,63,64,63,63],"right":[64,63,62,63,65,64,58,64,65,45,67,61,50,56,53,67,61,58,65],"collar":[-33,-35,-35,-35,-35,-34,-35,-35,-34,-35,-35,-32,-32,-35,-35,-35,-36,-34,-35,-30,-35,-35,-35,-35,-35,-34,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-36,-35,-35,-35,-35,-35,-34,-35,-35,-35,-35,-33,-35,-35,-29,-35,-34,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-40,-40,-30,-31,-35,-35,-36,-35,-35,-36,-35,-35,-35,-35,-35,-35,-35,-33,-35,-35,-33,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-35,-32],"variants":[0,1,2,3,4,6,7,10,11,12,15,16,17]};
 const expressionChin=[[30,30,29,29,30,30,27,30,31,21,31,29,24,27,25,31,28,27,31,30,30,28,29,29,30,30,29,28,27,30,30,29,29,29,27,28,28,28,30,30,30,29,30,30,30,29,30,27,30,29,29,30,31,30,29,30,30,29,30,29,30,29,30,29,30,30,29,30,29,29,29,28,28,28,27,30,29,30,29,29,29,29,28,28,30,30,30,29,28,28,30,28,29,29,29,28,28,24,29,29,30,30,26,29,30,26,29,29,29,28,28,27,28,30,29,30,29,30,30,30,30,31,30,28,29,29,30,29,29,30,29,30,29,29,29,29,29,29,28,28,28,29,30,30,29,30,30,29,30,30,30,29,30,30,29,30,30,30,30,30,29,30,29,30,29,29],[28,28,30,30,30,30,28,31,29,18,26,28,29,15,24,31,29,29,29,25,20,29,16,30,29,29,29,30,30,27,29,29,30,29,30,30,29,30,30,30,30,29,31,25,30,29,30,27,29,30,29,30,30,29,30,30,24,30,24,31,31,29,28,26,30,31,29,27,29,30,29,30,29,30,28,27,29,30,28,30,28,29,28,30,30,28,30,30,28,30,29,28,30,30,30,29,30,27,27,30,27,27,27,30,28,22,29,30,28,29,28,29,19,29,29,30,30,29,30,30,30,30,30,28,30,30,30,29,28,30,30,27,27,26,26,29,30,29,30,30,26,29,27,30,30,29,28,30,29,27,30,27,26,28,29,28,30,30,28,30,28,28,26,27,30,27],[28,30,29,29,27,31,30,31,30,30,28,28,27,25,30,29,28,30,31,30,27,26,29,27,29,30,28,30,25,30,29,29,30,30,27,25,26,29,29,30,30,28,22,29,30,30,30,29,30,29,28,29,29,25,30,30,29,16,29,25,29,29,28,26,29,31,28,30,29,29,29,29,28,30,30,29,30,28,29,29,28,28,29,29,27,29,29,28,30,29,28,27,30,29,30,29,29,25,28,27,30,28,29,30,30,23,30,29,29,30,30,30,30,26,28,30,30,30,31,29,27,30,27,24,30,30,30,30,30,28,24,30,27,29,29,30,30,30,28,30,30,29,28,29,29,29,31,30,30,31,30,30,30,30,25,29,30,29,28,29,30,30,28,30,30,29]];
 const side=(c,i)=>+(i>=c.count/2);
 const shirtId=(c,i)=>D.kits[c.kits[i]];
 const faceId=(c,i)=>D.players[c.players[i]];
 const asKit=(c,i)=>(c.shirtNames||c.labels)?shirtId(c,i):faceId(c,i);
 const role=(c,i)=>!!(c.count===4&&i%2&&(c.keepers||c.mode==='penalty'));
 const shirt=(c,i,keeper=role(c,i))=>shirtId(c,i)[keeper?'keeper':'shirt'];
 const mirror=(c,i)=>side(c,i)&&!geo.variants.includes(c.players[i]);
 const face=(c,i,k=0)=>side(c,i)&&!mirror(c,i)?asset('r'+String(c.players[i]).padStart(3,'0')+'-'+k):faceId(c,i)[['head','goal','lose'][k]];
 const team=(c,n)=>c.count===4&&!c.labels?[colors[c.swapped?1-n:n],white]:asKit(c,n*c.count/2).colors;
 const stageId=c=>c.stadium===3?1:c.stadium===4?9:3+2*c.stadium;
 const stadium=c=>D.stadiums[c.stadium]?.[c.day?'day':'night']||asset((c.stadium===4?'final':'old')+(c.day?'-day':'-night'));
 function time(t){const s=Math.max(0,Math.ceil(t));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
 let backKey='',audioCtx,voice=true,lastNoise=0;
 function image(url){
   if(!url)return null;
   if(!images.has(url)){const im=new Image();im.decoding='async';im.src=url;images.set(url,im)}
   const im=images.get(url);return im.complete&&im.naturalWidth?im:null;
 }
 function preload(c){
   const urls=[stadium(c),...D.balls,...D.goals,asset('role0'),asset('role1'),asset('home')];
   if(c.cup)urls.push(D.cups[c.cup],asset(c.cup),asset('flash'),stadium({...c,stadium:4}));
   if(c.items?.length!==0)urls.push(asset('moon'),asset('ice'),asset('freeze'));
   c.players.forEach((_,i)=>{
     urls.push(face(c,i),shirt(c,i),face(c,i,1),face(c,i,2));
     if(c.mode==='penalty')urls.push(shirt(c,i,true))
   });
   return Promise.allSettled([...new Set(urls)].map(u=>{image(u);return images.get(u)?.decode?.()}))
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
   const t=history.get(window.G?.match);
   if(t&&['kick','header','start'].includes(event.type)){
     t.power=event.type==='kick'?event.side:-1;t.until=event.t+.85;
   }
   const key=({start:'kickoff',kick:'kick',bar:'bounce',goal:'goal',header:'bounce',save:'bounce',end:'fulltime'})[event.type];
   if(!voice||!sounds.has(key))return;
   if(key==='bounce'||key==='kick'){if(performance.now()-lastNoise<125)return;lastNoise=performance.now()}
   const node=audioCtx.createBufferSource(),vol=audioCtx.createGain();vol.gain.value=key==='goal'?.43:key==='kick'?.5:.3;
   node.buffer=sounds.get(key);node.connect(vol).connect(audioCtx.destination);node.start()
 }
 function sprite(x,url,cx,cy,w,h,flip=false){
   const pic=image(url);if(!pic)return;
   if(flip){x.save();x.translate(cx,cy);x.scale(-1,1);x.drawImage(pic,-w/2,-h/2,w,h);x.restore()}
   else x.drawImage(pic,cx-w/2,cy-h/2,w,h)
 }
 function oval(x,cx,cy,a,b,color,border=null,line=2){
   x.beginPath();x.ellipse(cx,cy,Math.max(.1,a),Math.max(.1,b),0,0,PI*2);
   if(color){x.fillStyle=color;x.fill()}if(border){x.strokeStyle=border;x.lineWidth=line;x.stroke()}
 }
 function box(x,l,t,w,h,r,fill=navy,stroke=null,line=2){
   const inset=stroke?line/2:0;
   x.beginPath();x.roundRect(l+inset,t+inset,w-2*inset,h-2*inset,Math.max(0,r-inset));
   if(fill){x.fillStyle=fill;x.fill()}if(stroke){x.strokeStyle=stroke;x.lineWidth=line;x.stroke()}
 }
 function line(x,a,b,c,d,col,width=2){
   x.beginPath();x.moveTo(a,b);x.lineTo(c,d);x.strokeStyle=col;x.lineWidth=width;x.stroke()
 }
 const tr=(zh,en)=>window.G?.lang==='en'?en:zh;
 let altFont=false;
 const nameAt=(c,i)=>tr(asKit(c,i).zh,asKit(c,i).name);
 const badgeSlot=(c,i)=>c.swapped?(i+c.count/2)%c.count:i;
 function font(t,size){
   const ascii=/^[\x00-\x7f]*$/.test(t);
   if(!ascii&&altFont)return '400 '+Math.max(1,rnd(size*.89))+'px ZQ,BH,sans-serif';
   return '800 '+Math.max(1,rnd(size*(ascii?.88:.79)))+'px BH,Barlow,"Microsoft Yahei",sans-serif'
 }
 function measure(x,t,size){x.font=font(t,size);return x.measureText(t).width}
 function label(x,t,cx,cy,size,color=white,limit=1000){
   const w=measure(x,t,size);if(w>limit)x.font=font(t,size*limit/w);
   x.textAlign='center';x.textBaseline='middle';x.fillStyle=color;
   x.fillText(t,rnd(cx),rnd(cy+Math.min(1,limit/(w||1))*size*.072),limit)
 }
 function neck(x,cx,top,bottom,r){
   if(bottom<top)return;
   for(const [ink,inset,offset] of [['#0b0e18',0,0],['#bad0de',r*.21,0],['#f9fdff',r*.32,-r*.11]]){
     const w=r-inset,h=cx+offset,mid=(top+bottom)/2;
     x.beginPath();x.arc(h,top,w,PI,2*PI);
     x.quadraticCurveTo(h+w-r*.33,mid,h+w,bottom);
     x.arc(h,bottom,w,0,PI);x.quadraticCurveTo(h-w+r*.33,mid,h-w,top);
     x.closePath();x.fillStyle=ink;x.fill()
   }
 }
 function lineup(x,c,i,px,ground,scale=1.5){
   const keeper=role(c,i),id=c.players[i],theme=c.count===4?colors[side(c,i)]:accent(asKit(c,i).colors[0]);
   const shirtY=ground-rnd(28*scale),headY=shirtY-rnd(100*scale/1.5);
   oval(x,px,ground+.5,69,6.5,navy,theme,2);
   neck(x,px,headY+geo.chin[id]*scale/1.5,shirtY+geo.collar[c.kits[i]]*scale/1.5,scale*(keeper?9.6:8.6));
   sprite(x,face(c,i),px,headY,rnd(80*scale),rnd(90*scale),mirror(c,i));
   sprite(x,shirt(c,i),px,shirtY,rnd((keeper?99.36:72)*scale),rnd(58*scale))
 }
 function person(x,c,i,px,py,z=1,p={},emotion=0,keeper=role(c,i),buffs=null){
   const team=side(c,i),d=team?-1:1,body=py-36*z;
   const hurt=buffs?.has('Disable');
   if(buffs?.has('Speed')&&Math.abs(p.vx)>34){
     const step=-Math.sign(p.vx)*z;
     [34,57,40].forEach((len,k)=>line(x,px+step*36,py-(28+k*15)*z,px+step*(36+len),py-(28+k*15)*z,gold,4))
   }
   if(buffs?.has('Jump')&&p.vy< -34){
     [16,27,16].forEach((len,k)=>line(x,px+(k-1)*14,py+4,px+(k-1)*14,py+len,gold,3))
   }
   D.legs(x,px,body,z,d,p.fx,p.fy,c.swapped?1-team:team,!!hurt,!!buffs?.has('Powershoot'));
   const url=face(c,i,emotion);
   sprite(x,shirt(c,i,keeper),rnd(px+d*z),rnd(body+10*z),rnd((keeper?114.26:82.8)*z),rnd(41.18*z));
   sprite(x,image(url)?url:face(c,i),rnd(px),rnd(body-24*z),rnd(76*z),rnd(81*z),mirror(c,i))
   if(buffs?.has('Freeze'))sprite(x,asset('freeze'),px,body-24*z,96*z,110*z);
   if(hurt){
     oval(x,p.fx,p.fy,16*z,16*z,null,'#ff4842',4);
     line(x,p.fx-10*z,p.fy-10*z,p.fx+10*z,p.fy+10*z,'#ff4842',4)
   }
 }
 function preview(el,c,i){
   const x=el.getContext('2d');
   const paint=()=>{x.clearRect(0,0,el.width,el.height);lineup(x,c,i,el.width/2,el.height-12,Math.min(el.width*.009,el.height/151))};
   const jobs=[face(c,i),shirt(c,i)].map(u=>{image(u);return images.get(u).decode?.()});
   paint();Promise.allSettled(jobs).then(paint)
 }
 // HomeCrowd's perspective anchors. Draw only on the stands, leaving the aisles clear.
 const tiers={"1":[[[[0,477,518],[135,464,522],[245,447,522],[332,443,522],[655,441,523],[769,437,522],[940,446,521],[1018,434,476]],[[217,192,15],[295,269,12],[368,348,13],[438,431,9],[610,621,12],[679,694,13],[748,780,12],[834,867,12],[864,895,12]]]],"2":[[[[0,398,433],[139,430,461],[264,454,489],[396,471,505],[525,479,508],[654,471,505],[786,454,489],[911,430,461],[1050,398,433]],[[254,233,7],[398,387,6],[625,632,6],[783,806,7]]],[[[0,485,560],[173,508,564],[283,521,566],[420,531,567],[525,533,567],[630,531,567],[767,521,566],[877,508,564],[1050,485,560]],[[281,261,7],[404,394,6],[622,631,6],[778,796,7]]]],"3":[[[[0,535,606],[59,548,606],[132,581,606],[150,566,606],[159,555,606],[525,555,606],[891,555,606],[900,566,606],[918,581,606],[991,548,606],[1050,535,606]],[[54,54,6],[112,112,5],[135,135,7],[239,215,14],[244,244,5],[389,374,15],[395,395,5],[657,657,5],[663,678,15],[807,807,5],[814,836,14],[916,916,7],[938,938,5],[995,995,6]]]],"4":[[[[0,517,601],[57,531,601],[134,553,601],[525,554,601],[916,553,601],[993,531,601],[1050,517,601]],[[3,49,13],[116,116,4],[172,153,16],[201,201,4],[316,299,14],[411,411,5],[450,441,14],[597,607,14],[642,642,4],[733,752,14],[850,850,4],[874,897,15],[935,935,4],[1044,994,13]]]],"5":[[[[0,412,468],[129,438,487],[254,451,500],[384,458,507],[525,461,509],[666,458,507],[796,451,500],[921,438,487],[1050,412,468]],[[13,65,12],[180,220,12],[337,370,12],[525,525,11],[713,680,12],[870,830,12],[1037,985,12]]],[[[0,518,588],[139,534,589],[266,540,589],[525,544,589],[784,540,589],[911,534,589],[1050,518,588]],[[99,125,7],[244,268,6],[399,412,5],[524,524,5],[652,637,5],[807,783,6],[947,923,7]]]],"6":[[[[0,438,478],[132,455,496],[255,468,508],[393,476,515],[525,478,516],[657,476,515],[795,468,508],[918,455,496],[1050,438,478]],[[139,168,8],[292,322,9],[439,445,8],[611,606,8],[757,726,9],[906,879,8]]],[[[0,512,548],[116,526,556],[268,535,560],[525,539,562],[782,535,560],[934,526,556],[1050,512,548]],[[81,101,10],[259,277,10],[439,445,8],[610,606,8],[795,775,10],[967,947,10]]],[[[0,559,606],[135,567,606],[281,571,606],[525,574,606],[769,571,606],[915,567,606],[1050,559,606]],[]]],"7":[[[[0,448,522],[111,466,533],[255,474,535],[525,474,535],[795,474,535],[939,466,533],[1050,448,522]],[[5,69,12],[216,166,15],[283,248,15],[377,354,15],[461,450,15],[589,599,15],[672,694,15],[764,802,15],[838,886,14],[1045,980,12]]],[[[0,557,595],[170,564,595],[525,565,595],[880,564,595],[1050,557,595]],[[133,145,7],[288,307,7],[447,435,9],[603,615,9],[761,743,7],[917,905,7]]]],"8":[[[[0,461,506],[103,484,522],[241,498,534],[375,504,537],[525,505,539],[675,504,537],[809,498,534],[947,484,522],[1050,461,506]],[[69,89,7],[195,210,7],[333,343,7],[455,457,6],[592,590,6],[717,707,7],[855,840,7],[981,961,7]]],[[[0,533,591],[118,548,592],[244,555,593],[525,558,593],[806,555,593],[932,548,592],[1050,533,591]],[]]]};
 function crowd(x,id,palette){
   if(!palette||!tiers[id])return;
   let state=32431+id;
   const rand=()=>((state=Math.imul(1664525,state)+1013904223>>>0)/4294967296);
   x.save();x.globalAlpha=.86;
   for(const [rows,aisles] of tiers[id]){
     const count=Math.ceil(Math.max(...rows.map(([a,t,b])=>b-t))/6);
     for(let row=0;row<count;row++){
       const u=(row+.6)/count;
       let j=1;
       for(let a=rows[0][0]+(row%2)*2;a<rows.at(-1)[0];a+=4.6){
         if(aisles.some(([start,end,width])=>Math.abs(a-(start+u*(end-start)))<width/2))continue;
         while(rows[j][0]<a)j++;
         const [x0,t0,b0]=rows[j-1],[x1,t1,b1]=rows[j],k=(a-x0)/(x1-x0);
         const y=rnd((t0+(t1-t0)*k)*(1-u)+(b0+(b1-b0)*k)*u+rand()*1.8),l=rnd(a+rand());
         x.fillStyle=rand()<.13?white:palette[+(rand()<.28)];
         x.fillRect(l-2,y,4,4);
         x.fillStyle=rand()<.42?'#f0bf9c':navy;x.fillRect(l-1,y-2,2,2);
         if(rand()<.2){x.fillStyle=palette[+(rand()>.5)];x.fillRect(l-3,y-4,6,1)}
       }
     }
   }
   x.restore()
 }
 function sky(x,c,bg){
   const id=stageId(c)+(c.day?0:1),img=image(bg),final=id>8;
   x.fillStyle='#163966';x.fillRect(0,0,1050,750);
   if(img)x.drawImage(img,0,0,img.naturalWidth,img.naturalHeight*607/750,0,0,1050,590);
   if(c.homeAdvantage&&[1,2].includes(c.homeSide)){
     x.save();x.scale(1,590/607);crowd(x,id,team(c,c.homeSide-1));x.restore()
   }
   x.save();x.globalCompositeOperation='multiply';
   x.fillStyle=final?'#dce3ea':id===1?'#c4d6eb':id===2?'#6486b5':c.day?'#a2b9ca':'#bcd5ef';x.fillRect(0,0,1050,590);x.restore();
   const shade=x.createLinearGradient(0,0,0,590);
   for(let k=0;k<=16;k++)shade.addColorStop(k/16,'rgba(11,30,54,'+(((final?92:160)*(1-k/16)**2+18)/255)+')');
   x.fillStyle=shade;x.fillRect(0,0,1050,590)
 }
 function grass(x,post,cup,moon){
   if(!moon){
     x.fillStyle='#228660';x.fillRect(0,590,1050,160);
     x.fillStyle='#25936b';for(let i=0;i<12;i+=2)x.fillRect(rnd(i*87.5),590,rnd((i+1)*87.5)-rnd(i*87.5),160)
   }
   const slope=73/52,base=Math.min(722,650+Math.floor((post-6)/slope)),inset=rnd(post+57*slope),front=rnd(post-(base-650)*slope);
   const ink=moon?'#bdf2ff':'#c7f0d5',thick=post>125?7:5,mid=Math.floor((593+base)/2);
   x.strokeStyle=ink;x.lineWidth=thick;x.lineJoin='bevel';
   x.beginPath();x.moveTo(inset,593);x.lineTo(1050-inset,593);x.lineTo(1050-front,base);x.lineTo(front,base);x.closePath();x.stroke();
   if(cup){
     sprite(x,asset(cup),525,mid,212,77);
     line(x,525,593,525,mid-36,ink,thick-1);line(x,525,mid+36,525,base,ink,thick-1)
   }else line(x,525,593,525,base,ink,thick-1);
   oval(x,525,mid,106-(thick-1)/2,38.5-(thick-1)/2,null,ink,thick-1)
 }
 function boundaries(x,layout,preview){
   x.fillStyle=navy;x.fillRect(0,0,10,650);x.fillRect(1040,0,10,650);
   if(layout===15)return;
   const top=10+(layout===14&&!preview?192:0);
   x.fillRect(0,0,1050,top);if(preview)return;
   for(let j of [0,1]){
     const edge=j?1040:10;
     x.beginPath();x.moveTo(edge,top);x.lineTo(edge,top+150);x.lineTo(j?890:160,top);x.closePath();x.fill()
   }
   const [points,rails]=window.BHEngine?.layouts?.[layout]||[[],[]];
   for(let [a,b,r] of points)oval(x,a,b,r,r,navy);
   x.save();x.lineCap='round';
   for(let [a,b,c,d,r] of rails)line(x,a,b,c,d,navy,2*r);
   x.restore()
 }
 function backdrop(c,g,preview=false,cup=null,buffs=null){
   const moon=buffs?.has('Moonwalk'),ice=buffs?.has('Slippery');
   const bg=moon?asset('moon'):stadium(c),key=[bg,ice,g.l,g.r,g.y,g.y2,cup,preview,c.obstacle,c.homeSide,c.homeAdvantage,c.players,c.kits,c.shirtNames].join('/');
   if(key===backKey)return;
   backKey='';
   if(moon&&image(bg))layers.drawImage(image(bg),0,0);
   else sky(layers,c,stadium(c));
   grass(layers,g.l,cup,moon);
   if(ice)sprite(layers,asset('ice'),525,670,1050,160);
   boundaries(layers,c.obstacle,preview);
   for(let i=0;i<2;i++){
     const goal=image(D.goals[i]),top=i?g.y2??g.y:g.y,scale=(650-top)/210;
     // The seam sits 26.288 px behind the post, independently of goal size.
     const seam=rnd((i?g.r:g.l)+(i?1:-1)*(67-29*73/52)*scale);
     if(goal)layers.drawImage(goal,seam-rnd((i?78:135)*scale),Math.ceil(top-14*scale),rnd(213*scale),rnd(250*scale))
   }
   if(image(bg)&&D.goals.every(u=>image(u))&&(!cup||image(asset(cup)))&&(!ice||image(asset('ice'))))backKey=key
 }
 function badge(x,text,cx,cy,h,width,col){
   if(text==='P1'||text==='P2'){
     box(x,cx-width/2,cy-h/2,width,h,Math.min(8,h/4),text==='P1'?mint:red);
     label(x,text,cx,cy,h-2,navy,width-4)
   }else label(x,text,cx,cy,h-3,col,width)
 }
 function roleName(x,t,cx,cy,size,col,width,keeper){
   const extent=Math.min(size+1,Math.max(17,Math.floor(width/5)),27),gap=extent<=19?4:6;
   const max=width-extent-gap,tw=Math.min(max,measure(x,t,size));
   sprite(x,asset('role'+(+keeper)),cx-(tw+gap)/2,cy,extent,extent);
   label(x,t,cx+(extent+gap)/2,cy,size,col,max)
 }
 function who(c,i){
   if(!c.labels)return 'P'+(badgeSlot(c,i)+1);
   if(c.count===2)return c.bots[i]?'CPU':'P1';
   if(i>=2)return 'C'+(i-1);
   return c.bots[i]?'CPU':'P'+(i+1)
 }
 function soloCards(x,c,positions,pk=null){
   const cards=positions.map((px,i)=>{
     const item=asKit(c,i),[primary,secondary]=item.colors;
     const name=c.labels?.[i]||nameAt(c,i),id=who(c,i),single=id==='CPU'&&!pk;
     const text=single?'CPU  '+name:name,w=Math.min(single?184:147,measure(x,text,20));
     const title=single?0:pk?61:37;
     return {px,primary,secondary,text,id,title,w,length:w+title+22}
   });
   const half=Math.max(...cards.map(v=>v.length))/2+3,gap=2*half+6;
   const ordered=cards.slice().sort((a,b)=>a.px-b.px),[a,b]=ordered;
   a.px=Math.max(half,a.px);b.px=Math.min(1050-half,b.px);
   if(b.px-a.px<gap){
     const mid=clamp((positions[0]+positions[1])/2,half+gap/2,1050-half-gap/2);
     a.px=mid-gap/2;b.px=mid+gap/2
   }
   cards.forEach(({px,primary,secondary,text,id,title,w,length},i)=>{
     const left=rnd(px-length/2),y=690;
     box(x,left,y-16,length,32,10,mix(navy,primary,.22),accent(primary));
     if(primary!==secondary)bar(x,left+5,y-11,4,22,[primary,secondary]);
     if(title)badge(x,id,left+27,y,20,32,white);
     if(pk)sprite(x,asset('role'+(+(pk.keeper===i))),left+58,y,20,20);
     label(x,text,left+11+title+w/2,y,20,white,w)
   })
 }
 function pregame(el,c){
   const x=el.getContext('2d'),four=c.count===4;
   const scale=n=>four?(n<1?1:n>1?1.5:1.25):n;
   const z=1/scale(c.pitch||1),l=10+rnd(115*z);
   const g={l,r:1050-l,y:650-210*z*scale(c.goalLeft||c.goal||1),y2:650-210*z*scale(c.goalRight||c.goal||1)};
   const pos=four?(role(c,1)?[370,g.l,680,g.r]:[205,370,680,845]):[225,825];
   const paint=()=>{
     if(el._pitchConfig!==c)return;
     altFont=c.font==='ZQ';
     x.save();x.scale(el.width/1050,el.height/750);backdrop(c,g,true);x.drawImage(cache,0,0);
     pos.forEach((px,i)=>{
       oval(x,px,650,40*z,4.5,'#16534a');
       person(x,c,i,px,650,z,{fx:px+(side(c,i)?-34:34)*z,fy:650-7.1*z})
     });
     if(four)pos.forEach((px,i)=>{
        const col=colors[side(c,i)];
        box(x,px-68,670,136,40,12,mix(navy,col,.12),col);box(x,px-62,677,34,26,7,col);
        label(x,who(c,i),px-45,690,21,navy);
        roleName(x,nameAt(c,i),px+18,690,22,white,85,role(c,i))
     });else soloCards(x,c,pos);
     x.restore()
   };
   el._pitchConfig=c;paint();return preload(c).then(paint)
 }
 function bar(x,l,t,w,h,pair){
   box(x,l,t,w,h,w/2,pair[0]);
   if(pair[0]!==pair[1]){x.beginPath();x.roundRect(l,t+h/2,w,h/2,[0,0,w/2,w/2]);x.fillStyle=pair[1];x.fill()}
 }
 function message(text,y){
   const w=Math.min(475,measure(ctx,text,27)+44);
   box(ctx,525-w/2,y-22,w,44,13);label(ctx,text,525,y,27,yellow,w-22)
 }
 function playerCards(c,s,m){
   if(c.count===2)return soloCards(ctx,c,s.players.map(p=>p.x),s.pk);
   const tags=[],tactics=tr(['拦截','争顶','反击','高压','劲射','随机'],['Block','Aerial','Counter','Press','Strike','Random']);
   for(let i=0,visible=0;i<4;i++){
     const p=s.players[i];if(p.hide)continue;
     const id=who(c,i),n=side(c,i),col=accent(team(c,n)[0]);
     const cx=s.pk?[263,787][visible++]:[144,389,661,906][i];
     const keeper=role(c,i),me=m.online&&m.slot===i;
     box(ctx,cx-117,673,234,58,12,mix(navy,col,.10),me?gold:col);
     box(ctx,cx-109,681,48,42,9,col);
     label(ctx,id,cx-85,keeper?694:702,keeper?23:26,navy,44);
     if(keeper)label(ctx,tr('门将','GK'),cx-85,713,15,navy,44);
     roleName(ctx,nameAt(c,i),cx+26,691,22,white,157,keeper);
     const order=m.controls?.[i]?.map(k=>window.G?.keyName?.(k)??k);
     const plan=m.engine?.styles?.[i]??c.styles?.[i]??5;
     const hint=c.bots[i]?'CPU  ·  '+(tactics[plan]||tactics[5]):order?
       (keeper?order[2]:order[2]+'   '+order[0]+'   '+order[1])+'   /   '+order[3]:tr('在线','Online');
     label(ctx,hint,cx+26,714,19,col,157);
     const z=unit(p,s),tx=clamp(rnd(p.x),29,1021);
     let ty=Math.max(20,rnd(p.y-111*z-13));
     const collides=()=>tags.some(([x,y])=>Math.abs(x-tx)<43&&Math.abs(y-ty)<25);
     while(collides())ty-=27;
     if(ty<15){ty=15;while(collides())ty+=27}
     tags.push([tx,ty]);box(ctx,tx-21.5,ty-12.5,43,25,8,col,me?gold:navy);
     ctx.fillStyle=col;ctx.beginPath();ctx.moveTo(tx-5,ty+10);ctx.lineTo(tx+5,ty+10);ctx.lineTo(tx,ty+16);ctx.fill();
     label(ctx,id,tx,ty,19,navy,39)
   }
 }
 function teamName(c,n){
   return c.labels?.[n]||(c.count===4?tr(['蓝队','橙队'],['Blue','Orange'])[c.swapped?1-n:n]:nameAt(c,n))
 }
 function identity(c,n,x,y,theme,limit){
   let text=c.count===2?who(c,n):teamName(c,n);
   if(c.count===4&&c.labels)text=n?'CPU':c.bots[1]?'P1 & CPU':'P1 & P2';
   if(!c.homeSide){badge(ctx,text,x,y,26,Math.min(limit,text.includes('&')?117:42),theme);return}
   const home=c.homeSide===n+1;
   badge(ctx,text,x-(home?28:19),y,25,34,theme);
   if(home)sprite(ctx,asset('home'),x,y,18,17);
   label(ctx,home?tr('主场','Home'):tr('客场','Away'),x+(home?28:19),y,18,theme,36)
 }
 function scoreCard(c,s,n,age){
   const x=n?683:115,sign=n?-1:1,[main,secondary]=team(c,n),ink=accent(main),i=n*c.count/2;
   const teamId=c.swapped?1-n:n;
   const nick=c.count===4&&!c.labels?(teamId?'P3&P4':'P1&P2'):asKit(c,i).nick;
   const animate=s.phase==='goal'&&s.last===n&&age<.62,pulse=animate?Math.sin(PI*age/.62):0;
   box(ctx,x,24,252,86,16,mix(navy,main,.16+.14*pulse),pulse?mix(ink,white,pulse):ink,2+rnd(pulse*3));
   if(c.mode==='golden'){
     for(const offset of [16,228])bar(ctx,x+offset,43,8,48,[main,secondary]);
     identity(c,n,x+126,44,ink,185);label(ctx,nick,x+126,78,40,white,180);return
   }
   bar(ctx,x+(n?229:15),41,8,52,[main,secondary]);
   identity(c,n,x+126-50*sign,47,ink,95);
   label(ctx,nick,x+126-50*sign,79,34,white,100);
   line(ctx,x+126,40,x+126,93,ink);
   const cx=x+126+58*sign,score=s.score[n];
   if(!animate){label(ctx,score,cx,66,61,white,101);return}
   ctx.save();ctx.beginPath();ctx.rect(cx-54,29,108,76);ctx.clip();
   const q=Math.min(1,age/.36),shift=rnd(78*q*q*(3-2*q)),rise=Math.sin(PI*clamp((age-.22)/.4,0,1));
   if(q<1)label(ctx,Math.max(0,score-1),cx,66-shift,61,white,101);
   label(ctx,score,cx,144-shift,61+rnd(10*rise),mix(white,ink,pulse),101);ctx.restore()
 }
 function clockPanel(c,s,m,final){
   let name,value;
   const stage=m.title||'';
   if(s.phase==='ready'&&s.timer>0){
     name=tr('开球倒计时','Kickoff');value=Math.ceil(s.timer)
   }else if(c.mode==='time'){
     const half=s.half||(s.elapsed<c.seconds/2?'first':'second');
     name=c.halftime?(half==='first'?tr('上半场','First half'):half==='break'?tr('中场休息','Half time'):tr('下半场','Second half')):tr('剩余时间','Time left');
     value=Math.max(0,Math.ceil(s.time))
   }else name=({race:tr('先得 '+c.target+' 分','First to '+c.target),penalty:tr('点球大战','Penalties'),golden:tr('金球决胜','Golden Ball'),free:tr('自由赛','Free Game')})[c.mode];
   box(ctx,384,24,282,86,16,navy,final?gold:mint);
   if(stage){
     if(final)sprite(ctx,D.cups[c.cup],413,67,c.cup==='world'?32:38,64);
     const x=final?435:394,right=value==null?656:554,mid=(x+right)/2;
     label(ctx,stage,mid,49,22,final?gold:mint,right-x);
     label(ctx,name,mid,83,value==null?29:21,value==null?yellow:white,right-x);
     if(value!=null){line(ctx,561,41,561,93,rim);label(ctx,value,613,67,53,yellow,87)}
   }else if(value==null)label(ctx,name,525,67,37,yellow,252);
   else{label(ctx,name,525,42,24,mint,252);label(ctx,value,525,80,53,yellow,242)}
   if(c.aggregate){
     box(ctx,425,116,200,40,14,navy,gold);label(ctx,tr('总比分','Agg'),525,135,24,gold,60);
     for(let n=0;n<2;n++)label(ctx,c.aggregate[n]+(s.pk?0:s.score[n]),464+122*n,136,29,accent(team(c,n)[0]),60)
   }
   if(s.pk){
     const pk=s.pk,count=pk.round<=5?5:6;
     pk.list.forEach((marks,n)=>{
       const cx=n?809:241;box(ctx,cx-112,116,224,40,13);
       const shots=marks.length>6?marks.slice(-6):marks;
       for(let i=0;i<count;i++){
         const x=cx+(i-(count-1)/2)*34,v=shots[i];
         oval(ctx,x,136,v==null?9:10,v==null?9:10,v==null?null:+v?mint:'#ff5f5a',v==null?rim:null)
       }
     });
     if(!pk.result){
       const id=pk.kicker,whoName=(c.count===4?who(c,id)+'  ':'')+nameAt(c,id);
       message(tr('轮到'+whoName+'主罚',whoName+"'s turn"),c.aggregate?185:141)
     }
   }
 }
 function burst(c,s,age,point){
   const q=age/.95;if(q>=1||s.last<0)return;
   const [main,secondary]=team(c,s.last),ink=accent(main),palette=[ink,white,main,secondary,gold];
   const r=22+91*(1-(1-q)**3);
   ctx.save();ctx.translate(point.x,point.y);ctx.globalAlpha=(1-q)*.5;oval(ctx,0,0,r,r,main);
   ctx.globalAlpha=(1-q)*.9;oval(ctx,0,0,r,r,null,ink,Math.max(1,7*(1-q)));oval(ctx,0,0,.73*r,.73*r,null,white);
   ctx.globalAlpha=Math.min(1,(1-q)*2.2);
   for(let i=0;i<36;i++){
     const a=i*2.39996,dx=Math.cos(a),dy=Math.sin(a),dist=19+(69+i*23%94)*(1-(1-q)**2);
     const x=dist*dx,y=dist*dy-95*q+110*q*q;
     if(i%3===0){
       const length=3+27*(1-q);line(ctx,x,y,x+dx*length,y+dy*length,palette[i%5],4)
     }else{
       const theta=(i*31+age*350)*PI/180,vx=(5+2*(i%2))*Math.cos(theta),vy=(5+2*(i%2))*Math.sin(theta);
       line(ctx,x-vx,y-vy,x+vx,y+vy,palette[i%5],3+i%3)
     }
   }
   ctx.restore()
 }
 function portraits(c,n,emotion,x,y){
   if(c.count===2){
      sprite(ctx,face(c,n,emotion),x,y,114,128,mirror(c,n));return
   }
   // Teams.team_image places both players in a 318 x 260 pair at the centre
   // of the original 320 x 360 match portrait. Keep each player's own kit.
   for(let j=0;j<2;j++){
     const i=n*2+j,keeper=role(c,i),pos=n===0&&role(c,1)?1-j:j;
     const cx=x+(pos?28:-28),hy=y-15,sy=y+29;
     neck(ctx,cx,hy+expressionChin[emotion][c.players[i]],sy+geo.collar[c.kits[i]]*.39,5);
     sprite(ctx,shirt(c,i),cx,sy,keeper?58:42,34);
     sprite(ctx,face(c,i,emotion),cx,hy,56,63,mirror(c,i))
   }
 }
 function announcement(c,s,age,duration){
   const scored=s.last===0||s.last===1,winner=scored?s.last:s.pk?.keeper??-1;
   const main=scored?team(c,winner)[0]:mint,ink=accent(main);
   const popup=c.goalPopup!==false,enter=Math.min(1,age/.24),leave=Math.min(1,s.timer/Math.min(.14,duration*.18));
   const scale=popup?(1+.23*(enter-1)**2*(3*enter-1))*(1-.1*(1-leave)**2):1;
   ctx.save();ctx.translate(525,270+(popup?22*(1-enter)**2:0));ctx.scale(scale,scale);ctx.globalAlpha=clamp(leave,0,1);
   const w=popup?636:764,h=popup?212:191;
   if(popup&&leave>.7)box(ctx,-w/2,-h/2+7,w,h,24,'#061221');
   box(ctx,-w/2,-h/2,w,h,24,mix(navy,main,.16),ink);
   for(let n=0;n<2;n++){
     const cx=(n?1:-1)*(w/2-94),tint=accent(team(c,n)[0]);
     oval(ctx,cx,0,68,68,mix(navy,tint,.25),tint,n===winner?5:2);
     portraits(c,n,n===winner?1:2,cx,-2)
   }
   const pop=Math.sin(PI*Math.min(1,age/.38));
   if(scored){
     for(const sign of [-1,1])for(let i=0;i<(popup?2:3);i++){
       const x=sign*((popup?111:152)+19*i+rnd(pop*8));line(ctx,x-6,-13,x+6,-43,ink,6)
     }
     label(ctx,'GOAL',0,-28,89+rnd(pop*16),ink,popup?200:303);
     label(ctx,teamName(c,winner)+tr(' 进球！',' scores!'),0,42,35,white,popup?286:402)
   }else label(ctx,tr('罚失','Missed'),0,0,68,yellow,262);
   if(popup){
     box(ctx,-122,84,244,5,2.5,rim);
     box(ctx,-122,84,244*clamp(s.timer/duration,0,1),5,2.5,ink)
   }
   ctx.restore()
 }
 function ball(b,c,items){
   ctx.save();ctx.translate(rnd(b.x),rnd(b.y));ctx.rotate(b.a);
   const index=items?.ball===1||items?.ball===2?items.ball:c.ball;
   sprite(ctx,D.balls[index],0,0,rnd(b.r*2.4),rnd(b.r*35/15));ctx.restore()
 }
 const history=new WeakMap();
 const unit=(p,s)=>clamp(Number.isFinite(p.r)?p.r/36:s.z,.1,5);
 function trail(c,s,t,buffs){
   const b=s.ball;
   if(s.phase!=='play'){t.dots.length=0;return}
   const power=s.elapsed<t.until&&buffs[t.power]?.has('Powershoot');
   if(!power&&(c.trail===false||c.trail===0)){t.dots.length=0;return}
   const rate=clamp(c.fps||120,30,240);
   const last=t.dots.at(-1);
   if(last&&(s.elapsed<last.t||Math.hypot(last.x-b.x,last.y-b.y)>320))t.dots.length=0;
   if(!last||s.elapsed-last.t>=1/rate-.001)t.dots.push({x:b.x,y:b.y,t:s.elapsed});
   // Ball.trajectory keeps one less than the 300-frame desktop limit.
   while(t.dots.length&&(t.dots.length>=300||t.dots[0].t<s.elapsed-300/rate))t.dots.shift();
   const n=t.dots.length;
   if(power){
     // Sample along the path at ball-radius intervals, even after rebounds.
     let tip=b,space=.9*b.r,left=space,k=0;
     for(let i=n-1;i>=0&&k<7;i--){
       const next=t.dots[i],dx=next.x-tip.x,dy=next.y-tip.y,length=Math.hypot(dx,dy);
       while(length>=left&&length>0&&k<7){
         k++;
         const r=(15-k*2)*b.r/15;
         oval(ctx,tip.x+dx*left/length,tip.y+dy*left/length,r,r,'rgb(255,'+(213-12*k)+',54)');
         left+=space
       }
       left-=length;tip=next
     }
     return
   }
   ctx.save();ctx.fillStyle='#dfdfdf';
   for(let i=0;i<n;i++){
     const q=i/n,{x,y}=t.dots[i],r=Math.floor(b.r*q/1.5);
     if(!r)continue;
     ctx.globalAlpha=q*60/255;ctx.beginPath();ctx.arc(x,y,r,0,PI*2);ctx.fill()
   }
   ctx.restore()
 }
 function windAndGoal(s,buffs){
   const g=s.g;
   for(let i=0;i<2;i++){
     if(buffs[i].has('Biggoal')){
        const px=(i?g.r:g.l)+(i?-48:48)*s.z;
        const y=i?g.y2??g.y:g.y;
        line(ctx,px,650-(650-y)/1.25,px,y,gold,4);
        line(ctx,px-8,y+9,px,y,gold,4);line(ctx,px,y,px+8,y+9,gold,4)
     }
     if(!buffs[i].has('Wind'))continue;
     const d=i?-1:1;
     for(let k=0;k<29;k++){
        const x=((k*239+d*s.elapsed*270)%1050+1050)%1050,y=112+k*83%492;
        line(ctx,x-65*d,y,x,y,'#ebffffb4',3);
        line(ctx,x-10*d,y-6,x,y,white,3);line(ctx,x,y,x-10*d,y+6,white,3)
     }
   }
 }
 function flashes(t){
   for(let i=0;i<15;i++){
     const phase=t*.9+i*.618;
     if(phase%1>=.13)continue;
     const j=Math.floor(phase)*37+i*71,px=195+((j*137)%658);
     sprite(ctx,asset('flash'),px,282+((j*51)%286),19,19)
   }
 }
 function draw(s,m,echo=false){
   const c=m.c,g=s.g,b=s.ball;
   altFont=c.font==='ZQ';
   const goal=s.phase==='goal',final=!!c.cup&&/^(决赛|Final)(?:$| · )/.test(m.title||'');
   let t=history.get(m);
   if(!t||echo!==t.replay){t={replay:echo,dots:[]};history.set(m,t)}
   if(goal&&t.phase!=='goal'){t.origin={x:b.x,y:b.y};t.duration=Math.max(.001,s.timer)}
   t.phase=s.phase;
   const age=goal?Math.max(0,t.duration-s.timer):0;
   const buffs=[new Set(),new Set(),new Set()];
   for(const [id,n] of s.items?.active||[])buffs[n<0?2:n]?.add(window.BHItems?.all[id]?.tag);
   const moon=buffs[2].has('Moonwalk');
   backdrop(final?{...c,stadium:4}:c,g,false,final?c.cup:null,buffs[2]);ctx.drawImage(cache,0,0);
   if(final&&!moon)flashes(s.elapsed);
   window.BHItems?.draw?.(ctx,s,m);
   const shadow=(px,r)=>oval(ctx,px,650,r,4.5,final?'#05142858':moon?'#242d48':'#16534a');
   trail(c,s,t,buffs);shadow(b.x,b.r);if(!goal)ball(b,c,s.items);
   const hurt=buffs.map(v=>v.has('Disable')||v.has('Freeze'));
   s.players.forEach((p,i)=>{
     if(p.hide)return;
     const z=unit(p,s),n=side(c,i),winner=goal?s.last:s.phase==='end'?s.winner:-1;
     shadow(p.x,40*z);
     const face=winner>=0?(n===winner?1:2):hurt[n]?2:hurt[1-n]?1:0;
     person(ctx,c,i,p.x,p.y,z,p,face,role(c,i)||s.pk?.keeper===i,buffs[n])
   });
   windAndGoal(s,buffs);
   window.BHItems?.overlay?.(ctx,s,m);
   playerCards(c,s,m);
   if(goal){
     ctx.fillStyle='rgba(0,0,0,'+(.188*Math.min(1,.35+age*3)*Math.min(1,s.timer/.14))+')';
     ctx.fillRect(0,0,1050,750);burst(c,s,age,t.origin)
   }
   scoreCard(c,s,0,age);scoreCard(c,s,1,age);clockPanel(c,s,m,final);
   if(echo)message(tr('进球回放','Goal replay'),180);
   else if(s.phase==='ready')message(tr('准备开球！','Get ready!'),365);
   if(goal){if(!echo)announcement(c,s,age,t.duration);ball(b,c,s.items)}
 }
 return {image,stadium,preload,preview,pregame,lineup,draw,sound,effect,time,colors,accent,mix};
})();

