/** LoopVib mood set (owner 26 Dec, "LoopVib Chat — Effects Engine"; features.chatMoodSet / chatSendFx / chatRoomMood, all OFF).
 *  Every emoji is drawn from three choices: mood x shade x pattern = 24 x 16 x 14 = 5,376. The 34 interface icons use the same
 *  shades and patterns (7,616). The owner's own drawings, ported from his prototype; no other company's emoji art.
 *  Text form (message bodies stay plain text): ":joy-mango-dots:" for a mood emoji, ":i_reply-ocean-waves:" for an icon. Every part is
 *  checked against the lists below; a token that fails stays plain text. Never rename or remove an id once shipped: old messages keep it.
 *  Pure, no React: the phone (components/MoodEmoji), the web app (same code through the browser) and admin (admin/src/moodSet.ts,
 *  a copy kept identical by test/moodSet.test.ts) draw from here; backend/app/chat_moods.py holds the same id lists. */

// ---------------------------------------------------------------- registries (from the owner's prototype, unchanged)
// light, base, deep (safe behind white text), ink (faces and glyphs)
export const SHADES: Record<string, readonly [string, string, string, string]> = {
  mango:['#ffe08a','#ffb627','#8f5400','#3a2100'],     tangerine:['#ffd0ad','#ff7f3f','#a33d09','#3d1402'],
  coral:['#ffcbc6','#ff6b61','#b3261e','#420906'],     rose:['#ffc4d6','#f7487f','#b0124a','#42031a'],
  bubblegum:['#ffdcf3','#ff8ad4','#a32a7c','#3f0a2e'], orchid:['#f1d0ff','#c768f2','#7f24ab','#2d0740'],
  grape:['#d5c6ff','#8e63ff','#5b2fd0','#1d0a4f'],     indigo:['#ccd5ff','#5570f5','#2f46c2','#0b1550'],
  ocean:['#b9deff','#2d95f0','#0b5fa8','#04243f'],     ice:['#eefaff','#9fdcf2','#1f6e8c','#07303f'],
  lagoon:['#b6f5ee','#1fc4b8','#08726a','#02302d'],    mint:['#d2fae2','#4fdb93','#127248','#04301d'],
  lime:['#eafbb0','#a6db2b','#4a6b03','#1e2c00'],      sand:['#fbf0db','#e3c392','#7d5b29','#35240b'],
  cocoa:['#e8cdb9','#a8714c','#6e3f22','#260f04'],     slate:['#e2e6f0','#8c98b3','#4c5873','#121826']
};
// each returns [tile width, tile height, artwork, rotation]
const star4 = (x: number, y: number, r: number) =>`M${x} ${y-r}Q${x} ${y} ${x+r} ${y}Q${x} ${y} ${x} ${y+r}Q${x} ${y} ${x-r} ${y}Q${x} ${y} ${x} ${y-r}Z`;
export const PATTERNS: Record<string, (c: { l: string; d: string }) => [number, number, string, number?]> = {
  plain:   () => [100, 100, ''],
  stripes: (c) =>[18,18,`<path d="M0 0h9v18H0z" fill="${c.l}" opacity=".75"/>`,45],
  dots:    (c) =>[20,20,`<circle cx="5" cy="5" r="4.2" fill="${c.d}" opacity=".6"/><circle cx="15" cy="15" r="4.2" fill="${c.d}" opacity=".6"/>`],
  checks:  (c) =>[24,24,`<path d="M0 0h12v12H0zM12 12h12v12H12z" fill="${c.d}" opacity=".5"/>`],
  waves:   (c) =>[28,16,`<path d="M-7 8q7-10 14 0t14 0 14 0" fill="none" stroke="${c.l}" stroke-width="5" opacity=".85"/>`],
  zigzag:  (c) =>[20,17,`<path d="M-2 14 5 4l10 10 10-10" fill="none" stroke="${c.d}" stroke-width="4.5" opacity=".6"/>`],
  grid:    (c) =>[17,17,`<path d="M0 1.500h17M1.500 0v17" stroke="${c.l}" stroke-width="3" opacity=".85"/>`],
  rings:   (c) =>[100,100,[49,40,31,22].map((r,i)=>`<circle cx="50" cy="50" r="${r}" fill="none" stroke="${i%2?c.l:c.d}" stroke-width="4.500" opacity=".6"/>`).join('')],
  confetti:(c) =>[36,36,`<g stroke-width="5" stroke-linecap="round"><path d="M6 7l5 4M27 27l1 6" stroke="${c.d}" opacity=".75"/><path d="M27 7l-5 5M7 26l6-1" stroke="${c.l}"/><path d="M17 19v.01M33 17v.01" stroke="#fff"/></g>`],
  stars:   (c) =>[30,30,`<path d="${star4(8,8,8.5)}${star4(23,23,8.5)}" fill="${c.l}"/>`],
  scales:  (c) =>[22,22,`<g fill="none" stroke="${c.d}" stroke-width="3" opacity=".6"><circle cx="11" cy="0" r="10"/><circle cx="0" cy="11" r="10"/><circle cx="22" cy="11" r="10"/><circle cx="11" cy="22" r="10"/></g>`],
  diamonds:(c) =>[20,28,`<path d="M10 2l8 12-8 12L2 14z" fill="${c.l}" opacity=".8"/>`],
  camo:    (c) =>[52,52,`<path d="M4 8q12-12 21 0t-4 14q-20 4-17-14zM30 34q14-9 18 3t-12 12-6-15z" fill="${c.d}" opacity=".55"/><path d="M31 5q15-3 16 9t-13 7-3-16zM5 32q14-5 15 6T7 47t-2-15z" fill="${c.l}" opacity=".85"/>`],
  bricks:  (c) =>[28,20,`<path d="M0 1.500h28M0 11.500h28M7 1.500v10M21 11.500v10" stroke="${c.d}" stroke-width="3" opacity=".6"/>`]
};

