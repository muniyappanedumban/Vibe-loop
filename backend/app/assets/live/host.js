'use strict';
/* Runs one engine on the whole page and talks with the app. In: LVin({...}) from the phone app, or a message from our own web app. Out: {ready|say|shot|film|clip|cut|err}. film: how many seconds the clip will be, said when it begins.
   The page has no address to send anything to (its rules allow none): a picture goes back to the app that asked for it, nowhere else. */
(()=>{
const S=JSON.parse(document.getElementById('c').textContent),e=ENG.find(q=>q.id===S.k),cv=document.getElementById('v'),cut=document.getElementById('cut'),O=e?fresh(e):{};
let v=null,parent0=null,last=0,acc=0,said='',err=0,fix=null,rec=null,seen=false;
const out=m=>{const t=JSON.stringify(m);if(window.ReactNativeWebView)window.ReactNativeWebView.postMessage(t);else if(window.parent!==window&&parent0)window.parent.postMessage(t,parent0);};
if(!e){out({err:'unknown'});return;}
const size=()=>{const w=innerWidth,h=innerHeight,k=min(w/W,h/H),d=min(devicePixelRatio||1,LV.run==='save'?1.25:2.5);for(const c of[cv,cut]){c.style.width=W*k+'px';c.style.height=H*k+'px';}const q=round(min(1080,W*k*d));if(cv.width!==q&&!rec){cv.width=q;cv.height=round(q*4/3);}};
/* a touch that means something to the app (an answer, a choice): the app decides what it does */
LV.act=(n,x)=>{if(!LV.shot)out({act:String(n).slice(0,24),val:typeof x==='number'||typeof x==='boolean'?x:String(x==null?'':x).slice(0,200)});};
const begin=()=>{if(REAL.includes(e.id)&&!LV.data)return;LV.shot=false;v=new View(e,O,cv).start();v.idle=LV.own||LV.album||LV.data?0:9;};
/* a drawing that is still waiting for something of its own has nothing to keep yet: S.ready() */
const notYet=()=>{const q=v&&v.S;if(!q||!q.ready||q.ready())return false;out({err:'wait'});return true;};
const at=ev=>{const r=cv.getBoundingClientRect();return[(ev.clientX-r.left)/r.width*W,(ev.clientY-r.top)/r.height*H];};
/* ---- the picture as a file: drawn once more, larger, without buttons ---- */
function shot(){const c=CV(1080,1440),k=[v.cv,v.x];try{LV.shot=true;v.cv=c.c;v.x=c.x;v.draw();}finally{v.cv=k[0];v.x=k[1];LV.shot=false;}v.draw();return c.c.toDataURL('image/jpeg',.92);}
/* ---- a few seconds as a clip, only where the phone can write mp4 ---- */
const MP4=['video/mp4;codecs=avc1.42E01E','video/mp4'].find(t=>{try{return typeof MediaRecorder!=='undefined'&&cv.captureStream&&MediaRecorder.isTypeSupported(t);}catch(q){return false;}})||'';
/* and with a recorded voice in it, where the phone can write both together. The recording is opened here, played into the film only (nobody hears it now) and let go of */
const AC=window.AudioContext||window.webkitAudioContext,MP4S=MP4&&AC&&AC.prototype.createMediaStreamDestination?['video/mp4;codecs=avc1.42E01E,mp4a.40.2','video/mp4;codecs=avc1.42E01E,opus'].find(t=>{try{return MediaRecorder.isTypeSupported(t);}catch(q){return false;}})||'':'';
async function voice(u){if(!MP4S||typeof u!=='string'||u.length>8e6||!/^data:audio\/[\w.+-]+[^,]{0,60};base64,/.test(u))return null;let A=null;try{A=new AC();await Promise.race([A.resume(),new Promise(z=>setTimeout(z,1200))]);if(A.state!=='running')throw 0;const s=atob(u.slice(u.indexOf(',')+1)),b=new Uint8Array(s.length);for(let i=0;i<b.length;i++)b[i]=s.charCodeAt(i);return{A,b:await A.decodeAudioData(b.buffer),to:A.createMediaStreamDestination()};}catch(q){if(A)A.close();return null;}}
function clip(sec,most=10,say=null){if(rec||!MP4){if(say)say.A.close();return;}const B0=[],end=()=>{rec=null;LV.shot=false;LV.film=false;LV.clock=null;if(say)say.A.close();};sec=clamp(sec,2,most);try{const s=cv.captureStream(30);if(say)s.addTrack(say.to.stream.getAudioTracks()[0]);rec=new MediaRecorder(s,{mimeType:say?MP4S:MP4,videoBitsPerSecond:6e6,...(say?{audioBitsPerSecond:128e3}:{})});}catch(q){end();out({err:'clip'});return;}LV.shot=true;LV.film=true;out({film:sec});
  if(say){const q=v.S.voice(),t0=say.A.currentTime+.05;for(let t=q.at;t<sec;t+=max(.5,q.again)){const n=say.A.createBufferSource();n.buffer=say.b;n.connect(say.to);n.start(t0+t);}LV.clock=()=>max(0,say.A.currentTime-t0);}
  rec.ondataavailable=q=>{if(q.data&&q.data.size)B0.push(q.data);};
  rec.onstop=()=>{const heard=!!say;end();const f=new FileReader();f.onload=()=>out({clip:f.result,w:cv.width,h:cv.height,sec,voice:heard});f.onerror=()=>out({err:'clip'});f.readAsDataURL(new Blob(B0,{type:'video/mp4'}));};
  rec.onerror=()=>{end();out({err:'clip'});};rec.start();setTimeout(()=>{if(rec&&rec.state!=='inactive')rec.stop();},sec*1000);}
/* ---- the person helps with the cut: paint what belongs to them, or what does not ---- */
const showCut=()=>{const x=cut.getContext('2d');cut.width=720;cut.height=960;x.drawImage(Mine.photo.c,0,0,720,960);x.fillStyle='rgba(10,12,30,.72)';x.fillRect(0,0,720,960);const b=img('p_me');if(b)x.drawImage(b,0,0,720,960);};
const paint=ev=>{const[X,Y]=at(ev);Mine.dab(X,Y,fix==='keep');const x=cut.getContext('2d');x.fillStyle=fix==='keep'?'rgba(80,240,170,.45)':'rgba(255,80,110,.45)';x.beginPath();x.arc(X*2,Y*2,32,0,TAU);x.fill();};
let down=false;
cut.onpointerdown=ev=>{down=true;cut.setPointerCapture(ev.pointerId);paint(ev);};cut.onpointermove=ev=>{if(down)paint(ev);};cut.onpointerup=cut.onpointercancel=()=>{if(!down)return;down=false;setTimeout(()=>{try{Mine.again();showCut();}catch(q){out({err:'photo'});}},20);};
/* several photos: each a 3:4 piece at 540 x 720, in the order they were chosen */
async function album(list,far){const A0=[],w=far?270:540;for(const u of list.slice(0,far?36:12)){if(typeof u!=='string'||!/^data:image\/(jpeg|png|webp);base64,/.test(u))throw 0;const p=Mine.crop(await im(u),w);const c=CV(w,w*4/3);c.x.drawImage(p.c,0,0,c.w,c.h);c.c._st=1;A0.push(c);}if(A0.length<2)throw 0;LV.album=A0;LV.turn++;begin();out({cut:true});}
/* ---- what the app says ---- */
const im=u=>new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=no;i.src=u;});
const known=(k,x)=>{const s=e.set.find(q=>q.k===k);if(!s)return;if(s.t==='r'){if(typeof x==='number'&&isFinite(x))O[k]=clamp(x,s.a,s.b);}else if(s.t==='k'){if(s.op.includes(x))O[k]=x;}else if(s.t==='b')O[k]=!!x;else if(typeof x==='string'){O[k]=x.slice(0,s.n);if(v&&v.S&&v.S.typed)v.S.typed(O[k]);}};
window.LVin=async m=>{try{
  if(!m||typeof m!=='object')return;
  if(m.say&&typeof m.say==='object')LV.say=Object.fromEntries(Object.entries(m.say).filter(([a,b])=>typeof a==='string'&&typeof b==='string'));
  if(m.o&&typeof m.o==='object')for(const k in m.o)known(k,m.o[k]);
  if(typeof m.name==='string'){LV.name=m.name.slice(0,40);PP.me[0]=LV.name;}if(typeof m.handle==='string')LV.handle=m.handle.slice(0,40);
  if(['full','save','still'].includes(m.run)){LV.run=m.run;GLX.q=m.run==='full'?1:.7;size();}
  if(typeof m.sound==='boolean'){SND.on=m.sound;SND.live=m.sound;if(!m.sound&&SND.a)SND.a.suspend();}
  if(typeof m.photo==='string'&&/^data:image\/(jpeg|png|webp);base64,/.test(m.photo)){Mine.set(await im(m.photo));LV.turn++;begin();out({cut:true});}
  if(m.at===null||typeof m.at==='number')LV.at=m.at===null?null:clamp(m.at);
  if(m.data&&typeof m.data==='object'&&REALLY[e.id]){const q=REALLY[e.id](m.data);if(!q)throw 0;if(Array.isArray(m.album))await album(m.album,!m.data.close);const on=m.keep&&LV.data&&v;LV.data=q;if(!on){LV.turn++;begin();}out({cut:true});}
  else if(Array.isArray(m.album))await album(m.album);
  if(m.fix!==undefined&&Mine.photo){fix=m.fix==='keep'||m.fix==='drop'?m.fix:null;cut.style.display=fix?'block':'none';if(fix)showCut();else{LV.turn++;begin();}}
  if(v&&LV.run==='still'&&(m.data||m.o||m.say))v.idle=-2;      // something new: a standing picture moves for a moment, until it shows it
  if(m.again)begin();if(m.shot&&v&&!notYet())out({shot:shot(),w:1080,h:1440});if(m.clip&&!notYet()){const S0=v&&v.S,s=m.voice&&S0&&S0.voice&&S0.voice()?await voice(m.voice):null;if(S0&&S0.len){S0.again();clip(S0.len(),30,s);}else clip(+m.clip||5);}
}catch(q){out({err:m&&(m.photo||m.album)?'photo':'page'});}};
if(!window.ReactNativeWebView)addEventListener('message',ev=>{if(ev.source!==window.parent||!S.from.includes(ev.origin))return;parent0=ev.origin;let m;try{m=JSON.parse(ev.data);}catch(q){return;}if(m&&m.hello){hello();return;}window.LVin(m);});
const hello=()=>out({ready:true,clips:!!MP4,sound:!!MP4S,gl:!!GLX.init()});
/* ---- touch and keys ---- */
cv.onpointerdown=ev=>{if(!v)return;cv.setPointerCapture(ev.pointerId);const p=at(ev);v.user(p[0],p[1],0);v.user(p[0],p[1],1);if(!seen){seen=true;out({used:true});}};cv.onpointermove=ev=>{if(v&&v.p.d&&v.p.real){const p=at(ev);v.user(p[0],p[1],1);}};cv.onpointerup=cv.onpointercancel=ev=>{if(v&&v.p.d){const p=at(ev);v.user(p[0],p[1],0);}};
cv.onkeydown=ev=>{if(!v)return;const d={ArrowLeft:[-12,0],ArrowRight:[12,0],ArrowUp:[0,-12],ArrowDown:[0,12]}[ev.key];if(d){v.user(clamp(v.p.x+d[0],0,W),clamp(v.p.y+d[1],0,H),1);ev.preventDefault();}else if((ev.key==='Enter'||ev.key===' ')&&!ev.repeat){v.user(v.p.x,v.p.y,1);ev.preventDefault();}};cv.onkeyup=ev=>{if(v&&v.p.d)v.user(v.p.x,v.p.y,0);};
/* ---- the clock: power saver draws every third time, frozen only while a finger is down ---- */
/* a drawing may say it is still busy (a round, a curtain), that it shows a clock, or that it plays a rhythm, which goes on at its own speed while the picture stands: S.busy(), S.clock, S.plays */
let n=0,sec=-1;const tick=t=>{requestAnimationFrame(tick);if(document.hidden)return;const dt=min(.05,(t-last)/1000||.016);last=t;NOW+=dt;if(!v){if(e.need.every(q=>{const z=IMG[q];if(!z)load(q);return z&&(z.b||z.bad);})||NOW>8)begin();return;}acc+=dt;n++;if(fix)return;if(!rec&&LV.run==='save'&&n%3)return;if(!rec&&LV.run==='still'&&v.t>1.2&&!(v.p.d&&v.p.real)&&v.idle>.4&&!(v.S.busy&&v.S.busy())){if(!v.S.clock||floor(NOW)===sec){if(SND.on&&v.S.plays){const q=min(.1,acc);acc=0;try{v.step(q);}catch(z){}}return;}sec=floor(NOW);}const q=min(.1,acc);acc=0;
  try{v.step(q);v.draw();err=0;}catch(z){if(err++===30)out({err:'page'});}if(n%45===0){const s=v.say();if(s!==said){said=s;cv.setAttribute('aria-label',S.name+'. '+s);}}};
addEventListener('resize',size);size();document.fonts&&['600 20px Geist','italic 400 20px "Instrument Serif"','400 20px "Instrument Serif"','400 20px Anton','500 20px "Geist Mono"'].forEach(f=>document.fonts.load(f));
setTimeout(hello,0);requestAnimationFrame(tick);
})();
