/* BigHead V8.0 • browser match simulation. Velocities are canvas pixels/second.
   The host steps at 120 Hz; painters may sample immutable snapshots at any rate. */
(() => {
  'use strict';
  const W = 1050, GROUND = 650, MID = W / 2, TICK = 1 / 120;
  const LIMIT = 32, SUBSTEPS = 4, DT = TICK / SUBSTEPS;
  const LEFT = 1, RIGHT = 2, JUMP = 4, SHOOT = 8;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const number = (v, d) => Number.isFinite(v) ? v : d;
  const round = v => Math.round(v * 1000) / 1000;
  const approach = (v, target, step) => v + clamp(target - v, -step, step);
  const sq = x => x*x;
  const fromOwn = (side, x) => side ? W - x : x;
  const scaleFor = (n, four) => four ? (n < 1 ? 1 : n > 1 ? 1.5 : 1.25) : n;
  const stats = () => ({shots:0, headers:0, jumps:0, touches:0, saves:0, distance:0, possession:0});
  const plans = [
    // back line, prediction horizon, space behind the ball, aerial bias, kicking distance
    [170, .52, 31, .50, 69], [260, .46, 25, .66, 64], [59, .52, 19, .52, 70],
    [340, .61, 45, .50, 72], [240, .54, 36, .57, 81]
  ];
  class BHEngine {
    constructor(options = {}) {
      const four = options.count === 4;
      this.count = four ? 4 : 2;
      this.keepers = four && options.keepers !== false;
      this.bots = Array.from({length:this.count}, (_,i) => clamp(number(options.bots?.[i], i ? 3 : 0)|0,0,5));
      this._seed = Math.imul(number(options.seed, Math.random()*4294967296),0x9e3779b1) >>> 0 || 18239673;
      this.styles = this.bots.map((_,i) => {
        const choice = clamp(number(options.styles?.[i],5)|0,0,5);
        return choice===5 ? Math.floor(this._rand()*5) : choice;
      });
      this.mode = ['time','race','golden','penalty','free'].includes(options.mode) ? options.mode : 'time';
      this.seconds = clamp(number(options.seconds,60),1,3600);
      this.target = this.mode==='golden' ? 1 : clamp(number(options.target,3)|0,1,99);
      this.ready = clamp(number(options.ready,1.35),0,10);
      this.speed = clamp(number(options.speed,1),.7,1.5);
      const pitch = scaleFor(clamp(number(options.pitch,1),.8,1.25),four);
      const size = scaleFor(clamp(number(options.goal,1),.8,1.25),four) / pitch;
      this.z = 1/pitch;
      this.gravity = 70 * sq(.024*120) * this.z;
      this.bounce = [1,1.32,.67][options.ball|0] ?? 1;
      const l=10+Math.round(115*this.z);
      this.g = {l,r:W-l,y:GROUND-210*size,radius:8*size};
      this._prev = this.bots.map(()=>0);
      this._tap = this.bots.map(()=>0);
      this._lastTeam = -1;
      this._lastSlot = -1;
      this._lastType = '';
      this._lastShot = -1;
      this._lastPost = -1;
      this._possession = [0,0];
      this._accum = this._ticks = this._live = 0;
      this._eventId = 0;
      this.events = [];
      this.history = [];
      this.stats = [stats(),stats()];
      this.score = [0,0];
      this.winner = this.last = -1;
      this.paused = false;
      this.pk = this.mode==='penalty' ? {side:0,round:1,list:[[],[]],result:''} : null;
      this._kickoff(true);
    }
    get elapsed(){return this._live*TICK}
    get time(){return this.mode==='time' ? Math.max(0,this.seconds-this.elapsed) : this.elapsed}
    _rand() {
      let x=this._seed;
      x^=x<<13; x^=x>>>17; x^=x<<5;
      this._seed=x>>>0;
      return this._seed/4294967296;
    }
    _event(type, side=-1, slot=-1) {
      const b=this.ball;
      const e={id:++this._eventId,type,side,slot,t:round(this.elapsed),x:round(b.x),y:round(b.y)};
      if(type==='goal'||type==='miss') {
        e.own=type==='goal' && this._lastTeam>=0 && this._lastTeam!==side;
        e.header=this._lastType==='header';
        e.score=this.score.slice();
        this.history.push(e);
      }
      this.events.push(e);
      if(this.events.length>LIMIT)this.events.shift();
    }
    _kickoff(first) {
      const z=this.z, pk=this.pk, g=this.g, four=this.count===4;
      const ready=first ? this.ready : Math.min(this.ready,pk ? .8 : .9);
      this.phase=ready>0 ? 'ready' : 'play';
      this.timer=ready;
      this._lastSlot=this._lastTeam=this._lastShot=-1;
      this._lastType='';
      this._after=0;
      this._pin=0;
      this._idle=0;
      this._squeeze=0;
      this._stallX=MID;
      if(pk) {
        pk.side=pk.list[0].length===pk.list[1].length ? 0 : 1;
        pk.round=pk.list[pk.side].length+1;
        pk.kicker=four ? 2*pk.side : pk.side;
        pk.keeper=four ? 2*(1-pk.side)+1 : 1-pk.side;
        pk.result='';
        pk.remaining=8;
        pk.struck=false;
        this._release=false;
        this._contactTime=0;
      }
      const radius=15*z;
      this.ball={x:MID,y:pk ? GROUND-radius : 300,r:radius,a:0,
        vx:pk ? 0 : (this._rand()-.5)*86.4*z,vy:pk ? 0 : -this._rand()*144*z,spin:0};
      const start=four ? this.keepers ? [370,g.l,680,g.r] : [205,370,680,845] : [225,825];
      this.players=this.bots.map((_,slot)=>{
        const side=four ? slot>>1 : slot, sign=side ? -1 : 1;
        const keeper=this.keepers && slot%2===1;
        const hidden=!!pk && pk.kicker!==slot && pk.keeper!==slot;
        let x=start[slot];
        if(pk) x=fromOwn(side,slot===pk.kicker ? g.l-radius+200 : g.l);
        const pr=36*z;
        const p={slot,side,sign,x,y:GROUND-pr,r:pr,vx:0,vy:0,fx:x+sign*34*z,fy:GROUND-7*z,
          keeper,hidden,landed:true,buffer:0,k:0,kickKey:false,wind:0,swing:0,cd:0,contact:0,
          think:0,command:0,style:this.styles[slot],hit:0};
        if(pk) {
          const difficulty=clamp((this.bots[slot]||3)-1,0,4);
          const gamble=this._rand();
          p.strikeAt=gamble<.22-.045*difficulty ? 51 : gamble<.56 ? 80 : 64+4*this._rand();
          p.diveAt=.08+this._rand()*.33;
          p.dive=this._rand()<(.28+difficulty*.09);
        }
        return p;
      });
      this._tap.fill(0);
      this._prev.fill(0);
      if(!ready)this._event('start');
    }
    finish(){
      if(this.phase!=='end'){
        this.phase='end'; this.timer=0;
        this.winner=this.score[0]===this.score[1] ? -1 : this.score[0]>this.score[1] ? 0 : 1;
        this._event('end',this.winner);
      }
      return this.winner;
    }
    pause(value=true){this.paused=!!value;this._tap.fill(0)}
    step(dt, input=[]) {
      if(this.paused || this.phase==='end' || !(dt>0) || !Number.isFinite(dt)) return;
      const masks=this._tap;
      // Keep taps across frames faster than 120 Hz. Ignore elapsed background-tab time.
      for(let i=0;i<this.count;i++) masks[i] |= (input[i]|0)&15;
      this._accum += Math.min(.25,dt);
      while(this._accum>=TICK-1e-9 && this.phase!=='end'){
        this._accum-=TICK;
        this._ticks++;
        if(this.phase==='ready'){
          this.timer-=TICK;
          if(this.timer<1e-8){this.phase='play';this.timer=0;this._event('start')}
        } else if(this.phase==='goal'){
          this.timer-=TICK;
          this._after+=TICK;
          if(this._after<.45)this._settleNet();
          if(this.timer<1e-8) {
            if(this._decided())this.finish(); else this._kickoff(false);
          }
        } else {
          this._play(masks);
        }
        masks.fill(0);
        if(this._accum>=TICK-1e-9)for(let i=0;i<this.count;i++)masks[i]=(input[i]|0)&15;
      }
    }
    _decided(){
      if(this.pk){
        const [a,b]=this.pk.list.map(l=>l.length);
        const [x,y]=this.score;
        if(a<=5 && b<=5)return x-y>5-b || y-x>5-a;
        return a===b && x!==y;
      }
      if(this.mode==='time')return this.time<=0;
      return this.mode!=='free' && Math.max(...this.score)>=this.target;
    }
    _settleNet(){
      const b=this.ball, g=this.g;
      b.a += b.spin*TICK*.6;
      b.x+=b.vx*TICK*.6;
      b.y+=b.vy*TICK*.6;
      b.vy+=this.gravity*TICK*.6;
      b.vx*=.97;
      if(b.y>GROUND-b.r){b.y=GROUND-b.r;b.vy=-Math.abs(b.vy)*.34}
      if(b.x<10+b.r || b.x>1040-b.r){b.x=clamp(b.x,10+b.r,1040-b.r);b.vx*=-.2}
      if(this.pk?.result==='miss'){this._bounds(b,true);return}
      b.x=this.last===1 ? Math.min(g.l-b.r,b.x) : Math.max(g.r+b.r,b.x);
      if(b.y<g.y+g.radius+b.r){b.y=g.y+g.radius+b.r;b.vy=Math.abs(b.vy)*.35}
    }
    _result(scored,side) {
      if(this.phase!=='play')return;
      const pk=this.pk;
      if(pk) {
        pk.result=scored?'goal':'miss';
        pk.list[pk.side].push(scored?'1':'0');
        pk.remaining=0;
      }
      if(scored)this.score[side]++;
      this.phase='goal';
      this.timer=2;
      this.last=scored ? side : -1;
      this._event(scored?'goal':'miss',side,pk ? pk.kicker : this._lastSlot);
    }
    _play(masks) {
      this._live++;
      const b=this.ball, pk=this.pk, z=this.z;
      if(pk){
        pk.remaining-=TICK;
        if(pk.remaining<=0){this._result(false,pk.side);return}
      }
      for(const p of this.players){
        if(p.hidden)continue;
        const level=clamp(this.bots[p.slot]|0,0,5);
        const key=level ? this._cpu(p,level) : masks[p.slot];
        this._command(p,key);
      }
      for(let i=0;i<SUBSTEPS;i++) {
        this._physics(DT*this.speed);
        if(this.phase!=='play')break;
      }
      if(this._lastTeam>=0)this._possession[this._lastTeam]++;
      if(this.phase!=='play')return;
      // A slow ball trapped between two opponents is lifted by their converging boots.
      if(!pk && b.y>GROUND-115*z && Math.abs(b.x-this._stallX)<32*z){
        this._idle++;
        if(this._idle>104 && this.players.some(p=>Math.abs(p.x-b.x)<95*z)){
          this._dislodge();
        }
      }else {this._idle=0;this._stallX=b.x}
      if(this.mode==='time' && this._live>=this.seconds*120)this.finish();
    }
    _command(p,key){
      const z=this.z, h=TICK*this.speed, pk=this.pk;
      const locked=pk && p.slot===pk.keeper;
      const acc=1296*z*(p.keeper ? .8 : 1), vmax=360*z*(p.keeper ? .8 : 1);
      const direction=(key&RIGHT?1:0)-(key&LEFT?1:0);
      if(locked){p.vx=0;p.x=fromOwn(p.side,this.g.l)}
      else if(direction)p.vx=clamp(p.vx+direction*acc*h,-vmax,vmax);
      else if(p.landed)p.vx=approach(p.vx,0,690*z*h);
      else p.vx*=Math.exp(-.22*h);
      const old=this._prev[p.slot];this._prev[p.slot]=key;
      if((key&JUMP) && !(old&JUMP))p.buffer=.12;
      if((p.buffer>0 || (key&JUMP)) && p.landed && p.vy>=-10*z){
        p.vy=-(p.keeper ? 432 : 360)*z;
        p.landed=false;p.buffer=0;
        this.stats[p.side].jumps++;
        this._event('jump',p.side,p.slot);
      }
      p.buffer=Math.max(0,p.buffer-TICK);
      p.kickKey=!!(key&SHOOT);
      p.wind=p.kickKey ? p.wind+h : 0;
      p.cd=Math.max(0,p.cd-h);
      p.contact=Math.max(0,p.contact-h);
      p.hit=Math.max(0,p.hit-h);
      if(p.kickKey && !p.cd && p.swing<=0)p.swing=.245;
      if(p.swing>0){
        p.swing=Math.max(0,p.swing-h);
        const u=1-p.swing/.245;
        p.k=u<.27 ? Math.sin(u/.27*Math.PI/2) : (1+Math.cos((u-.27)/.73*Math.PI))*.5;
      } else p.k=0;
    }
    _toe(p) {
      const z=this.z;
      p.fx=p.x+p.sign*(34+26*p.k)*z;
      p.fy=p.y+(28.9-31*p.k)*z;
    }
    _movePlayer(p,h) {
      const z=this.z, start=p.x;
      p.vy+=this.gravity*h;
      p.x+=p.vx*h;p.y+=p.vy*h;
      p.landed=false;
      this._bounds(p,false);
      this.stats[p.side].distance+=Math.abs(p.x-start)/z;
    }
    _bounds(o,ball) {
      const g=this.g,r=o.r,z=this.z;
      if(o.x<10+r){o.x=10+r;o.vx=Math.abs(o.vx)*(ball ? .53 : 0)}
      if(o.x>1040-r){o.x=1040-r;o.vx=-Math.abs(o.vx)*(ball ? .53 : 0)}
      if(o.y>=GROUND-r-1e-7) {
        o.y=GROUND-r;
        if(ball){
          if(o.vy>0){
            o.vy=o.vy>54*z ? -o.vy*.60*this.bounce : 0;
            o.vx=approach(o.vx,0,Math.abs(o.vy)*.064+65*z*DT);
            o.spin=(o.spin*.7+o.vx/o.r*.3);
          }
        } else {if(o.vy>=0){o.vy=0;o.landed=true}}
      }
      if(o.y<10+r){o.y=10+r;o.vy=Math.abs(o.vy)*(ball ? .5 : 0)}
      // Top corners of the original pitch are clipped by 150-pixel diagonals.
      for(const sign of [1,-1]) {
        const dx=sign>0?o.x:W-o.x;
        const gap=170+Math.SQRT2*r-dx-o.y;
        if(gap>0) {
          o.x+=sign*gap*.5;o.y+=gap*.5;
          const v=o.vx*sign+o.vy;
          if(v<0){const a=(ball ? .75 : .5)*v;o.vx-=sign*a;o.vy-=a}
        }
      }
      if(o.x>g.l+r+g.radius && o.x<g.r-r-g.radius)return;
      const side=+(o.x>MID), dir=side?-1:1;
      const x=fromOwn(side,o.x), d=x-g.l;
      // Lower face of the goal roof, upper sloping face, then its rounded rim.
      if(d<=0) {
        const slope=10*z/(g.l-10);
        const y=g.y+d*slope;
        if(o.y<=g.y+g.radius && o.y>y-r){
          o.y=y-r;
          if(ball){o.vy=-Math.abs(o.vy)*.58*this.bounce;o.vx+=dir*(Math.abs(o.vy)*slope+1.6*z)}
          else {o.vy=Math.min(o.vy,0);o.landed=true}
        } else if(o.y>g.y+g.radius && o.y<g.y+2*g.radius+r){
          o.y=g.y+2*g.radius+r;
          o.vy=Math.abs(o.vy)*(ball ? .52 : 0);
        }
      }
      const dy=o.y-g.y-g.radius, reach=r+g.radius;
      if(Math.abs(d)<reach && Math.abs(dy)<reach && d*d+dy*dy<reach*reach){
        const len=Math.sqrt(d*d+dy*dy)||.001;
        const nx=dir*d/len, ny=dy/len;
        o.x+=nx*(reach-len);o.y+=ny*(reach-len);
        const v=o.vx*nx+o.vy*ny;
        if(v<0){
          const response=ball?1+.75*this.bounce:1;
          o.vx-=response*v*nx;o.vy-=response*v*ny;
          if(ball && v<-54*z && this.elapsed-this._lastPost>.12){
            this._event('bar',side);
            this._lastPost=this.elapsed;
          }
          if(!ball && ny<-.52)o.landed=true;
        }
      }
    }
    _pair(p,q) {
      const z=this.z, dx=q.x-p.x, dy=q.y-p.y, reach=p.r+q.r;
      if(Math.abs(dx)>=reach || Math.abs(dy)>=reach)return;
      const len=Math.sqrt(dx*dx+dy*dy);
      if(len>=reach)return;
      const nx=len>1e-6?dx/len:1, ny=len>1e-6?dy/len:0;
      const push=(reach-len)*.5;
      p.x-=nx*push;q.x+=nx*push;
      p.y-=ny*push;q.y+=ny*push;
      const dot=(q.vx-p.vx)*nx+(q.vy-p.vy)*ny;
      if(dot<0){
        const impulse=-dot*.53;
        p.vx-=impulse*nx;q.vx+=impulse*nx;
        p.vy-=impulse*ny;q.vy+=impulse*ny;
      }
      if(ny>.64 && q.y>=GROUND-q.r-2*z && p.vy>=-1){p.landed=true;p.vy=0}
      if(ny<-.64 && p.y>=GROUND-p.r-2*z && q.vy>=-1){q.landed=true;q.vy=0}
    }
    _touch(p,type,save) {
      const b=this.ball, pk=this.pk, s=this.stats[p.side];
      if(pk && p.slot===pk.kicker){
        if(!pk.struck){pk.struck=true;pk.remaining=1.5}
        else if(this._release){this._result(false,pk.side);return}
      }
      if(p.contact<=0 || type==='kick') {
        s.touches++;
        if(type==='kick')s.shots++;
        if(type==='header')s.headers++;
        if(type==='kick'||type==='header')this._event(type,p.side,p.slot);
        if(save && this._lastShot===1-p.side){
          s.saves++;this._event('save',p.side,p.slot);
        }
        this._lastShot=type==='kick'||type==='header' ? p.side : -1;
        this._lastType=type;
      }
      p.contact=.13;
      this._lastSlot=p.slot;this._lastTeam=p.side;
    }
    _strike(p,d,dy) {
      const b=this.ball, z=this.z, s=p.sign, pk=this.pk;
      const pace=clamp(p.vx*s/z,-350,360);
      const high=clamp((74-d)/22,0,1);
      const rise=clamp(-p.vy/z,0,350);
      const save=fromOwn(p.side,b.x)<this.g.l+145*z && b.vx*s<-110*z;
      // Reach, approach speed and contact height determine the shot, not a dice roll.
      // An extended boot drives a flat shot while hitting it close in lifts the ball.
      const lift=128+high*222+clamp(22-dy,-10,40)*1.8+rise*.33;
      const velocity=(pk ? 494 : 456)+pace*.60+clamp(-b.vx*s/z*.075,0,95);
      this._touch(p,'kick',save);
      if(this.phase!=='play')return;
      b.vx=s*clamp(velocity,360,875)*z;
      b.vy=-clamp(lift,72,555)*z;
      if(pk) {
        // Give a held shot and a late flick a reproducible loft. A running tap
        // further out drives low, so a keeper can't cover both with one action.
        const lifted=p.wind>.30 || d<=69;
        const travel=(MID-this.g.l-12*z)/Math.abs(b.vx);
        b.vy=lifted ? -((108+high*15)*z/travel+.5*this.gravity*travel) : -97*z;
      }
      b.spin=s*(18+high*10);
      b.x=p.x+s*Math.max(57,d)*z;
      p.cd=.31;p.swing=.189;p.k=1;p.hit=.085;
      this._toe(p);
    }
    _ballContact(p,h) {
      const b=this.ball, z=this.z, s=p.sign;
      const d=(b.x-p.x)*s/z, dy=(b.y-p.y)/z;
      if(d < -58 || d>87 || dy < -90 || dy>61)return;
      if(p.hit>0 && b.vx*s>0)return;
      const lock=this.pk && this.pk.keeper===p.slot;
      if(!lock && !p.cd && (p.kickKey || p.swing>.083) && d>=7 &&
          d<=(p.kickKey?78:60+17*p.k) && dy<42 && dy>=-26){
        this._strike(p,d,dy);
        return;
      }
      // Body and head form a short capsule. The head projects above the shirt,
      // giving headers a real normal vector even while the player is rising.
      let dx=b.x-p.x, cy=p.y+clamp(b.y-p.y,-19*z,0), y=b.y-cy;
      let rr=b.r+p.r, dd=dx*dx+y*y, foot=false;
      if(dd>=rr*rr){
        dx=b.x-p.fx;y=b.y-p.fy;
        rr=b.r+7*z; dd=dx*dx+y*y;
        if(dd>=rr*rr)return;
        foot=true;
      }
      const len=Math.sqrt(dd);
      const nx=len>1e-4 ? dx/len : s, ny=len>1e-4 ? y/len : 0;
      b.x+=nx*(rr-len+.015);b.y+=ny*(rr-len+.015);
      const v=(b.vx-p.vx)*nx+(b.vy-p.vy)*ny;
      if(v>0)return;
      const before=b.vx;
      const heading=!foot && ny<-.37 && dy<0;
      const deliberate=heading && (p.vy<-45*z || p.kickKey);
      const save=fromOwn(p.side,b.x)<this.g.l+150*z && before*s<-105*z;
      const c=foot ? .64 : heading ? .58 : .45;
      const impulse=-(1+c*this.bounce)*v;
      b.vx+=impulse*nx;b.vy+=impulse*ny;
      if(heading && p.contact<=0){
        const push=deliberate?135:38;
        b.vx+=s*push*z+clamp(p.vx*.26,-72*z,72*z);
        if(deliberate)b.vy=Math.min(b.vy,-215*z);
        b.vy=Math.max(b.vy,-700*z);
      }
      if(!foot && ny>.59 && b.y>GROUND-b.r-3*z && p.vy>=0){
        p.y-=Math.max(0,b.y-(GROUND-b.r));
        p.vy=0;p.landed=true;
      }
      if(v<-7*z || p.contact===0)this._touch(p,heading?'header':'touch',save);
      b.spin=clamp(b.vx/(b.r*1.4),-35,35);
      if(this._hitSign && this._hitSign*nx<-.35 && Math.abs(ny)<.9)this._pin++;
      this._hitSign=nx;
    }
    _dislodge(){
      const b=this.ball,z=this.z;
      const p=this.players[this._lastSlot];
      const sx=p ? p.sign : this._rand()<.5 ? 1 : -1;
      const slope=b.x<this.g.l+30 ? 1 : b.x>this.g.r-30 ? -1 : sx;
      b.vy=-z*(365+this._rand()*100);
      b.vx=slope*z*(86+this._rand()*95);
      b.y-=1.5*z;
      b.spin=slope*15;
      this._pin=0; this._idle=0; this._squeeze=.11;
    }
    _physics(h) {
      const b=this.ball,z=this.z,g=this.g,pk=this.pk;
      const alive=this.players;
      for(const p of alive)if(!p.hidden)this._movePlayer(p,h);
      if(!pk)for(let n=0;n<2;n++){
        for(let i=0;i<alive.length;i++){
          for(let j=i+1;j<alive.length;j++)this._pair(alive[i],alive[j]);
        }
        for(const p of alive)this._bounds(p,false);
      }
      for(const p of alive)if(!p.hidden)this._toe(p);
      const prevX=b.x;
      if(pk && !pk.struck){b.x=MID;b.y=GROUND-b.r;b.vx=b.vy=0}
      else {
        b.vy+=this.gravity*h;
        b.x+=b.vx*h;b.y+=b.vy*h;
        b.a=(b.a+b.spin*h)%(2*Math.PI);
        b.vx*=1-.027*h;b.spin*=1-.36*h;
      }
      this._bounds(b,true);
      this._hitSign=0;
      if(this._squeeze>0)this._squeeze-=h;
      const first=(this._live%2);
      for(let k=0;k<alive.length;k++){
        const p=alive[first?k:alive.length-k-1];
        if(p.hidden)continue;
        if(this._squeeze>0 && Math.abs(b.x-p.x)<60*z && b.vy<0 && b.y>p.y-60*z)continue;
        this._ballContact(p,h);
        if(this.phase!=='play')return;
      }
      if(!pk && this._pin>=2 && b.y>GROUND-150*z)this._dislodge();
      if(!this._hitSign)this._pin=0;
      this._bounds(b,true);
      const norm2=b.vx*b.vx+b.vy*b.vy, max=1030*z;
      if(norm2>max*max){
        const factor=max/Math.sqrt(norm2);
        b.vx*=factor;b.vy*=factor;
      }
      if(pk && pk.struck){
        const k=this.players[pk.kicker], dir=k.sign;
        if((b.x-MID)*dir<0 && (prevX-MID)*dir>=0){this._result(false,pk.side);return}
        this._contactTime+=h;
        if(this._contactTime>.01 && Math.abs(b.x-k.x)>74*z)this._release=true;
      }
      if(b.y>=g.y && (b.x+b.r<=g.l-g.radius || b.x-b.r>=g.r+g.radius)){
        const side=b.x<MID?1:0;
        this._result(!pk || (pk.struck && side===pk.side),pk?pk.side:side);
      }
    }
    _cpu(p,level){
      const pk=this.pk,b=this.ball,z=this.z,s=p.sign;
      const forward=p.side ? LEFT : RIGHT, back=p.side ? RIGHT : LEFT;
      const dx=(b.x-p.x)*s, d=dx/z, dy=(b.y-p.y)/z;
      if(pk){
        if(pk.kicker===p.slot){
          if(pk.struck)return 0;
          return forward | (d<p.strikeAt ? SHOOT : 0);
        }
        if(!pk.struck || !p.dive)return 0;
        const when=1.5-pk.remaining;
        const predicted=b.y+Math.max(0,dx/Math.max(1,-b.vx*s))*b.vy;
        if(level>=4 && predicted>GROUND-77*z && p.diveAt>.27)return 0;
        return when>p.diveAt && when<p.diveAt+.14 ? JUMP : 0;
      }
      if(--p.think>0)return p.command;
      const style=p.style, cfg=plans[style];
      const lag=[0,32,23,15,8,4][level], error=[0,67,45,26,10,2][level];
      p.think=Math.max(2,Math.round(lag*(.85+this._rand()*.28)));
      const x=fromOwn(p.side,p.x), pos=fromOwn(p.side,b.x), vx=b.vx*s, vy=b.vy;
      const vel=p.vx*s, line=this.g.l, gravity=this.gravity;
      const low=b.y>GROUND-86*z && vy>-144*z;
      const approachTime=(vx<-24*z && dx>0) ? dx/-vx : 10;
      const top=GROUND-(p.keeper?207:165)*z;
      const disc=vy*vy+2*gravity*(top-b.y);
      const eta=disc>0 ? Math.max(0,(Math.sqrt(disc)-vy)/gravity) : 0;
      const horizon=Math.min(cfg[1],Math.max(.055,eta),approachTime);
      const projected=pos+vx*horizon;
      const goalbound=vx < -35*z && pos+vx*.62<line+72*z;
      let target=projected-cfg[2]*z;
      if(low)target=pos+vx*.13+10*z;
      const nearestMate=this.count===4 ? this.players[p.slot^1] : null;
      const awayFromBall=nearestMate && Math.abs(b.x-nearestMate.x)<Math.abs(dx)-17*z;
      let opp=Infinity;
      for(const q of this.players)if(q.side!==p.side)opp=Math.min(opp,Math.abs(q.x-b.x));
      let jump=false;
      if(p.keeper){
        const risky=goalbound || opp<106*z || pos<line+120*z;
        const ownBall=low && !awayFromBall && pos<line+228*z && opp>Math.abs(dx)*.99;
        target=line+(risky?4:43)*z;
        if(ownBall || pos<line+72*z)target=pos+12*z;
        if(goalbound && !low)target=line+11*z;
        if(pos<x-22*z)target=pos-40*z;
      } else {
        let retreat=line+cfg[0]*z;
        if(this.score[p.side]<this.score[1-p.side])retreat+=72*z;
        if(style===2 && pos>retreat+210*z && vx<32*z && opp<174*z && this._idle<44)target=retreat;
        if(style===0 && pos>MID+60*z && vx<85*z && opp<180*z && this._idle<44)target=Math.min(target,retreat);
        if(style===3 && vx>-95*z && dx>-34*z)target=Math.max(target,pos+28*z);
        if(style===4 && low && dx>0)target=pos+vx*.17+27*z;
        if(this.keepers)target=Math.max(target,line+87*z);
        if(nearestMate && !this.keepers && awayFromBall && (p.slot%2===0))
          target=Math.min(target,Math.max(line+40*z,pos-175*z));
        if(dx< -37*z || (vx< -365*z && projected<x))target=Math.min(target,pos-72*z);
        if(!low && vx<-118*z && pos+vx*eta<x+36*z)target=Math.min(target,pos+vx*eta-69*z);
        if(this._idle>=46)target=pos+20*z;
      }
      target=clamp(target,line-8*z,W-line+2*z);
      if(p.y<=this.g.y+12*z && (x<line+13*z || x>W-line-13*z)){
        p.command=x<MID ? forward : back;
        return p.command;
      }
      const stopping=vel*Math.abs(vel)/(2*(p.keeper?1037:1296)*z);
      const offset=target-x-stopping*.83+(this._rand()-.5)*2*error*z;
      let movement=offset>6*z ? forward : offset< -6*z ? back : 0;
      if(!low && p.landed){
        const intercept=clamp(Math.min(eta,approachTime),.045,cfg[3]);
        const reach=51*z+(p.keeper?128:245)*z*intercept;
        const gap=(dx+vx*intercept);
        const y=b.y+vy*intercept+gravity*.5*intercept*intercept;
        const possible=p.y-(p.keeper?432:360)*z*intercept+gravity*.5*intercept*intercept;
        jump=gap> -42*z && gap<reach && eta<cfg[3]+.13 && y>possible-83*z && y<GROUND-79*z;
        if(p.keeper && !goalbound && pos>line+165*z)jump=false;
        if(approachTime<.43 && dx>0){
          const hit=b.y+vy*approachTime+gravity*.5*approachTime**2;
          if(hit>GROUND-80*z)jump=false;
          else if(hit>GROUND-(p.keeper?250:214)*z)jump=true;
        }
      }
      if(p.landed && d<-25 && d>-190 && opp<120*z && !p.keeper && this._rand()<.51)jump=true;
      if(this._rand()<(5-level)*.12)jump=false;
      let shoot=d>-5 && d<cfg[4]+(this._rand()-.5)*error && dy> -32 && dy<50;
      if(style===4 && d>-14 && d<98 && dy>-65 && dy<65)shoot=true;
      if(level!==5 && this._rand()<(5-level)*.135)shoot=false;
      if(level<=2 && this._rand()<(.29-.09*level))movement=0;
      // Vault a stationary opponent or teammate if they are pinning us away
      // from the ball. This also frees a player caught inside a goal.
      if(p.landed && movement && Math.abs(dx)>114*z && Math.abs(vel)<132*z) {
        const dir=movement===RIGHT ? 1 : -1;
        if(this.players.some(q=>q!==p && (q.x-p.x)*dir>0 &&
            (q.x-p.x)*dir<85*z && Math.abs(q.y-p.y)<42*z))jump=true;
      }
      p.command=movement|(jump?JUMP:0)|(shoot?SHOOT:0);
      return p.command;
    }
    snapshot(){
      const b=this.ball, pk=this.pk;
      const [a,c]=this._possession;
      const pct=a+c===0?50:Math.round(100*a/(a+c));
      return {
        phase:this.phase,timer:round(this.timer),time:round(this.time),elapsed:round(this.elapsed),
        z:this.z,g:{...this.g},score:this.score.slice(),last:this.last,winner:this.winner,
        ball:{x:round(b.x),y:round(b.y),r:b.r,a:round(b.a),vx:round(b.vx),vy:round(b.vy)},
        players:this.players.map(p=>({x:round(p.x),y:round(p.y+p.r),vx:round(p.vx),vy:round(p.vy),
          k:round(p.k),j:+!p.landed,fx:round(p.fx),fy:round(p.fy),hide:+p.hidden})),
        stats:this.stats.map((r,i)=>({...r,distance:Math.round(r.distance),possession:i?100-pct:pct})),
        pk:pk?{...pk,remaining:round(pk.remaining),list:pk.list.map(items=>items.slice())}:null
      };
    }
  }
  BHEngine.keys=Object.freeze({LEFT,RIGHT,JUMP,SHOOT});
  window.BHEngine=BHEngine;
})();