/* silhouettes on a 100 x 100 box */
const polar = (f: (a: number) => number) => {let s='';for(let i=0;i<120;i++){const a=i/120*Math.PI*2,r=f(a);s+=(i?'L':'M')+(50+r*Math.sin(a)).toFixed(1)+' '+(50-r*Math.cos(a)).toFixed(1);}return s+'Z';};
export const SHAPES: Record<string, string> = {
  sun:    polar(a=>39+6*Math.abs(Math.cos(a*5))),
  petal:  polar(a=>36+10*Math.abs(Math.cos(a*3))),
  frill:  polar(a=>40+4.5*Math.cos(a*14)),
  burst:  polar(a=>46-11*Math.abs(((a*12/(2*Math.PI))%1)*2-1)),
  flare:  polar(a=>47-15*Math.abs(((a*8/(2*Math.PI))%1)*2-1)**.9),
  tile:   polar(a=>42/(Math.abs(Math.cos(a))**5+Math.abs(Math.sin(a))**5)**.2),
  hex:    polar(a=>{const k=Math.PI/3,t=((a+k/2)%k)-k/2;return .72*(42/Math.cos(t))+.28*44;}),
  pebble: polar(a=>1/Math.hypot(Math.sin(a)/46,Math.cos(a)/38)),
  slab:   polar(a=>(Math.abs(Math.sin(a)/47)**3.4+Math.abs(Math.cos(a)/33)**3.4)**(-1/3.4)),
  blob:   polar(a=>41+3.6*Math.sin(3*a+.6)+2.4*Math.cos(2*a)),
  wonky:  polar(a=>41+4*Math.sin(2*a+1)+2.6*Math.cos(3*a+.4)),
  jitter: polar(a=>42+1.7*Math.sin(17*a)),
  heart:  'M50 93C20 71 4 54 4 33C4 17 16 7 29 7C38 7 46 12 50 20C54 12 62 7 71 7C84 7 96 17 96 33C96 54 80 71 50 93Z',
  drop:   'M50 4C60 22 89 40 89 63C89 83 71 95 50 95C29 95 11 83 11 63C11 40 40 22 50 4Z',
  cloud:  'M26 87C10 87 3 75 6 64C2 49 13 38 25 40C28 21 42 11 56 15C69 13 81 24 81 37C94 40 99 53 95 64C98 78 89 87 75 87Z',
  puff:   'M25 82C9 83 2 68 9 57C3 43 14 30 27 33C31 17 49 12 60 21C73 14 90 23 88 38C99 45 99 62 88 67C87 81 72 88 61 81C52 90 34 91 25 82Z',
  horned: 'M20 31C13 21 13 11 16 3C25 6 32 11 37 17C45 15 55 15 63 17C68 11 75 6 84 3C87 11 87 21 80 31C88 39 93 48 93 57C93 79 74 95 50 95C26 95 7 79 7 57C7 48 12 39 20 31Z',
  crest:  'M50 8C60 15 75 18 90 17C92 51 85 79 50 96C15 79 8 51 10 17C25 18 40 15 50 8Z',
  melt:   'M10 46C10 21 28 6 50 6C72 6 90 21 90 46V73C90 82 79 82 78 73C77 67 70 67 70 75V87C70 96 58 96 58 87V81C58 75 48 75 48 81V84C48 92 37 92 37 84V76C37 69 29 69 28 77C27 89 10 88 10 74Z',
  gumdrop:'M50 9C74 9 88 34 91 66C92 83 84 92 72 92H28C16 92 8 83 9 66C12 34 26 9 50 9Z'
};

/* face parts */
const K = '{K}', D = '{D}', L = '{L}', PINK = '#ff5f7e';   // shade colours are put in per drawing (ink, deep, light)
const ln = (d: string, w = 4.5, c = K) =>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const fl = (d: string, c = K) =>`<path d="${d}" fill="${c}"/>`;
const eye = (x: number, y: number, a = 5.5, b = 7.5) =>`<g class="ey"><ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" fill="${K}"/><circle cx="${x+1.8}" cy="${y-b*.36}" r="${a*.36}" fill="#fff"/></g>`;
const orb = (x: number, y: number, r: number, px = 0, py = 0, p = 3.4) =>`<g class="ey"><circle cx="${x}" cy="${y}" r="${r}" fill="#fff" stroke="${K}" stroke-width="2.5"/><circle cx="${x+px}" cy="${y+py}" r="${p}" fill="${K}"/></g>`;
const cheeks = (y = 57, o = .55) =>`<g fill="${PINK}" opacity="${o}"><ellipse cx="25" cy="${y}" rx="6" ry="4"/><ellipse cx="75" cy="${y}" rx="6" ry="4"/></g>`;
const heart = (x: number, y: number, s: number, c: string) =>`<path transform="translate(${x} ${y}) scale(${s})" d="M0 9C-8 3-10-1-10-4.500-10-8-7.500-10-5-10-2.500-10-1-8.500 0-6.500 1-8.500 2.500-10 5-10 7.500-10 10-8 10-4.500 10-1 8 3 0 9Z" fill="${c}"/>`;
const star5 = (x: number, y: number, r: number, c: string) =>{let s='';for(let i=0;i<10;i++){const a=i*Math.PI/5,q=i%2?r*.5:r;s+=(i?'L':'M')+(x+q*Math.sin(a)).toFixed(1)+' '+(y-q*Math.cos(a)).toFixed(1);}return `<path d="${s}Z" fill="${c}" stroke="${c}" stroke-width="1.500" stroke-linejoin="round"/>`;};
const grin='M33 56h34c0 13-7 20-17 20s-17-7-17-20z',tongue=fl('M40 71c3-6 17-6 20 0-2.700 3.300-6 5-10 5s-7.300-1.700-10-5z',PINK);
const drip = (x: number, y: number, s = 1) =>`<path transform="translate(${x} ${y}) scale(${s})" d="M0-8C3-3 5.500 0 5.500 3.500A5.500 5.500 0 0 1-5.500 3.500C-5.500 0-3-3 0-8Z" fill="#8fdcff" stroke="#fff" stroke-width="1.500"/>`;
const ex = (s: string) =>`<g class="ex">${s}</g>`;

