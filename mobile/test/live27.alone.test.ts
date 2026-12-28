// Each live engine by itself, run as the page runs it (liveRun.ts): it draws, a finger changes something, every limit the admin can set still draws, and an engine that shows facts takes no made-up ones.
// Whether its switch closes it: liveEngineDoors.test.ts and backend/tests/test_live_engines_alone.py. How it looks to a person: nothing here can say that.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import vm from 'node:vm';
import { readdirSync } from 'node:fs'; import { dir, part, parts, read } from './liveRun'; import { LIVE } from '../src/lib/liveEngines.data'; import type { LiveKey } from '../src/lib/liveEngines';
const KEYS: LiveKey[] = [
  'balconyView', 'bassRoom', 'beatRain', 'blindPick', 'brightWay', 'bubbleStuff', 'callStage', 'cameraRail', 'captionClash', 'cartBeat', 'chatCinema', 'chromeName', 'cinemagraph', 'circleAsk', 'clothTouch', 'colourStorm',
  'colourWheels', 'contextLens', 'craveMap', 'crowdCharge', 'crowdLights', 'danceTrail', 'dayInSixty', 'dishApart', 'dishTable', 'dollyZoom', 'doorClock', 'doorEye', 'dreamPlace', 'dronePreview', 'dropCurtain', 'endlessDive',
  'filmChoices', 'filmPoster', 'findEachOther', 'fitFilm', 'fitsRide', 'flameDial', 'foleyPads', 'frontRow', 'goldenSeat', 'groupMosaic', 'groupSkyline', 'groupStreet', 'hallSeat', 'holdYes', 'holoPass', 'hotSeat', 'innerWorld',
  'jewelLight', 'kitchenCity', 'lightMixer', 'liquidVote', 'litWindows', 'liveDial', 'livingTicket', 'livingWindow', 'longExposure', 'materialMe', 'mindFloor', 'multiMe', 'nextBall', 'nightCurve', 'nightRide', 'partyBox',
  'pauseShop', 'peakRibbon', 'petStar', 'photoCuts', 'photoTable', 'photoTrailer', 'photoTunnel', 'pointRoom', 'productDuel', 'rajiOrb', 'replyGalaxy', 'riderHud', 'roomKey', 'roomRadar', 'roundTable', 'routeFilm', 'sceneWords',
  'scoreScene', 'scratchDeck', 'shadowPose', 'shopAisle', 'skillReel', 'stageLights', 'stepInside', 'stickyMarks', 'storyLamp', 'struckMedal', 'studioLight', 'surpriseDish', 'thirdUmpire', 'timeSlice', 'towerOfUs', 'trendStorm',
  'tripGlobe', 'typedAlive', 'unboxMoment', 'voiceSculpture', 'wallPaint', 'washFloor', 'wayRace', 'weekAura',
];
/** For looking at only: what they show comes from the order, the helper and the way. */
const LOOK: LiveKey[] = ['doorClock', 'doorEye', 'riderHud'];
/** Two wait for a photo of the person's own, one for the sound of a song; the ring answers when its rounds are over (frames); a question is chosen while nobody sits in the seat. */
const HOW: Partial<Record<LiveKey, { own?: boolean; wait?: number; tape?: boolean; facts?: object; sweep?: boolean }>> = { colourStorm: { own: true }, petStar: { own: true }, productDuel: { wait: 420 }, scratchDeck: { tape: true }, hotSeat: { facts: { now: null }, wait: 120, sweep: true } };
/** They start with nothing known: an empty answer is a true one. */
const EMPTY_OK: LiveKey[] = ['shadowPose'];
const file: Record<string, string> = Object.fromEntries(parts.flatMap(f => [...read(f).matchAll(/^E\('(\w+)'/gm)].map(m => [m[1]!, f]))), boxes: Record<string, any> = {}; const pageOf = (id: string) => { const f = file[id] ?? parts[0]!; return (boxes[f] ??= vm.runInContext(RUN, part(f))); };
type Run = { px: number[]; told: string; acts: string; real: boolean; takes: boolean[] };
// One look of a few seconds, with the same luck each time. finger: a tap on each touch area by turns, a tap on an open spot, a pull upwards across the picture.
const RUN = `(id,set,finger,how)=>{let z=7;Date.now=()=>${Date.now()}+NOW*1000;Math.random=()=>(z=z*16807%2147483647)/2147483647;const e=ENG.find(q=>q.id===id),told=[],acts=[],was=GLX.run;GLX.run=(n,u,w,h)=>{told.push(n+JSON.stringify(u,(k,v)=>v&&v.px?0:typeof v==='number'?+v.toFixed(3):v));return was(n,u,w,h);};
  try{LV.run='full';LV.act=(n,x)=>acts.push([n,x]);LV.quiet=true;PULSE.length=0;NOW=1;LV.data=null;const real=REAL.includes(id),takes=real?[{},[],{x:1}].map(q=>!!REALLY[id](q)):[];if(real&&!(LV.data=REALLY[id]({...FACTS[id],...how.facts})))throw Error('no line in liveFacts.ts');
    LV.album=WITH_PHOTOS.includes(id)?LL(8).map(i=>{const c=CV(270,360);fill(c.x,i%2?'#a06a50':'#3a5a80',0,0,270,360);return c;}):null;
    if(how.tape){const d=Float32Array.from({length:HZ*4},(_,i)=>Math.sin(i/9)*Math.sin(i/HZ*6));Object.assign(TAPE,{u:LV.data.sound,d,m:measure(d),bad:false,sec:4});}LV.own=!!how.own;const cv=canvas(W,H,true),v=new View(e,Object.assign(fresh(e),set),cv).start(),way=[],go=n=>{for(let i=0;i<n;i++){v.idle=0;v.step(1/30);NOW+=1/30;v.draw();}way.push(cv.px.reduce((a,q)=>a+q,0).toFixed(3));};go(12+(how.wait||0));
    if(finger&&how.sweep)for(let y=50;y<420;y+=20){v.user(180,y,1);go(1);v.user(180,y,0);go(1);}
    for(let k=0;k<12;k++){const h=v.old,kind=k%3,q=kind===0&&h.length?h[(k/3)%h.length]:[0,60+k*53%240,170+k*71%220,0,0],x=q[1]+q[3]/2,y=q[2]+q[4]/2;if(finger)v.user(x,y,1);go(2);if(kind===2)for(let i=1;i<10;i++){if(finger)v.user(x+i*8,y-i*13,1);go(1);}if(finger)v.user(kind===2?x+72:x,kind===2?y-117:y,0);go(3);}
    return{px:[...cv.px].map(q=>+q.toFixed(3)),told:told.join('|')+way.join(),acts:JSON.stringify(acts),real,takes};}finally{GLX.run=was;LV.own=false;}}`;
for (const k of KEYS) test(`${k}: draws, answers a finger, and holds at every limit`, () => {
  const run = pageOf(LIVE[k].id), go = (set: object, finger = true): Run => run(LIVE[k].id, set, finger, HOW[k] ?? {}), rest = go({}, false), used = go({});
  assert.ok(rest.px.some(v => v > 0), 'nothing is drawn'); assert.ok([...rest.px, ...used.px].every(Number.isFinite), 'a colour that is no colour');
  assert.equal(used.px.join() !== rest.px.join() || used.told !== rest.told || used.acts !== '[]', !LOOK.includes(k), 'a finger');
  if (rest.real) assert.deepEqual([...rest.takes], [EMPTY_OK.includes(k), EMPTY_OK.includes(k), EMPTY_OK.includes(k)], 'it draws without facts');
  for (const o of LIVE[k].own as readonly any[]) for (const v of o.t === 'int' ? [o.min / (o.by || 1), o.max / (o.by || 1)] : o.t === 'bool' ? [true, false] : o.options) { const r = go({ [o.c]: v }); assert.ok(r.px.some(q => q > 0), `${o.s} ${v}: nothing is drawn`); assert.ok(r.px.every(Number.isFinite), `${o.s} ${v}`); }
});
test('a short colour is the same colour as its long form', () => { const c = part(parts[0]!); assert.equal(vm.runInContext("rgba('#fff',.28)", c), 'rgba(255,255,255,0.28)'); assert.equal(vm.runInContext("rgba('#1a2b3c')", c), 'rgba(26,43,60,1)'); });
test('a drawn face blinks or speaks only where that picture is there', () => { const c = part(parts[0]!), has = vm.runInContext('HASV', c) as Record<string, string[]>, pics = new Set(readdirSync(new URL('a/', dir))); for (const v of ['blink', 'talk']) for (const n of has[v]!) assert.ok(pics.has(`p_${n}-${v}.webp`), `${n} ${v}`); });
test('one vote is said as one vote', () => { const c = part('g_crowd.js'); assert.equal(vm.runInContext('cwVotes(1)', c), '1 vote'); assert.equal(vm.runInContext('cwVotes(3)', c), '3 votes'); });