/* mood: label, silhouette, home shade, home pattern, face, face placement, motion */
export const MOODS: Record<string, [label: string, shape: string, shade: string, pattern: string, face: string, place?: string]> = {
  joy:     ['Sunny','sun','mango','dots',cheeks()+ln('M29 46q7-10 14 0M57 46q7-10 14 0')+fl(grin)+tongue],
  love:    ['Smitten','heart','rose','stars',cheeks(56,.5)+`<g class="ey">${heart(35,44,.85,'#fff')}${heart(65,44,.85,'#fff')}</g>`+fl('M37 58h26c0 9-5 14-13 14s-13-5-13-14z'),'translate(7 -1) scale(.86)'],
  calm:    ['Calm','pebble','mint','waves',cheeks()+ln('M29 45q7 8 14 0M57 45q7 8 14 0')+ln('M41 61q9 7 18 0')],
  party:   ['Party','frill','bubblegum','confetti',cheeks()+eye(36,46)+ln('M58 41l10 5-10 5')+fl(grin)+tongue+ex(`<path d="M36 19 52-3 63 20q-13-5-27-1z" fill="#ffd23f" stroke="${K}" stroke-width="2.500" stroke-linejoin="round"/><path d="M41 12l18 2M47 4l8 2" stroke="${PINK}" stroke-width="3.500"/>`)],
  hype:    ['Hyped','burst','grape','zigzag',`<g class="ey">${star5(36,43,9.5,'#ffe45c')}${star5(64,43,9.5,'#ffe45c')}</g>`+fl('M32 57h36c-1 12-8 18-18 18s-17-6-18-18z')+fl('M35 57h30l-1 5H36z','#fff')],
  cool:    ['Cool','tile','ocean','stripes',fl('M22 36h56v4c0 11-6 16-13 16s-11-4-12-11h-6c-1 7-5 11-12 11s-13-5-13-16z')+ln('M30 42l5 6M62 42l5 6',3,'#fff')+ln('M41 67q12 4 19-4')],
  shy:     ['Shy','petal','coral','plain',cheeks(56,.85)+eye(38,48,4.5,5.5)+eye(62,48,4.5,5.5)+ln('M46 60q4 3 8 0',4)+`<g fill="${L}" stroke="${D}" stroke-width="2.500"><ellipse cx="41" cy="74" rx="8" ry="5.500" transform="rotate(-24 41 74)"/><ellipse cx="59" cy="74" rx="8" ry="5.500" transform="rotate(24 59 74)"/></g>`],
  silly:   ['Silly','wonky','lime','camo',orb(35,42,9.5,2,3,4)+ln('M58 38l11 6-11 6')+ln('M32 58q18 10 36 0')+`<path class="mo" d="M47 62h15v10a7.500 7.500 0 0 1-15 0z" fill="${PINK}"/>`],
  hush:    ['Hush','puff','slate','plain',orb(37,44,8,3.5,0)+orb(63,44,8,3.5,0)+ln('M34 65h32')+ln('M39 61v8M46 61v8M53 61v8M60 61v8',3)+`<circle cx="70" cy="67" r="3.500" fill="${L}" stroke="${K}" stroke-width="2"/>`],
  sleepy:  ['Sleepy','slab','indigo','stars',cheeks(55,.4)+ln('M28 47q7 4 14 0M58 47q7 4 14 0')+`<ellipse class="mo" cx="50" cy="63" rx="5" ry="6" fill="${K}"/>`+ex(ln('M72 5h12L72 18h12',4.5,'#fff')+ln('M90-3h7l-7 8h7',3,'#fff'))],
  dreamy:  ['Dreamy','cloud','orchid','stars',cheeks(58,.6)+eye(37,46,7,9)+eye(63,46,7,9)+ln('M43 64q7 6 14 0')+ex(`<path d="${star4(86,14,10)}${star4(13,24,7)}" fill="#fff"/>`),'translate(4 7) scale(.92)'],
  sad:     ['Blue','drop','ice','waves',ln('M27 36l13-6M73 36l-13-6',4)+eye(36,48,6.5,8.5)+eye(64,48,6.5,8.5)+ln('M40 69q10-9 20 0')+ex(drip(73,63)),'translate(5 13) scale(.9)'],
  lonely:  ['Lonely','gumdrop','cocoa','rings',ln('M29 45h13M58 45h13',4)+`<g class="ey" fill="${K}"><path d="M31 46h10a5 6 0 0 1-10 0zM60 46h10a5 6 0 0 1-10 0z"/></g>`+ln('M44 65q6-3 12 0')+ex(drip(33,58,.7)),'translate(0 7)'],
  angry:   ['Fuming','flare','tangerine','zigzag',ln('M27 37l16 8M73 37l-16 8',5.5)+eye(37,51,4.8,5.5)+eye(63,51,4.8,5.5)+`<rect x="35" y="62" width="30" height="12" rx="4" fill="#fff" stroke="${K}" stroke-width="3"/>`+ln('M35 68h30M43 62v12M50 62v12M57 62v12',2),'translate(6 5) scale(.88)'],
  grumpy:  ['Grumpy','hex','sand','bricks',ln('M27 41h16M57 41h16',5.5)+`<g class="ey" fill="${K}"><path d="M30 44h11a5.500 7 0 0 1-11 0zM59 44h11a5.500 7 0 0 1-11 0z"/></g>`+ln('M38 68q12-9 24 0')],
  shock:   ['Shocked','burst','ice','rings',ln('M28 28q7-5 13-1M72 28q-7-5-13-1',3.5)+orb(35,45,9.5)+orb(65,45,9.5)+`<ellipse class="mo" cx="50" cy="69" rx="7" ry="8.500" fill="${K}"/>`],
  nervous: ['Nervous','jitter','lagoon','grid',orb(36,45,8,-2,2,3)+orb(64,45,8,-2,2,3)+ln('M32 66q4.500-6 9 0t9 0 9 0 9 0',4)+ex(drip(82,24,1.3))],
  confused:['Puzzled','blob','sand','checks',ln('M56 30q8-7 16 0M28 37h13',4)+eye(35,47)+eye(65,44,6.5,8.5)+ln('M39 67q9-7 21 1')+ex(ln('M82 9q0-8 6.500-8T95 8q0 4-6.500 8v3M88.500 26v.01',5,'#fff'))],
  sick:    ['Queasy','melt','lime','waves',ln('M36 43a2 2 0 0 1 3.500 1 5 5 0 0 1-9 1 7.500 7.500 0 0 1 13-5M64 43a2 2 0 0 1 3.500 1 5 5 0 0 1-9 1 7.500 7.500 0 0 1 13-5',3)+ln('M36 63q3.500-5 7 0t7 0 7 0 7 0'),'translate(0 -5)'],
  bored:   ['Bored','slab','slate','bricks',`<g class="ey"><path d="M27 43h16a8 9 0 0 1-16 0zM57 43h16a8 9 0 0 1-16 0z" fill="#fff"/><circle cx="39" cy="46" r="3.300" fill="${K}"/><circle cx="69" cy="46" r="3.300" fill="${K}"/></g>`+ln('M26 43h18M56 43h18')+ln('M42 65h18')],
  focus:   ['Locked in','hex','indigo','grid',fl('M9 27q41-9 82 0v9q-41-9-82 0z',D)+ln('M29 41l14 4M71 41l-14 4')+eye(37,51,5,4.6)+eye(63,51,5,4.6)+ln('M42 67h16')],
  proud:   ['Proud','crest','grape','diamonds',cheeks(56,.5)+ln('M29 47q7-8 14 0M57 47q7-8 14 0')+ln('M39 61q13 10 23-3')+ex(`<path d="M33 19l-3-17 11 7 9-10 9 10 11-7-3 17z" fill="#ffd23f" stroke="${K}" stroke-width="2.500" stroke-linejoin="round"/>`)],
  thanks:  ['Grateful','petal','bubblegum','scales',cheeks()+ln('M29 47q7-9 14 0M57 47q7-9 14 0')+ln('M37 59q13 14 26 0')+ex(heart(13,17,.95,PINK)+heart(88,22,.7,PINK))],
  mischief:['Mischief','horned','coral','diamonds',fl('M26 41l18 7c-2 8-15 7-18-7zM74 41l-18 7c2 8 15 7 18-7z')+ln('M33 62q19 13 34-3')+fl('M55 67.500l4 7 3.500-9z','#fff'),'translate(0 5)']
};
export const MOTION: Record<string, [string, string]> = {
  joy:['1s','50%{transform:translateY(-12%) scale(1.03,.98)}'], love:['1.1s','20%{transform:scale(1.14)}40%{transform:scale(1)}60%{transform:scale(1.1)}'],
  calm:['4s','50%{transform:scale(1.07)}'], party:['1.2s','25%{transform:translateY(-10%) rotate(-10deg)}75%{transform:translateY(-10%) rotate(10deg)}'],
  hype:['.6s','50%{transform:scale(1.13) rotate(4deg)}'], cool:['2.6s','40%,60%{transform:rotate(-9deg) translateX(4%)}'],
  shy:['2.8s','40%,65%{transform:scale(.88) rotate(8deg) translateX(-5%)}'], silly:['1.1s','25%{transform:rotate(-14deg) scale(1.05,.95)}75%{transform:rotate(14deg) scale(.95,1.05)}'],
  hush:['3s','50%{opacity:.5;transform:scale(.94)}'], sleepy:['3.4s','60%{transform:rotate(9deg) translateY(5%)}70%{transform:rotate(-2deg)}'],
  dreamy:['4.4s','33%{transform:translate(4%,-8%)}66%{transform:translate(-4%,-5%)}'], sad:['3s','50%{transform:translateY(7%) scale(1.03,.94)}'],
  lonely:['5s','50%{transform:translateX(-9%) rotate(-4deg)}'], angry:['.32s','25%{transform:translateX(-5%) rotate(-2deg)}75%{transform:translateX(5%) rotate(2deg)}'],
  grumpy:['2.2s','70%{transform:none}80%{transform:scale(1.07,.92)}'], shock:['1.5s','10%{transform:translateY(-16%) scale(1.14)}25%{transform:none}'],
  nervous:['.24s','50%{transform:translate(2.500%,-1%)}'], confused:['2.4s','30%,60%{transform:rotate(16deg)}'],
  sick:['2.6s','25%{transform:skewX(7deg)}75%{transform:skewX(-7deg)}'], bored:['5s','40%,80%{transform:rotate(-11deg) translateY(3%)}'],
  focus:['1.6s','50%{transform:scale(.92)}'], proud:['2s','40%,60%{transform:translateY(-6%) scale(1.09)}'],
  thanks:['2.4s','40%,60%{transform:perspective(200px) rotateX(28deg) translateY(4%)}'], mischief:['2s','25%{transform:translate(-7%,5%)}50%{transform:none}75%{transform:translate(7%,5%)}']
};

/* interface glyphs on a 24 x 24 grid */
export const ICONS: Record<string, string> = {
  react:'M12.500 4A8 8 0 1 0 20 11.500M9 14.500c1.500 2 4.500 2 6 0M9.500 10v.01M14.500 10v.01M19 2.500v6M16 5.500h6',
  reply:'M9 6l-5 5 5 5M4 11h9c4 0 7 2.500 7 7', copy:'M9 9h10v11H9zM15 9V4H5v11h4', pin:'M9 4h6l-1 6 3 3H7l3-3zM12 13v7',
  trash:'M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13', send:'M4 11.500 20 4l-5 16-4-6.500zM11 13.500 20 4', search:'M10.500 4a6.500 6.500 0 1 0 0 13 6.500 6.500 0 0 0 0-13zM15.500 15.500 20 20',
  call:'M6 4h3l2 5-2.500 1.500a11 11 0 0 0 5 5L15 13l5 2v3c0 1-1 2-2 2C10 20 4 14 4 6c0-1 1-2 2-2z', shield:'M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6zM9 12l2 2 4-4',
  attach:'M19 11l-7.500 7.500a4.500 4.500 0 0 1-6.400-6.400L13 4.300a3 3 0 0 1 4.300 4.300l-7.800 7.700a1.500 1.500 0 0 1-2.100-2.100L14 7.500', close:'M6 6l12 12M18 6 6 18',
  smile:'M12 3.500a8.500 8.500 0 1 0 0 17 8.500 8.500 0 0 0 0-17zM8.500 14c1.800 2.500 5.200 2.500 7 0M9 9.500v.5M15 9.500v.5', menu:'M4 7h16M4 12h16M4 17h10',
  palette:'M12 3.500a8.500 8.500 0 0 0 0 17c1.600 0 2-1 1.500-2.200-.6-1.500.3-2.800 2-2.800H18c1.600 0 2.500-1.300 2.500-3C20.500 7.500 17 3.500 12 3.500zM8 10.500v.01M12 7.500v.01M16 10.500v.01',
  mute:'M5 9h3l5-4v14l-5-4H5zM17 10l4 4M21 10l-4 4', ban:'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM6.500 6.500l11 11', check:'M5 12.500l4.500 4.500L19 7',
  horn:'M4 10v4h3l9 5V5l-9 5zM19.500 9c1.300 1.700 1.300 4.300 0 6M8 14.500 9 19', chart:'M5 20v-9M12 20V4M19 20v-6', shuffle:'M4 7h4l8 10h4M4 17h4l2-2.500M14 9.500 16 7h4M18 4.500 20.500 7 18 9.500M18 14.500l2.500 2.500-2.500 2.500',
  heart:'M12 20C6 15.500 3.500 12 3.500 8.700 3.500 6 5.500 4 8 4c1.700 0 3.100.9 4 2.300C12.900 4.900 14.300 4 16 4c2.500 0 4.500 2 4.500 4.700C20.500 12 18 15.500 12 20z', big:'M3 19 8.500 5 14 19M5 14.500h7M16 19l2.500-7 2.500 7M17 16.500h3',
  chat:'M4 5h16v11h-9l-4 4v-4H4zM8.500 10.500v.01M12 10.500v.01M15.500 10.500v.01', ticks:'M2.500 13l4 4L15 8M11.500 16l1 1L21 8', cursor:'M6 4l12 8-5.500 1.200L9.500 19z',
  glow:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2.500v2M12 19.500v2M2.500 12h2M19.500 12h2M5.300 5.300l1.400 1.400M17.300 17.300l1.400 1.400M5.300 18.700l1.400-1.400M17.300 6.700l1.400-1.400',
  blink:'M13 3 5 14h6l-1 7 8-11h-6z', drift:'M3 9h11a3 3 0 1 0-3-3M3 14h15a3 3 0 1 1-3 3M3 19h6', hush:'M4 12h16M7.500 9.500v5M12 9.500v5M16.500 9.500v5', post:'M5 4h14v16H5zM8.500 8.500h7M8.500 12h7M8.500 15.500h4',
  slam:'M12 3v11M7 10l5 5 5-5M4 20h16', pop:'M4 20 9 8l7 7zM14 6c0-2 1-3 3-3M18 10c2 0 3 1 3 3M15 9l4-4', shake:'M9 4h6v16H9zM5 8v8M19 8v8', ripple:'M12 12v.01M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 3.500a8.500 8.500 0 1 0 0 17 8.500 8.500 0 0 0 0-17z'
};
// ---------------------------------------------------------------- ids, in the order they shipped (only ever appended to)
export const SHADE_IDS: readonly string[] = Object.keys(SHADES);
export const PATTERN_IDS: readonly string[] = Object.keys(PATTERNS);
export const MOOD_IDS: readonly string[] = Object.keys(MOODS);
export const ICON_IDS: readonly string[] = Object.keys(ICONS);
export const MOOD_COUNT = MOOD_IDS.length * SHADE_IDS.length * PATTERN_IDS.length;      // 5,376
export const ICON_COUNT = ICON_IDS.length * SHADE_IDS.length * PATTERN_IDS.length;      // 7,616
const own = (o: object, k: string) => Object.prototype.hasOwnProperty.call(o, k);
export const cap = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);

// ---------------------------------------------------------------- tokens
export type MoodTok = { icon: boolean; id: string; shade: string; pattern: string; raw: string };
export type MoodPart = { text: string } | { tok: MoodTok };
const TOKEN_SRC = ':(i_)?([a-z]+)-([a-z]+)-([a-z]+):';
/** A new RegExp each time: a shared /g one keeps its lastIndex between callers. */
export const tokenRe = () => new RegExp(TOKEN_SRC, 'g');
export const validTok = (icon: boolean, id: string, shade: string, pattern: string): boolean => own(icon ? ICONS : MOODS, id) && own(SHADES, shade) && own(PATTERNS, pattern);
export const tokenOf = (id: string, shade: string, pattern: string, icon = false): string => `:${icon ? 'i_' : ''}${id}-${shade}-${pattern}:`;
/** The whole string is one valid token, or null. */
export function readToken(raw: unknown): MoodTok | null {
  if (typeof raw !== 'string' || raw.length > 60) return null;
  const m = new RegExp(`^${TOKEN_SRC}$`).exec(raw);
  return m && validTok(!!m[1], m[2], m[3], m[4]) ? { icon: !!m[1], id: m[2], shade: m[3], pattern: m[4], raw } : null;
}
/** A mood in its home shade and pattern, e.g. joy -> ":joy-mango-dots:". */
export const home = (m: string): string => (own(MOODS, m) ? tokenOf(m, MOODS[m][2], MOODS[m][3]) : '');
/** Cheap first look before splitting. */
export const hasMoodToken = (s: string): boolean => !!s && s.includes(':') && splitMood(s).some(p => 'tok' in p);
/** Plain runs and valid tokens; a token that fails validation stays in the text, as it was typed. */
export function splitMood(s: string): MoodPart[] {
  if (!s) return [];
  if (!s.includes(':')) return [{ text: s }];
  const out: MoodPart[] = []; let at = 0;
  for (const m of s.matchAll(tokenRe())) {
    if (!validTok(!!m[1], m[2], m[3], m[4])) continue;
    if (m.index! > at) out.push({ text: s.slice(at, m.index) });
    out.push({ tok: { icon: !!m[1], id: m[2], shade: m[3], pattern: m[4], raw: m[0] } });
    at = m.index! + m[0].length;
  }
  if (at < s.length) out.push({ text: s.slice(at) });
  return out.reduce<MoodPart[]>((a, p) => { const l = a[a.length - 1]; if ('text' in p && l && 'text' in l) l.text += p.text; else a.push(p); return a; }, []);
}
/** What a token is called when read out or copied: the mood's label ("Sunny") or the icon's name. */
export const tokLabel = (t: MoodTok): string => (t.icon ? cap(t.id) : MOODS[t.id][0]);
/** Long name for screen readers and the picker preview: "Sunny, mango dots". */
export const tokName = (t: MoodTok): string => `${tokLabel(t)}${t.icon ? ' icon' : ''}, ${t.shade} ${t.pattern}`;
/** Copy, previews and notifications: every valid token becomes its label; anything else stays as typed. */
export const moodPlain = (s: string): string => splitMood(s).map(p => ('text' in p ? p.text : tokLabel(p.tok))).join('');
/** The valid tokens of a text, in order. */
export const moodTokens = (s: string): string[] => splitMood(s).flatMap(p => ('tok' in p ? [p.tok.raw] : []));

// ---------------------------------------------------------------- big emoji: a message of 1 to 3 emoji and nothing else
const isPict = (cp: number) => /\p{Extended_Pictographic}/u.test(String.fromCodePoint(cp));
const isRI = (cp: number) => cp >= 0x1f1e6 && cp <= 0x1f1ff;
const JOINS = (cp: number) => cp === 0xfe0f || cp === 0xfe0e || (cp >= 0x1f3fb && cp <= 0x1f3ff) || (cp >= 0xe0020 && cp <= 0xe007f) || cp === 0x20e3;
/** How many emoji the text is: tokens plus normal emoji. Anything else in it (a letter, a digit, a sign) makes it 99. */
export function units(s: string): number {
  const parts = splitMood(s); let n = 0; let rest = '';
  for (const p of parts) { if ('tok' in p) n++; else rest += p.text; }
  rest = rest.replace(/\s/g, '');
  if (!rest) return n;
  const cps = [...rest].map(c => c.codePointAt(0)!); let joined = false, ri = 0;
  for (const cp of cps) {
    if (cp === 0x200d) { joined = true; continue; }
    if (JOINS(cp)) continue;
    if (isRI(cp)) { if (ri++ % 2 === 0) n++; joined = false; continue; }      // a flag is two regional letters
    if (!isPict(cp)) return 99;
    if (!joined) n++;
    joined = false;
  }
  return n;
}
export const isBig = (s: string): boolean => !!s && s.trim() !== '' && units(s) <= 3;

// ---------------------------------------------------------------- the switches' gates (config block chatMoodSet, admin "Chat moods and effects")
/** ONE list of send effects (37): the chat spec's nine, with glow renamed "ember" and hush renamed "foggy" before anything shipped, and the 28 of
 *  the owner's "social engines" page. Ids are final once joined (old messages keep them): append only, never rename or remove. */
export const EFFECT_IDS = [
  'ember', 'paper_plane', 'origami', 'rubber_stamp', 'zip_open', 'stage_light', 'lift_doors', 'domino', 'heavy', 'drift', 'slam', 'post',
  'popcorn', 'jelly', 'key_clack', 'magnet', 'crowd_wave', 'heartline', 'slot_spin', 'sand', 'sign_shop', 'ink_drop', 'sky_lanterns', 'kite_tail',
  'rangoli_burst', 'word_train', 'drum_roll', 'blink', 'pop', 'shake', 'ripple',
  'foggy', 'scratch_ticket', 'two_thumbs', 'mirror_note', 'candle_read', 'ribbon_box',
] as const;
export type EffectId = typeof EFFECT_IDS[number];
/** The picker's three groups: how the message arrives, what it plays once it is there, and how it stays hidden until a gesture opens it. */
export type FxGroup = 'arrive' | 'play' | 'hide';
export const FX_GROUPS: readonly FxGroup[] = ['arrive', 'play', 'hide'];
/** group; how long it plays (ms); its chip picture (an icon id, or a mood token); the moods that fall when the message has none; how many fall. */
export type FxDef = { group: FxGroup; ms: number; pic: string; moods: string[]; rain: number };
const fd = (group: FxGroup, ms: number, pic: string, moods: string[] = [], rain = 0): FxDef => ({ group, ms, pic, moods, rain });
export const EFFECTS: Record<EffectId, FxDef> = {
  ember: fd('arrive', 2200, 'glow', ['hype', 'dreamy'], 20), paper_plane: fd('arrive', 1700, 'send'), origami: fd('arrive', 1500, ':dreamy-orchid-diamonds:'),
  rubber_stamp: fd('arrive', 1100, 'check'), zip_open: fd('arrive', 1300, ':mischief-grape-zigzag:'), stage_light: fd('arrive', 2000, ':cool-indigo-stars:'),
  lift_doors: fd('arrive', 2300, ':calm-sand-grid:'), domino: fd('arrive', 1500, ':focus-slate-dots:'), heavy: fd('arrive', 900, ':grumpy-cocoa-bricks:'),
  drift: fd('arrive', 1500, 'drift', ['calm', 'dreamy'], 20), slam: fd('arrive', 550, 'slam', ['angry', 'hype'], 20), post: fd('arrive', 900, 'post', ['proud', 'focus'], 20),
  popcorn: fd('play', 1300, ':joy-mango-dots:'), jelly: fd('play', 900, ':silly-lime-waves:'), key_clack: fd('play', 1600, ':focus-indigo-grid:'),
  magnet: fd('play', 1300, ':love-rose-rings:'), crowd_wave: fd('play', 2000, ':hype-grape-stripes:'), heartline: fd('play', 2000, 'heart'),
  slot_spin: fd('play', 1700, ':shock-bubblegum-stars:'), sand: fd('play', 1700, ':calm-sand-dots:'), sign_shop: fd('play', 1700, ':cool-orchid-zigzag:'),
  ink_drop: fd('play', 1500, ':sad-indigo-plain:'), sky_lanterns: fd('play', 2600, ':dreamy-indigo-stars:'), kite_tail: fd('play', 2400, ':joy-ocean-stripes:'),
  rangoli_burst: fd('play', 2200, ':thanks-rose-diamonds:', ['party', 'joy', 'thanks'], 16), word_train: fd('play', 1900, ':calm-mint-rings:'),
  drum_roll: fd('play', 2600, ':hype-tangerine-confetti:', ['party', 'hype'], 20), blink: fd('play', 2700, 'blink', ['shock', 'hype'], 20),
  pop: fd('play', 500, 'pop', ['party', 'joy', 'silly'], 34), shake: fd('play', 600, 'shake', ['nervous', 'shock'], 20), ripple: fd('play', 3200, 'ripple', ['calm', 'cool'], 20),
  foggy: fd('hide', 600, 'hush'), scratch_ticket: fd('hide', 600, ':hype-mango-checks:'), two_thumbs: fd('hide', 600, ':shy-coral-plain:'),
  mirror_note: fd('hide', 700, ':confused-lagoon-checks:'), candle_read: fd('hide', 800, ':dreamy-tangerine-stars:'), ribbon_box: fd('hide', 800, ':party-rose-confetti:'),
};
/** The effects that keep the words hidden until a gesture, a single tap or the screen reader's activate opens them. */
export const HIDE_FX: readonly EffectId[] = EFFECT_IDS.filter(f => EFFECTS[f].group === 'hide');
export const isHideFx = (x: unknown): boolean => typeof x === 'string' && (HIDE_FX as readonly string[]).includes(x);
/** Plain English name and line for each effect (the admin page shows these; the app's own words go through $t with the same text, test/sendFxRule). */
export const FX_TEXT: Record<EffectId, readonly [name: string, line: string]> = {
  ember: ['Ember', 'Warms up from the edges and lets off sparks'], paper_plane: ['Paper plane', 'Flies in, lands and unfolds into your message'],
  origami: ['Origami', 'Four folds open one after another'], rubber_stamp: ['Rubber stamp', 'A big stamp drops and leaves your words in ink'],
  zip_open: ['Zip open', 'A zipper runs across and the bubble opens'], stage_light: ['Stage light', 'The room goes dark and a beam finds your words'],
  lift_doors: ['Lift doors', 'Counts the floors, then the doors slide open'], domino: ['Domino', 'Letter tiles stand up one after another'],
  heavy: ['Heavy', 'Lands so hard that the chat shakes and cracks'], drift: ['Drift', 'Floats in from the side'], slam: ['Slam', 'Smashes in oversized'],
  post: ['Post', 'Unfolds like a notice board'], popcorn: ['Popcorn', 'Letters pop up out of the pan'], jelly: ['Jelly', 'Wobbles like jelly every time it is touched'],
  key_clack: ['Key clack', 'Each letter is a key that gets pressed'], magnet: ['Magnet', 'Scattered letters fly together'], crowd_wave: ['Crowd wave', 'A tiny crowd holds up your letters'],
  heartline: ['Heartline', 'Beats in time with a pulse line'], slot_spin: ['Slot spin', 'Letters spin like reels and lock in'], sand: ['Sand', 'Grains blow in and settle into words'],
  sign_shop: ['Sign shop', 'Flickers on like a shop sign at night'], ink_drop: ['Ink drop', 'A drop falls, spreads and shows the words'],
  sky_lanterns: ['Sky lanterns', 'Every word floats up on its own lantern'], kite_tail: ['Kite tail', 'Your words fly on the tail of a kite'],
  rangoli_burst: ['Rangoli burst', 'A powder pattern blooms behind your words'], word_train: ['Word train', 'Your words roll in, one carriage each'],
  drum_roll: ['Drum roll', 'Counts three, two, one, then boom'], blink: ['Blink', 'Blinks three times when it arrives'], pop: ['Pop', 'A confetti burst'],
  shake: ['Shake', 'Shakes the bubble'], ripple: ['Ripple', 'Rings spread out'],
  foggy: ['Foggy window', 'Hidden by mist until they wipe it clear'], scratch_ticket: ['Scratch ticket', 'Rub off the silver to see the message'],
  two_thumbs: ['Two thumbs', 'Opens while they hold it with two fingers'], mirror_note: ['Mirror note', 'Written backwards; tap to turn it round'],
  candle_read: ['Candle read', 'Invisible until a flame passes underneath'], ribbon_box: ['Ribbon box', 'Pull the bow and the lid pops off'],
};
/** An effect's chip picture: its icon in the icon style, or its own mood emoji. */
export const fxPic = (f: EffectId, style: 'own' | 'room' = 'own', roomMood?: string | null): string => (EFFECTS[f].pic.startsWith(':') ? EFFECTS[f].pic : iconTok(EFFECTS[f].pic, style, roomMood));
export const isEffect = (x: unknown): x is EffectId => typeof x === 'string' && (EFFECT_IDS as readonly string[]).includes(x);
/** Falling pieces on the phone at most (the web page allows 60). */
export const PHONE_RAIN_MAX = 24;
export const QUICK_MOODS = ['love', 'joy', 'silly', 'shock', 'sad', 'angry', 'hype', 'thanks', 'party', 'cool'];
/** Magic words (features.chatMagicWords, child of chatSendFx, OFF): a phrase in a new message plays one effect full screen. lang is the admin's label. */
export type MagicRow = { phrase: string; lang: string; fx: EffectId; on: boolean };
export const MAGIC_MAX = 100;
export type MoodGates = { moodsOff: string[]; shadesOff: string[]; patternsOff: string[]; effectsOn: string[]; magic: MagicRow[]; stdOff: string[]; particles: boolean; jumbo: boolean; iconStyle: 'own' | 'room'; sides: { hush: boolean; glow: boolean; web: boolean } };
export const GATES_DEFAULT: MoodGates = { moodsOff: [], shadesOff: [], patternsOff: [], effectsOn: [], magic: [], stdOff: [], particles: true, jumbo: true, iconStyle: 'own', sides: { hush: true, glow: true, web: true } };
const ids = (v: unknown, known: readonly string[]) => (Array.isArray(v) ? known.filter(k => v.includes(k)) : []);
/** Magic word rows as the app reads them: a phrase (1 to 40 characters), a label, an effect outside the hide group; anything else is dropped. */
export function cleanMagic(v: unknown): MagicRow[] {
  if (!Array.isArray(v)) return [];
  return v.slice(0, MAGIC_MAX).flatMap((r: any): MagicRow[] => {
    const phrase = typeof r?.phrase === 'string' ? r.phrase.trim().replace(/\s+/g, ' ') : '';
    if (!phrase || phrase.length > 40 || !isEffect(r?.fx) || EFFECTS[r.fx as EffectId].group === 'hide') return [];
    return [{ phrase, lang: typeof r.lang === 'string' && r.lang.trim() ? r.lang.trim().slice(0, 8) : 'any', fx: r.fx, on: r.on === true }];
  });
}
/** What the app reads from config.chatMoodSet; anything missing or unreadable takes the default (moods on inside the main switches, effects off). */
export function cleanGates(v: any): MoodGates {
  const o = v && typeof v === 'object' && !Array.isArray(v) ? v : {};
  const sd = o.sides && typeof o.sides === 'object' ? o.sides : {};
  return { moodsOff: ids(o.moodsOff, MOOD_IDS), shadesOff: ids(o.shadesOff, SHADE_IDS), patternsOff: ids(o.patternsOff, PATTERN_IDS), effectsOn: ids(o.effectsOn, EFFECT_IDS), magic: cleanMagic(o.magic), stdOff: Array.isArray(o.stdOff) ? o.stdOff.filter((x: unknown) => typeof x === 'string') : [],
    particles: o.particles !== false, jumbo: o.jumbo !== false, iconStyle: o.iconStyle === 'room' ? 'room' : 'own', sides: { hush: sd.hush !== false, glow: sd.glow !== false, web: sd.web !== false } };
}
export const onMoods = (g: MoodGates) => MOOD_IDS.filter(k => !g.moodsOff.includes(k));
export const onShades = (g: MoodGates) => SHADE_IDS.filter(k => !g.shadesOff.includes(k));
export const onPatterns = (g: MoodGates) => PATTERN_IDS.filter(k => !g.patternsOff.includes(k));
/** Effects are off one by one until the admin switches each on (every effect gate defaults to OFF, inside features.chatSendFx). */
export const onEffects = (g: MoodGates): EffectId[] => EFFECT_IDS.filter(k => g.effectsOn.includes(k));
/** "N of 5,376 mood emoji are live". */
export const liveCount = (g: MoodGates): number => onMoods(g).length * onShades(g).length * onPatterns(g).length;

// ---------------------------------------------------------------- the picker
/** Every combination for the rows chosen ("" = All), walking shades and patterns diagonally so neighbours always differ. */
export function combos(subjects: readonly string[], shades: readonly string[], patterns: readonly string[], icon = false): string[] {
  const out: string[] = []; const a = subjects, s = shades, p = patterns;
  if (!a.length || !s.length || !p.length) return out;
  for (let q = 0; q < p.length; q++) for (let r = 0; r < s.length; r++) for (let k = 0; k < a.length; k++) out.push(tokenOf(a[k], s[(r + k * 3) % s.length], p[(q + r + k * 5) % p.length], icon));
  return out;
}
const pickOne = <T,>(l: readonly T[], rnd: () => number): T => l[Math.floor(rnd() * l.length) % l.length];
/** "Surprise me": one random token from what is switched on. */
export const surprise = (subjects: readonly string[], shades: readonly string[], patterns: readonly string[], icon = false, rnd: () => number = Math.random): string =>
  subjects.length && shades.length && patterns.length ? tokenOf(pickOne(subjects, rnd), pickOne(shades, rnd), pickOne(patterns, rnd), icon) : '';
/** A falling piece: the same mood, a random enabled shade and pattern. */
export function remix(tok: string, shades: readonly string[], patterns: readonly string[], rnd: () => number = Math.random): string {
  const t = readToken(tok); if (!t || t.icon) return tok;
  return tokenOf(t.id, shades.length ? pickOne(shades, rnd) : t.shade, patterns.length ? pickOne(patterns, rnd) : t.pattern);
}
/** What falls for an effect: the message's own tokens, else the effect's moods (switched-on ones) in random shades and patterns. */
export function rainSet(fx: EffectId, text: string, g: MoodGates): { set: string[]; mix: boolean } {
  const mine = moodTokens(text).filter(t => !readToken(t)!.icon);
  if (mine.length) return { set: mine, mix: false };
  return { set: EFFECTS[fx].moods.filter(m => !g.moodsOff.includes(m)).map(home), mix: true };
}
/** Interface icons: each has a shade and pattern of its own, or all follow the chat mood. */
export function iconTok(i: string, style: 'own' | 'room' = 'own', roomMood?: string | null): string {
  const n = Math.max(0, ICON_IDS.indexOf(i)); const p = PATTERN_IDS[(n * 5 + 2) % PATTERN_IDS.length];
  const s = style === 'room' && roomMood && own(MOODS, roomMood) ? MOODS[roomMood][2] : SHADE_IDS[(n * 7 + 1) % SHADE_IDS.length];
  return tokenOf(own(ICONS, i) ? i : 'smile', s, p, true);
}

// ---------------------------------------------------------------- movement (the prototype's keyframes, read once into numbers the phone can play)
export type MoveFrame = { at: number; tx: number; ty: number; sx: number; sy: number; rot: number; rx: number; skx: number; op: number };
export type Move = { ms: number; frames: MoveFrame[]; persp: number };
const REST: Omit<MoveFrame, 'at'> = { tx: 0, ty: 0, sx: 1, sy: 1, rot: 0, rx: 0, skx: 0, op: 1 };
const num = (s: string) => parseFloat(s);
function readTransform(t: string, f: Omit<MoveFrame, 'at'>, keep: { persp: number }) {
  for (const m of t.matchAll(/([a-zA-Z]+)\(([^)]*)\)/g)) {
    const a = m[2].split(',').map(x => x.trim());
    switch (m[1]) {
      case 'translateY': f.ty = num(a[0]) / 100; break;      // per cent of the emoji's own size
      case 'translateX': f.tx = num(a[0]) / 100; break;
      case 'translate': f.tx = num(a[0]) / 100; f.ty = num(a[1] ?? '0') / 100; break;
      case 'scale': f.sx = num(a[0]); f.sy = num(a[1] ?? a[0]); break;
      case 'rotate': f.rot = num(a[0]); break;
      case 'rotateX': f.rx = num(a[0]); break;
      case 'skewX': f.skx = num(a[0]); break;
      case 'perspective': keep.persp = num(a[0]); break;
    }
  }
}
/** One mood's movement: duration and frames from 0 to 1 (the frames a keyframe leaves out rest, as in CSS). */
export function moveOf(mood: string): Move | null {
  const m = MOTION[mood]; if (!m) return null;
  const ms = Math.round(num(m[0]) * (m[0].endsWith('ms') ? 1 : 1000)); const keep = { persp: 0 }; const frames: MoveFrame[] = [];
  for (const blk of m[1].split('}').filter(Boolean)) {
    const [stops, decl] = blk.split('{'); const f = { ...REST };
    for (const d of decl.split(';')) { const [k, v] = d.split(':'); if (!v) continue; if (k.trim() === 'transform' && v.trim() !== 'none') readTransform(v, f, keep); if (k.trim() === 'opacity') f.op = num(v); }
    for (const st of stops.split(',')) frames.push({ at: num(st) / 100, ...f });
  }
  if (!frames.some(f => f.at === 0)) frames.push({ at: 0, ...REST });
  if (!frames.some(f => f.at === 1)) frames.push({ at: 1, ...REST });
  return { ms, frames: frames.sort((a, b) => a.at - b.at), persp: keep.persp };
}

// ---------------------------------------------------------------- drawing: one self-contained SVG (the phone parses it once per token)
const fill = (s: string, sh: readonly [string, string, string, string]) => s.split('{K}').join(sh[3]).split('{D}').join(sh[2]).split('{L}').join(sh[0]);
/** The pattern tile of one shade + pattern pair; its id names both, so the same id always holds the same picture. */
export function patternDef(shade: string, pattern: string): string {
  const c = SHADES[shade]; const [w, h, art, rot] = PATTERNS[pattern]({ l: c[0], d: c[2] });
  return `<pattern id="pt-${shade}-${pattern}" width="${w}" height="${h}" patternUnits="userSpaceOnUse"${rot ? ` patternTransform="rotate(${rot})"` : ''}>${art}</pattern>`;
}
export const glowDef = (shade: string): string => { const b = SHADES[shade][1]; return `<radialGradient id="gl-${shade}" cx=".5" cy=".55" r=".5"><stop offset=".25" stop-color="${b}" stop-opacity=".88"/><stop offset=".62" stop-color="${b}" stop-opacity=".55"/><stop offset=".85" stop-color="${b}" stop-opacity="0"/></radialGradient>`; };
const defCache = new Map<string, string>();
/** Built once per shade + pattern pair and kept (never rebuilt for every cell). */
export function pairDefs(shade: string, pattern: string): string {
  const k = `${shade}-${pattern}`; let d = defCache.get(k);
  if (d === undefined) { d = pattern === 'plain' ? '' : patternDef(shade, pattern) + glowDef(shade); defCache.set(k, d); }
  return d;
}
/** Silhouette, base fill, pattern, radial glow, edge stroke. */
function bodyOf(shape: string, shade: string, pattern: string, edge: number): string {
  const c = SHADES[shade]; const u = `<use href="#sh-${shape}"`;      // the silhouette is defined once per drawing and used four times
  return `${u} fill="${c[1]}"/>${pattern === 'plain' ? '' : `${u} fill="url(#pt-${shade}-${pattern})"/>${u} fill="url(#gl-${shade})"/>`}${u} fill="none" stroke="${c[2]}" stroke-width="${edge}"/>`;
}
const faceOf = (m: string) => { const x = MOODS[m]; return x[5] ? `<g transform="${x[5]}">${x[4]}</g>` : x[4]; };
const svgCache = new Map<string, string>();
/** The whole picture of a valid token, or '' for anything else. Kept per token (at most 800). */
export function moodSvg(token: string | MoodTok): string {
  const t = typeof token === 'string' ? readToken(token) : token; if (!t) return '';
  const hit = svgCache.get(t.raw); if (hit !== undefined) return hit;
  const sh = SHADES[t.shade]; const shape = t.icon ? 'tile' : MOODS[t.id][1]; const defs = `<path id="sh-${shape}" d="${SHAPES[shape]}"/>${pairDefs(t.shade, t.pattern)}`;
  const inner = t.icon ? `${bodyOf('tile', t.shade, t.pattern, 4)}<path d="${ICONS[t.id]}" transform="translate(17 17) scale(2.750)" fill="none" stroke="${sh[3]}" stroke-width="2.500" stroke-linecap="round" stroke-linejoin="round"/>`
    : bodyOf(MOODS[t.id][1], t.shade, t.pattern, 3) + fill(faceOf(t.id), sh);
  const out = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" overflow="visible"><defs>${defs}</defs>${inner}</svg>`;
  if (svgCache.size > 800) svgCache.clear();
  svgCache.set(t.raw, out); return out;
}
/** A round swatch for the shade and pattern rows. */
export const swatchSvg = (shade: string, pattern: string): string => own(SHADES, shade) && own(PATTERNS, pattern)
  ? `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs>${pairDefs(shade, pattern)}</defs><circle cx="50" cy="50" r="48" fill="${SHADES[shade][1]}"/>${pattern === 'plain' ? '' : `<circle cx="50" cy="50" r="48" fill="url(#pt-${shade}-${pattern})"/>`}</svg>` : '';
/** The room's colours from a chat mood (chatRoomMood): accent light/base/deep and the wallpaper pattern. */
export function roomLook(mood: string | null | undefined): { light: string; base: string; deep: string; ink: string; shade: string; pattern: string; token: string } | null {
  if (!mood || !own(MOODS, mood)) return null;
  const [, , s, p] = MOODS[mood]; const c = SHADES[s];
  return { light: c[0], base: c[1], deep: c[2], ink: c[3], shade: s, pattern: p, token: home(mood) };
}
/** A low-opacity tile of the room's pattern, for the wallpaper. */
export const wallSvg = (shade: string, pattern: string, opacity = 0.14): string => pattern === 'plain' || !own(SHADES, shade) || !own(PATTERNS, pattern) ? ''
  : `<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%"><defs>${patternDef(shade, pattern)}</defs><rect width="100%" height="100%" fill="url(#pt-${shade}-${pattern})" opacity="${opacity}"/></svg>`;
