// The photo filters of the social engines page (owner 26 Dec 2026: 30; 27 Dec: the 14 modern ones; features.artFilters, OFF): each one remakes a photo, drawn on this phone by lib/glBake.
// Pure: names, each filter's own control, and the shaders. A finished photo is a new JPEG, so everybody sees the same, also in an older app and on the web.
// Shader units: the photo is 220 wide and HH high, whatever its real size, so strokes and dots look the same on a small and a big photo.
// T: seconds (the moving ones). v: the filter's own control. A: strength, 0 to 1.
export type Art = { id: string; name: string; does: string; group: ArtGroup; own: { label: string; min: number; max: number; step: number; v: number; unit: string }; moves?: boolean; word?: boolean; second?: boolean };
export const ART_GROUPS = ['Modern', 'Light', 'Film and print', 'Drawn by hand', 'Bent worlds'] as const; export type ArtGroup = (typeof ART_GROUPS)[number];
const a = (id: string, name: string, does: string, group: ArtGroup, own: [string, number, number, number, number, string?], more: Partial<Art> = {}): Art => ({ id, name, does, group, own: { label: own[0], min: own[1], max: own[2], step: own[3], v: own[4], unit: own[5] ?? '' }, ...more });
const M = { moves: true };
export const ARTS: Art[] = [
  a('arskin', "Studio skin", "Even skin and soft light, eyes and hair stay sharp", 'Modern', ["Smoothness", 0, 100, 5, 55, "%"]),
  a('arflash', "Night flash", "A pocket camera's flash: bright in front, dark behind", 'Modern', ["Flash", 10, 100, 5, 60, "%"]),
  a('ardigicam', "Digicam", "An early digital camera: cool, sharp and a little noisy", 'Modern', ["Noise", 0, 100, 5, 45, "%"]),
  a('arhalation', "Red halo", "Cinema film: a warm red glow round every light", 'Modern', ["Halo", 0, 100, 5, 60, "%"]),
  a('ardream', "Dream glow", "Soft light spills out of everything bright", 'Modern', ["Glow", 0, 100, 5, 55, "%"]),
  a('archrome', "Liquid chrome", "Bright metal poured over the picture", 'Modern', ["Shine", 0, 100, 5, 55, "%"], M),
  a('arduotone', "Two tones", "Deep violet shadows, peach light, nothing between", 'Modern', ["Colour turn", 0, 100, 5, 20, "%"]),
  a('ardrift', "Long exposure", "The scene streaks past, the middle stays still", 'Modern', ["Movement", 5, 100, 5, 45, "%"]),
  a('arrush', "Zoom rush", "Speed lines pull towards the middle", 'Modern', ["Speed", 5, 100, 5, 45, "%"]),
  a('arfilm800', "Film 800", "Fast colour film: open shadows, warm light, real grain", 'Modern', ["Grain", 0, 100, 5, 45, "%"]),
  a('arafterdark', "After dark", "Violet shadows and cyan light, like a street of signs", 'Modern', ["Neon", 0, 100, 5, 60, "%"]),
  a('arheat', "Heat map", "Every shade as a temperature, from ink blue to white", 'Modern', ["Heat", 0, 100, 5, 50, "%"]),
  a('arstreet', "Street lens", "A wide lens held close, with the edge colours of real glass", 'Modern', ["Width", 10, 100, 5, 50, "%"]),
  a('arclear', "Clear air", "Haze goes, sky and stone get their detail back", 'Modern', ["Clarity", 0, 100, 5, 55, "%"]),
  a('armango', 'Mango light', 'Ripe orange sun that soaks into the shadows', 'Light', ['Sun height', 0, 100, 5, 25, '%'], M),
  a('armonsoon', 'Monsoon glass', 'Seen through a wet window, drops and all', 'Light', ['Raindrops', 0, 90, 5, 45], M),
  a('arcoffee', 'Filter coffee', 'Dark roast shadows with a milky froth', 'Light', ['Milk', 0, 100, 5, 45, '%'], M),
  a('arswim', 'Midnight swim', 'Deep blue with moving ripples of light', 'Light', ['Ripple light', 0, 100, 5, 60, '%'], M),
  a('arrose', 'Rose milk', 'Sweet pink haze with soft edges', 'Light', ['Haze', 0, 100, 5, 55, '%'], M),
  a('arneem', 'Neem shade', 'Green afternoon under moving leaves', 'Light', ['Leaf shadow', 0, 100, 5, 60, '%'], M),
  a('arbulbs', 'Festival bulbs', 'Bright colour under strings of lamps', 'Light', ['Lamps', 4, 24, 1, 13], M),
  a('arblind', 'Blind light', 'Warm bars of sun through a window blind', 'Light', ['Bar width', 10, 60, 2, 28], M),
  a('arreel', 'Silver reel', 'Old cinema: scratches, flicker and a round fade', 'Film and print', ['Scratches', 0, 100, 5, 50, '%'], M),
  a('articket', 'Bus ticket', 'Cheap ink on coloured paper, torn at the edge', 'Film and print', ['Ink fade', 0, 100, 5, 35, '%']),
  a('arleak', 'Sun leak', 'Light slips into the film as it winds', 'Film and print', ['Leak size', 10, 100, 5, 60, '%'], M),
  a('artwo', 'Two worlds', 'Your photo and a second place in one frame', 'Film and print', ['Second photo', 0, 100, 5, 65, '%'], { second: true }),
  a('arslide', 'Slide mount', 'A dusty holiday slide held to the light', 'Film and print', ['Dust', 0, 100, 5, 40, '%']),
  a('artape', 'Tape night', 'A worn video tape that slips and tracks', 'Film and print', ['Tape wear', 0, 100, 5, 50, '%'], M),
  a('arinks', 'Two inks', 'Pink and teal, printed slightly out of line', 'Film and print', ['Slip', 0, 12, 1, 5]),
  a('arblueprint', 'Blueprint', 'White plan lines on blue drafting paper', 'Drawn by hand', ['Line weight', 20, 200, 10, 100, '%']),
  a('arposter', 'Poster cut', 'Flat paper shapes in five loud colours', 'Drawn by hand', ['Colours', 3, 6, 1, 5]),
  a('ardots', 'Dot parade', 'Built from big and small colour dots', 'Drawn by hand', ['Dot size', 5, 18, 1, 9]),
  a('aroil', 'Oil brush', 'Thick strokes that keep the shapes clear', 'Drawn by hand', ['Brush size', 2, 6, 1, 4]),
  a('arthread', 'Cross thread', 'Sewn in small crosses on open cloth', 'Drawn by hand', ['Stitch size', 6, 16, 1, 8]),
  a('artiles', 'Tile wall', 'Small glazed tiles set in pale grout', 'Drawn by hand', ['Tile size', 7, 26, 1, 12]),
  a('arpencil', 'Soft pencil', 'Graphite lines and light shading on paper', 'Drawn by hand', ['Darkness', 20, 200, 10, 110, '%']),
  a('arletters', 'Letter press', 'Made of the letters in your word', 'Drawn by hand', ['Letter size', 7, 18, 1, 10], { word: true }),
  a('arfold', 'Folded paper', 'Every shape folded from flat triangles', 'Drawn by hand', ['Fold size', 10, 60, 2, 16]),
  a('archalk', 'Chalk neon', 'Glowing coloured outlines on black', 'Drawn by hand', ['Line glow', 20, 200, 10, 110, '%']),
  a('arbowl', 'Fish bowl', 'The world curves inside a glass ball', 'Bent worlds', ['Bulge', 20, 100, 5, 70, '%']),
  a('arpond', 'Pond ripple', 'Rings spread as if the photo were water', 'Bent worlds', ['Wave height', 1, 14, 1, 6], M),
  a('artown', 'Tiny town', 'Makes a real place look like a small model', 'Bent worlds', ['Sharp line', 0, 100, 5, 72, '%']),
  a('arprism', 'Prism step', 'Colours drift apart around the middle', 'Bent worlds', ['Split', 2, 40, 2, 16]),
  a('armelt', 'Slow melt', 'Bright parts drip down like warm wax', 'Bent worlds', ['Melt', 10, 100, 5, 60, '%']),
];
const BY = new Map(ARTS.map(x => [x.id, x])); export const artOf = (k?: string | null): Art | null => (k ? BY.get(k.split('@')[0]) ?? null : null); export const isArt = (k?: string | null) => !!artOf(k);

/** Small letters, 5 wide and 7 high, seven rows of five bits each (our own drawing): for a ticket, a tape and the letter press. */
const FONT: Record<string, string> = { A: '0E11111F111111', B: '1E11111E11111E', C: '0E11101010110E', D: '1E11111111111E', E: '1F10101E10101F', F: '1F10101E101010', G: '0E11101711110F', H: '1111111F111111', I: '0E04040404040E', J: '0702020202120C', K: '11121418141211', L: '1010101010101F',
  M: '111B1515111111', N: '11191513111111', O: '0E11111111110E', P: '1E11111E101010', Q: '0E11111115120D', R: '1E11111E141211', S: '0F10100E01011E', T: '1F040404040404', U: '1111111111110E', V: '11111111110A04', W: '1111111515150A', X: '11110A040A1111', Y: '11110A04040404', Z: '1F01020408101F',
  0: '0E11131519110E', 1: '040C040404040E', 2: '0E11010204081F', 3: '1F02040201110E', 4: '02060A121F0202', 5: '1F101E0101110E', 6: '0608101E11110E', 7: '1F010204080808', 8: '0E11110E11110E', 9: '0E11110F01020C', ':': '000C0C000C0C00', '.': '00000000000C0C', ' ': '00000000000000', '₹': '1F020F02040201' };
/** One letter as seven rows of five lights. */ export const letterRows = (c: string) => { const h = FONT[c] ?? FONT[' ']; return [0, 1, 2, 3, 4, 5, 6].map(i => parseInt(h.slice(i * 2, i * 2 + 2), 16)); };
const glyph = (c: string) => { const h = FONT[c] ?? FONT[' ']; const r = [0, 1, 2, 3, 4, 5, 6].map(i => parseInt(h.slice(i * 2, i * 2 + 2), 16)); return [r[0] * 32768 + r[1] * 1024 + r[2] * 32 + r[3], r[4] * 1024 + r[5] * 32 + r[6]]; };
const f = (n: number) => (Number.isInteger(n) ? `${n}.` : `${n}`);
/** "a letter of this word" as shader code: the number of the letter in, its two halves out. */
const wordFn = (name: string, word: string) => `vec2 ${name}(float i){ ${[...word].map((c, i) => { const [x, y] = glyph(c); return `if(i<${f(i + 0.5)})return vec2(${f(x)},${f(y)});`; }).join('')} return vec2(0.); }`;
/** Words on one line: left edge x, middle height y, letter height s. */
const line = (fn: string, n: number, x: string, y: string, s: number) => `textAt(p,vec2(${x},${y}),${f(s)},${f(n)},${fn}(floor((p.x-(${x}))/(${f(s)}*.86))))`;
/** The word a person may type for Letter press: our letters and numbers only. */
export const pressWord = (s?: string | null): string => (s ?? '').toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 12) || 'LOOPVIB';

const HEAD = `precision highp float; varying vec2 uv; uniform sampler2D t; uniform vec2 px; uniform float T; uniform float v; uniform float A;
float HH; vec3 c; float l; vec3 o;
float lu(vec3 q){ return dot(q,vec3(.299,.587,.114)); }
float h2(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
float ns(vec2 p){ vec2 i=floor(p),g=fract(p); g=g*g*(3.-2.*g); return mix(mix(h2(i),h2(i+vec2(1.,0.)),g.x),mix(h2(i+vec2(0.,1.)),h2(i+vec2(1.,1.)),g.x),g.y); }
vec3 ph(vec2 p){ return texture2D(t,clamp(p/vec2(220.,HH),0.,1.)).rgb; }
vec3 soft(vec2 p,float r){ vec3 s=vec3(0.); float n=0.; for(int i=-3;i<=3;i++){ for(int j=-3;j<=3;j++){ vec2 d=vec2(float(i),float(j)); float w=exp(-dot(d,d)/6.); s+=ph(p+d*r*.5)*w; n+=w; } } return s/n; }
vec3 near5(vec2 p,float r){ return (ph(p)*2.+ph(p+vec2(r,r))+ph(p+vec2(-r,r))+ph(p+vec2(r,-r))+ph(p-vec2(r,r)))/6.; }
vec3 scr(vec3 q,vec3 w){ w=clamp(w,0.,1.); return q+w-q*w; }
float disc(vec2 p,vec2 q,float r){ return 1.-smoothstep(r-.6,r+.6,length(p-q)); }
float seg(vec2 p,vec2 q,vec2 w){ vec2 d=w-q; float k=clamp(dot(p-q,d)/dot(d,d),0.,1.); return length(p-q-d*k); }
mat2 rot(float k){ float s=sin(k),e=cos(k); return mat2(e,s,-s,e); }
float vig(vec2 p){ return clamp((length((p-vec2(110.,HH*.5))/vec2(1.,HH/390.))-90.)/160.,0.,1.); }
vec3 ramp(vec3 q0,vec3 q1,vec3 q2,vec3 q3,vec3 q4,float x){ x=clamp(x,0.,1.)*4.; return x<1.?mix(q0,q1,x):x<2.?mix(q1,q2,x-1.):x<3.?mix(q2,q3,x-2.):mix(q3,q4,x-3.); }
float bit(vec2 g,vec2 q){ if(q.x<0.||q.x>=5.||q.y<0.||q.y>=7.)return 0.; float r=floor(q.y),k=r<4.?g.x:g.y,s=(r<4.?3.-r:6.-r)*5.+(4.-floor(q.x)); return mod(floor(k/pow(2.,s)+.001),2.); }
float textAt(vec2 p,vec2 q,float s,float n,vec2 g){ vec2 d=p-q; float w=s*.86; if(d.x<0.||d.x>=w*n||abs(d.y)>s*.5)return 0.; return bit(g,vec2(mod(d.x,w)/w*6.,(d.y/s+.5)*7.)); }
vec3 bulb(float i){ i=mod(i,5.); return i<.5?vec3(1.,.3,.43):i<1.5?vec3(1.,.82,.25):i<2.5?vec3(.24,.86,.59):i<3.5?vec3(.3,.67,1.):vec3(1.,.54,.24); }
float L4(vec2 p){ return (lu(ph(p+vec2(.5,.5)))+lu(ph(p+vec2(-.5,.5)))+lu(ph(p+vec2(.5,-.5)))+lu(ph(p-vec2(.5,.5))))*63.75; }
float edge(vec2 p,float s){ float q=L4(p+vec2(-s,-s)),w=L4(p+vec2(0.,-s)),e=L4(p+vec2(s,-s)),r=L4(p+vec2(-s,0.)),y=L4(p+vec2(s,0.)),u=L4(p+vec2(-s,s)),i=L4(p+vec2(0.,s)),k=L4(p+vec2(s,s)); return length(vec2(e+2.*y+k-q-2.*r-u,u+2.*i+k-q-2.*w-e))*.25; }
`;
const END = 'gl_FragColor=vec4(clamp(mix(c,o,A),0.,1.),1.); }';
const START = 'void main(){ vec2 p; HH=220.*px.x/px.y; p=uv*vec2(220.,HH); c=texture2D(t,uv).rgb; l=lu(c); o=c; float k255=1./255.; ';
/** before main | in main. */
const BODY: Record<string, [string, string]> = {
  arskin: ['', `float n=0.; vec3 m=vec3(0.); for(int i=-3;i<=3;i++){ for(int j=-3;j<=3;j++){ vec2 d=vec2(float(i),float(j)); vec3 q=ph(p+d*.62); float w=exp(-dot(d,d)/9.)*exp(-dot(q-c,q-c)*70.); m+=q*w; n+=w; } } m/=n; float sk=smoothstep(.02,.12,c.r-c.b)*smoothstep(.1,.25,l); o=mix(c,m+(c-m)*.22,sk*v*.01); o=scr(o,soft(p,5.)*vec3(.09,.075,.065)); o=(o-.5)*1.04+.5;`],
  arflash: ['', `float d=length((p-vec2(110.,HH*.42))/vec2(1.,HH/250.)),k=1.-smoothstep(25.,165.,d); o=(c-.5)*1.16+.5; o*=mix(1.-.0062*v,1.+.0035*v,k); o+=vec3(.012,.018,.03)*(1.-k); o=mix(vec3(lu(o)),o,1.1); o+=(h2(floor(p*2.2))-.5)*.05*(1.-k*.6);`],
  ardigicam: ['', `vec3 b=near5(p,.9); o=c+(c-b)*1.1; o=clamp((o-.5)*1.14+.53,0.,1.); o*=vec3(.96,1.02,1.05); o=mix(vec3(lu(o)),o,1.12); vec2 g=floor(p*2.); o+=(vec3(h2(g),h2(g+17.),h2(g+41.))-.5)*.0016*v*(1.15-l);`],
  arhalation: ['', `vec3 b=soft(p,8.),b2=soft(p,17.); float h=smoothstep(.55,.95,max(b.r,max(b.g,b.b))),h2x=smoothstep(.5,.95,lu(b2)); o=(c-.5)*1.06+.5; o=scr(o,(vec3(1.,.24,.08)*h*.5+vec3(.8,.16,.1)*h2x*.3)*v*.01*(1.-smoothstep(.75,1.,l)*.7)); o+=(h2(floor(p*2.))-.5)*.045; o=mix(o,o*vec3(.97,1.,1.04),1.-l);`],
  ardream: ['', `vec3 b=soft(p,9.); o=mix(c,b,.0018*v); o=scr(o,b*b*.0085*v); o=mix(vec3(lu(o)),o,.94)*vec3(1.01,.985,1.02); o=o*.93+.04;`],
  archrome: ['', `float q=lu(soft(p,2.2))*.8+l*.2,w=.5+.5*sin(q*(9.+v*.09)+T*.35); vec3 k=ramp(vec3(.03,.04,.07),vec3(.28,.33,.42),vec3(.62,.68,.78),vec3(.9,.93,.98),vec3(1.),w); o=mix(vec3(l)*vec3(.92,.97,1.08),k,.35+.0042*v); o=scr(o,vec3(.5,.35,.7)*.18*smoothstep(.75,1.,w));`],
  arduotone: ['', `float x=smoothstep(.06,.94,l),k=v*.01*6.2832; vec3 a=.24+.2*cos(vec3(1.1,2.9,.2)+k),b=.8+.2*cos(vec3(.1,1.3,2.2)+k); o=mix(a*vec3(.9,.7,1.25),b,x)+(c-vec3(l))*.12;`],
  ardrift: ['', `vec3 m=vec3(0.); float n=0.; for(int i=-14;i<=14;i++){ float q=float(i)/14.; float w=1.-abs(q)*.55; vec3 z=ph(p+vec2(q*v*.42,q*v*.05)); w*=.45+lu(z); m+=z*w; n+=w; } m/=n; float keep=1.-smoothstep(.42,.95,length((p-vec2(110.,HH*.47))/vec2(105.,HH*.52))); o=mix(m,c,keep*.94); o=(o-.5)*1.06+.5;`],
  arrush: ['', `vec2 m0=vec2(110.,HH*.46),d=p-m0; float r=length(d/vec2(110.,HH*.5)); vec3 m=vec3(0.); float n=0.; for(int i=0;i<24;i++){ float q=float(i)/24.,w=1.-q*.5; m+=ph(m0+d*(1.-q*v*.0042))*w; n+=w; } o=mix(c,m/n,smoothstep(.28,.62,r)); o=(o-.5)*1.08+.5;`],
  arfilm800: ['', `o=c*.9+.055; o=mix(o*vec3(.9,1.01,1.08),o*vec3(1.07,1.,.9),smoothstep(.15,.85,l)); o=mix(vec3(lu(o)),o,.92); o=o*o*(3.-2.*o)*.5+o*.5; float g=ns(p*3.1)*.6+h2(floor(p*2.4))*.4-.5; o+=g*.0026*v*(1.-abs(l-.45)); o*=1.-.12*vig(p);`],
  arafterdark: ['', `vec3 b=soft(p,8.); vec3 q=(c-.5)*1.15+.46; vec3 z=mix(vec3(.23,.04,.42),vec3(.25,.92,1.),smoothstep(.1,.9,lu(q))); o=mix(q,z*(.35+lu(q)),.0055*v); o=scr(o,b*b*vec3(.75,.25,.85)*.006*v); o*=1.-.3*vig(p);`],
  arheat: ['', `float x=pow(clamp(lu(soft(p,1.2)),0.,1.),1.6-v*.011); o=x<.82?ramp(vec3(.02,.01,.14),vec3(.36,.03,.55),vec3(.9,.13,.4),vec3(1.,.5,.1),vec3(1.,.86,.25),x/.82):mix(vec3(1.,.86,.25),vec3(1.),(x-.82)/.18);`],
  arstreet: ['', `vec2 m=vec2(110.,HH*.5),q=(p-m)/vec2(110.,HH*.5); float r=dot(q,q),k=v*.0022; vec2 u=q*(1.-k+k*r)*vec2(110.,HH*.5); float e=r*v*.012; vec2 n=length(q)>.001?normalize(q)*e:vec2(0.); o=vec3(ph(m+u+n).r,ph(m+u).g,ph(m+u-n).b); o=(o-.5)*1.1+.5; o*=1.-.34*vig(p);`],
  arclear: ['', `vec3 b=soft(p,10.); float k=v*.01; vec3 d=c-vec3(lu(b)); o=c+(c-b)*.55*k; float h=min(b.r,min(b.g,b.b))*.28*k; o=(o-h)/(1.-h); o=mix(vec3(lu(o)),o,1.+.16*k);`],
  armango: ['', `o=c*vec3(1.06,.98,.72)+vec3(34.,12.,0.)*k255*(1.-l)+vec3(14.,8.,10.)*k255; vec2 s=vec2(170.+sin(T*.5)*14.,v*.0082*HH); float d=length(p-s);
    vec3 g=d<75.?mix(vec3(.95,.71,.3),vec3(.42,.21,.065),d/75.):vec3(.42,.21,.065)*(1.-clamp((d-75.)/175.,0.,1.)); o=scr(o,g);
    for(int i=1;i<5;i++){ float q=float(i); o=scr(o,vec3(1.,.78,.47)*(.2-q*.03)*disc(p,mix(s,vec2(60.,.77*HH),q*.24),5.+q*5.)); }`],
  armonsoon: [`vec3 wet(vec3 q){ return mix(q,vec3(lu(q)),vec3(.45,.3,.2))*vec3(.78,.92,1.02)+vec3(0.,.04,.086); }
    void drop(vec2 p,vec2 m,float r,float tall){ vec2 d=(p-m)/vec2(1.,tall); float e=length(d); if(e<r){ o=wet(ph(m-(p-m)*4.6))*1.04; o*=1.-.35*smoothstep(.72*r,r,e)*step(0.,d.y); o=mix(o,vec3(1.),.9*disc(p,m+vec2(-.35,-.45)*r,r*.24)); } }`,
    `o=mix(wet(c),wet(soft(p,6.)),.55); for(int k=0;k<2;k++){ float z=k==0?19.:31.; vec2 i=floor(p/z); float r=(k==0?1.6:3.)+h2(i+7.)*(k==0?2.4:5.); vec2 m=(i+.5+(vec2(h2(i+3.),h2(i+5.))-.5)*(1.-2.2*r/z))*z; if(h2(i+float(k)*31.)<v*.0111)drop(p,m,r,1.1); }
    float w=34.,n=floor(p.x/w); if(h2(vec2(n,1.))<v*.0111){ float y=fract(T*(.05+h2(vec2(n,2.))*.09)+h2(vec2(n,3.)))*(HH+60.)-30.,r=5.+h2(vec2(n,5.))*3.; vec2 m=vec2((n+.5)*w+sin(y*.05+n)*2.5,y); if(p.y<y&&abs(p.x-m.x)<r*.5)o=mix(o,vec3(.86,.94,1.),.16); drop(p,m,r,1.35); }`],
  arcoffee: ['', `o=ramp(vec3(.09,.04,.02),vec3(.357,.184,.094),vec3(.69,.443,.239),vec3(.925,.769,.561),vec3(1.,.965,.902),l*(.8+v/220.)+v*.35*k255);
    for(int i=0;i<3;i++){ float q=float(i),y=(1.-fract(T*.09+q/3.))*.77*HH,k=(p.y-y)/9.; if(k>0.&&k<11.)o=scr(o,vec3(1.,.94,.86)*.16*(1.-smoothstep(3.,8.,abs(p.x-(70.+q*42.+sin(k*.7+T*1.3+q)*10.))))*smoothstep(0.,1.,k)*(1.-smoothstep(10.,11.,k))); }`],
  arswim: ['', `o=mix(ramp(vec3(.008,.04,.165),vec3(.043,.196,.467),vec3(.122,.525,.722),vec3(.486,.902,.878),vec3(.95,1.,.984),l*.92),c,.18); float q=T*.6; vec2 g=p*.0325; float w=1.-abs(ns(g+vec2(q,0.))-ns(g+vec2(9.-q*.8,4.+q*.5)))*7.; if(w>0.)o=scr(o,vec3(.745,1.,.98)*min(1.,w*w*v*.0078));`],
  arrose: ['vec3 milk(vec3 q){ return mix(ramp(vec3(.353,.122,.275),vec3(.722,.333,.498),vec3(.953,.604,.702),vec3(1.,.827,.839),vec3(1.,.98,.95),lu(q)*.9+.149),q,.3); }',
    `o=milk(c); o=scr(o,milk(soft(p,9.))*v/170.); float y=p.y/HH; o=scr(o,vec3(1.,.86,.9)*(y<.5?(1.-y*2.)*v/240.:(y*2.-1.)*v/130.)); for(int i=0;i<9;i++){ float q=float(i),u=fract(T*.07+q/9.); o=mix(o,vec3(1.),.3*sin(u*3.1416)*disc(p,vec2(h2(vec2(q,2.))*220.+sin(T+q)*8.,HH-u*HH),3.+h2(vec2(q,3.))*7.)); }`],
  arneem: ['', `o=mix(c,vec3(l),vec3(.25,.1,.35))*vec3(.86,.98,.72)+vec3(16.,22.,20.)*k255; float m=0.; for(int b=0;b<4;b++){ float q=float(b); vec2 at=b==0?vec2(-10.,.08):b==1?vec2(230.,.23):b==2?vec2(-14.,.64):vec2(236.,.85); float an=b==0?.35:b==1?2.7:b==2?-.2:3.3;
      vec2 d=rot(-(an+sin(T*.9+q)*.06))*(p-vec2(at.x,at.y*HH)); float i0=floor((d.x-14.)/11.); for(int n=-3;n<=0;n++){ float i=i0+float(n); if(i<0.||i>12.)continue; for(int s=0;s<2;s++){ float w=s==0?-1.:1.; vec2 e=rot(-(w*(.95-i*.02)+sin(T*1.6+i)*.04))*(d-vec2(14.+i*11.,0.)); m=max(m,1.-smoothstep(.9,1.1,length((e-vec2(15.,0.))/vec2(17.,4.6)))); } } }
    o*=mix(vec3(1.),vec3(.078,.235,.133),m*v/160.); o=scr(o,vec3(.9,1.,.67)*.3*max(0.,1.-p.y/(.56*HH)));`],
  arbulbs: ['', `o=vec3(l)+(c-vec3(l))*vec3(1.5,1.45,1.5)+vec3(10.,4.,8.)*k255; float n=max(1.,floor(v*.5)),u=p.x/220.; for(int k=0;k<8;k++){ float q=float(k); o=scr(o,bulb(q)*.2*disc(p,vec2(mod(h2(vec2(q,5.))*260.+T*5.,260.)-20.,(.49+h2(vec2(q,6.))*.51)*HH),12.+h2(vec2(q,7.))*17.)); }
    for(int r=0;r<2;r++){ float R=float(r),y0=26.+R*42.,sag=34.+R*10.,sw=sin(T*.8+R)*2.; float Y=y0+sin(u*3.1416)*(sag+sw); o=mix(o,vec3(.08,.04,.12),.8*(1.-smoothstep(.4,1.1,abs(p.y-Y)))); float i0=floor(u*n);
      for(int k=-1;k<=1;k++){ float i=i0+float(k); if(i<0.||i>=n)continue; float U=(i+.5)/n; vec2 m=vec2(U*220.,y0+sin(U*3.1416)*(sag+sw)+7.); float on=.55+.45*sin(T*3.+i*1.7+R); vec3 f=bulb(i+R*2.); float d=length(p-m); o=scr(o,f*.75*on*pow(max(0.,1.-d/26.),2.));
        if(abs(p.x-m.x)<2.&&p.y>m.y-8.&&p.y<m.y-4.)o=vec3(.16,.11,.19); o=mix(o,mix(f,vec3(1.),.35*on),1.-smoothstep(.9,1.1,length((p-m)/vec2(4.2,5.8)))); } }`],
  arblind: ['', `o=c*vec3(1.05,.97,.82)+vec3(12.,6.,0.)*k255; vec2 d=rot(.32)*(p-vec2(110.,HH*.5)); float e=mod(d.y+320.-T*4.,v*1.8)/(v*.95); float m=e<1.?.78*smoothstep(0.,.14,e)*(1.-smoothstep(.86,1.,e)):0.; o*=mix(vec3(1.),vec3(.157,.055,.196),m); float g=dot(vec2(p.x/220.,1.-p.y/HH),vec2(.5)); o=scr(o,mix(vec3(.34,.253,.12),vec3(0.),g));`],
  arreel: ['', `float g=clamp((l-.463)*1.45+.486+(h2(floor(p*1.5))-.5)*.118,0.,1.); o=g*vec3(1.,.985,.95); float k=floor(T*11.); o=mix(o,vec3(1.),h2(vec2(k,1.))*.1); o*=1.-h2(vec2(k,2.))*.13; for(int i=0;i<7;i++){ float q=float(i); if(q>=v/14.)break; float x=h2(vec2(floor(k/5.)+q,7.))*220.+(h2(vec2(q,k))-.5)*5.*p.y/HH; o=mix(o,vec3(1.),(.15+h2(vec2(k+q,3.))*.4)*(1.-smoothstep(.2,.8,abs(p.x-x)))); }
    for(int i=0;i<11;i++){ float q=float(i); if(q>=v/9.)break; vec2 m=vec2(h2(vec2(k,q*3.))*220.,h2(vec2(k,q*3.+1.))*HH); float e=length((rot(q)*(p-m))/vec2(.6+h2(vec2(k,q))*2.4,.5+h2(vec2(q,k))*1.2)); o=mix(o,vec3(mod(q,2.)<.5?1.:0.),.72*(1.-smoothstep(.8,1.1,e))); } o*=1.-.95*vig(p);`],
  articket: [`${wordFn('wA', 'LOOP TRANSIT')} ${wordFn('wB', 'NO. 30417')} ${wordFn('wC', '₹30')}`, `vec2 g=floor(p*1.5); float n=(h2(g)-.5)*.18,h=(mod(g.x,4.)<2.)!=(mod(g.y,4.)<2.)?.07:-.07; vec3 ink=vec3(.125,.188,.431),pap=vec3(1.,.84,.55),pale=vec3(1.,.914,.753),red=vec3(.784,.235,.157); o=mix(ink,pap,smoothstep(.18,.86,(l+n+h+v*.00196-.078)*1.085));
    if(p.y<34.)o=mix(o,red,.9); o=mix(o,pale,${line('wA', 12, '10.', '18.', 11)}); o=mix(o,pale,${line('wB', 9, '140.', '18.', 9)}); float b=HH-46.; if(abs(p.y-b)<.8&&mod(p.x,7.)<3.)o=mix(o,ink,.8); if(p.y>b+12.&&p.y<b+34.&&p.x>14.&&p.x<149.&&mod(p.x-14.,4.5)<h2(vec2(floor((p.x-14.)/4.5),1.))*2.6+.8)o=mix(o,ink,.85);
    if(p.x>160.&&p.x<210.&&p.y>b+10.&&p.y<b+36.)o=pale; o=mix(o,vec3(.745,.176,.118),${line('wC', 3, '166.', 'b+23.', 15)}); float e=p.x<110.?p.x:220.-p.x; o=mix(o,vec3(.063,.063,.078),disc(vec2(e,mod(p.y,20.)),vec2(0.,8.),5.));`],
  arleak: ['', `o=mix(c,vec3(l),.2)*vec3(.92,.9,.88)+vec3(30.,22.,32.)*k255; for(int i=0;i<3;i++){ float x=i==0?-10.:i==1?230.:30.,w=i==0?110.:i==1?120.:60.,sp=i==0?.7:i==1?.5:1.1; vec3 f=i==0?vec3(1.,.35,.12):i==1?vec3(1.,.157,.43):vec3(1.,.784,.275); float d=length(p-vec2(x+sin(T*sp)*26.,HH*.5+cos(T*sp*.6)*.28*HH))/(w*v/60.*1.3); o=scr(o,f*(d<.5?mix(.95,.42,d*2.):.42*(1.-clamp(d*2.-1.,0.,1.)))); }`],
  artwo: [`uniform sampler2D m; uniform float two; vec3 dusk(vec2 u){ vec3 q=mix(vec3(.2,.16,.42),vec3(1.,.55,.32),smoothstep(0.,.62,u.y)); q=mix(q,vec3(1.,.88,.6),1.-smoothstep(.09,.1,length((u-vec2(.62,.5))*vec2(1.,HH/220.)))); for(int i=0;i<3;i++){ float k=float(i),y=.6+k*.12+.05*sin(u.x*(5.+k*3.)+k*2.)+.02*sin(u.x*17.+k); if(u.y>y)q=mix(vec3(.36,.2,.42),vec3(.07,.06,.16),k*.5); } return q; }`,
    `vec3 b=two>.5?texture2D(m,uv).rgb:dusk(uv); float w=(1.-smoothstep(.2,.62,l))*v*.01; o=mix(c,1.-(1.-c*.6)*(1.-min(b*1.25,1.)),w);`],
  arslide: [`${wordFn('wA', 'SUMMER ROLL 3')} ${wordFn('wB', '24')}`, `float g=(h2(floor(p*1.5))-.5)*.07; o=c*vec3(1.02,.9,.86)+vec3(18.,14.,26.)*k255+g; for(int k=0;k<2;k++){ float z=k==0?13.:21.; vec2 i=floor(p/z)+float(k)*50.; if(h2(i)<v*.007){ vec2 m=(floor(p/z)+.2+.6*vec2(h2(i+1.),h2(i+2.)))*z; o=mix(o,vec3(1.,.98,.92),.7*(1.-smoothstep(.7,1.2,length(rot(h2(i)*30.)*(p-m)/vec2(.5+h2(i+3.)*1.3,.5+h2(i+4.)*.7))))); } }
    for(int i=0;i<6;i++){ float q=float(i); if(q>=v/16.)break; vec2 m=vec2(h2(vec2(q,11.)),h2(vec2(q,12.)))*vec2(180.,HH*.85); float y=p.y-m.y; if(y>0.&&y<30.)o=mix(o,vec3(1.,.98,.92),.6*(1.-smoothstep(.2,.7,abs(p.x-m.x-sin(y*.16+q*2.)*7.)))); } o=mix(o,vec3(.235,.08,0.),.4*vig(p));
    vec2 lo=vec2(22.,.118*HH),hi=vec2(198.,.81*HH),q=abs(p-(lo+hi)*.5)-(hi-lo)*.5+14.; float d=length(max(q,0.))+min(max(q.x,q.y),0.)-14.; o=mix(o,vec3(.953,.937,.894),smoothstep(-.4,.4,d)); o=mix(o,vec3(0.),.25*(1.-smoothstep(.6,1.4,abs(d)))); float y=(HH+hi.y)*.5; o=mix(o,vec3(.23,.29,.54),${line('wA', 13, '42.', 'y', 12)}); o=mix(o,vec3(.75,.22,.17),${line('wB', 2, '100.', 'lo.y*.55', 12)}); o=mix(o,vec3(.75,.22,.17),disc(p,vec2(192.,lo.y*.55),5.));`],
  artape: [`${wordFn('wA', 'PLAY')} ${wordFn('wB', '00:07')}`, `float k=v*.01,f=floor(T*14.),y=floor(p.y/5.)*5.,by=mod(T*70.,HH+140.)-70.,n=max(0.,1.-abs(y-by)/34.),j=(sin(y*.09+T*6.)*1.2+(h2(vec2(y,f))-.5)*2.+n*(h2(vec2(y,f+3.))-.5)*46.)*k; vec2 g=floor(p*1.5); o=vec3(ph(p-vec2(j-2.6*k,0.)).r*.96+.055,ph(p-vec2(j+2.6*k,0.)).gb*vec2(.96,1.05)+vec2(.04,.086)); o+=(h2(floor(vec2(g.x*.5,g.y)))-.5)*.1; o*=mod(g.y,3.)<1.?.82:1.;
    if(n>.3&&h2(vec2(y,f))<.6){ float x=h2(vec2(y,f+1.))*220.; if(p.x>x&&p.x<x+60.*h2(vec2(f,y))&&p.y-y<2.)o=mix(o,vec3(1.),n*.4*k); } o=mix(o,vec3(1.),${line('wA', 4, '16.', '30.', 14)}); if(p.x>68.&&p.x<80.&&abs(p.y-30.)<(80.-p.x)*.58)o=vec3(1.); o=mix(o,vec3(1.),${line('wB', 5, '143.', '30.', 14)});`],
  arinks: ['', `vec2 g=floor(p*1.5); float n=h2(g)*.34-.17,h=(mod(g.x+g.y,6.)<3.?.07:-.07)+(mod(g.x-g.y+3000.,6.)<3.?.07:-.07),s=v*.667; float q=clamp((.66-lu(ph(p-s))+n+h)*2.3,0.,1.),b=clamp((.86-lu(ph(p+s))+n-h)*1.7,0.,1.); o=mix(vec3(.988,.957,.894),vec3(1.,.36,.54),b*.92)*mix(vec3(1.),vec3(.04,.45,.5),q);`],
  arblueprint: [wordFn('wA', '1:30'), `float e=smoothstep(7.,30.,edge(p,1.2)*v*.01),g=(mod(p.x,20.)<.7||mod(p.y,20.)<.7)?.14:(mod(p.x,4.)<.7||mod(p.y,4.)<.7)?.045:0.; vec3 w=vec3(.92,.965,1.); o=mix(mix(vec3(.04,.204,.51),vec3(.14,.376,.745),l*.7),w,clamp(e+g,0.,1.)); vec2 q=abs(p-vec2(110.,HH*.5))-vec2(101.,HH*.5-9.); float d=max(q.x,q.y); o=mix(o,w,.85*(1.-smoothstep(.4,1.1,abs(d)))); float y=HH-26.; if(p.x>24.&&p.x<196.&&abs(p.y-y)<.5||(abs(p.x-24.)<.5||abs(p.x-196.)<.5)&&abs(p.y-y)<6.)o=w; if(abs(p.x-110.)<24.&&abs(p.y-y)<8.)o=vec3(.06,.247,.588); o=mix(o,w,${line('wA', 4, '94.', 'y', 10)});`],
  arposter: ['', `float q=pow(clamp(lu(soft(p,2.4))*1.12,0.,1.),.9),i=min(v-1.,floor(q*v)); o=i>=v-1.?vec3(1.,.953,.84):i<.5?vec3(.106,.063,.25):i<1.5?vec3(.843,.149,.24):i<2.5?vec3(1.,.478,.18):i<3.5?vec3(1.,.788,.235):vec3(1.,.9,.6);`],
  ardots: ['', `float g=v*.667; o=vec3(1.,.957,.867); float j0=floor(p.y/(g*.866)+.5); for(int a=-1;a<=1;a++){ float j=j0+float(a),s=mod(j,2.)*g*.5,i0=floor((p.x-s)/g+.5); for(int b=-1;b<=1;b++){ vec2 m=vec2((i0+float(b))*g+s,j*g*.866); if(length(p-m)>g*.7)continue; vec3 q=near5(m,g*.25); float w=lu(q); o=mix(o,clamp(vec3(w)+(q-vec3(w))*1.35,0.,1.),1.-smoothstep(-.35,.35,length(p-m)-g*(.24+.4*(1.-w)))); } }`],
  aroil: ['', `float r=v*.667*.36; vec3 m0=vec3(0.),m1=vec3(0.),m2=vec3(0.),m3=vec3(0.),s0=vec3(0.),s1=vec3(0.),s2=vec3(0.),s3=vec3(0.); for(int i=0;i<=3;i++){ for(int j=0;j<=3;j++){ vec2 d=vec2(float(i),float(j))*r; vec3 q=ph(p-d); m0+=q; s0+=q*q; q=ph(p+vec2(d.x,-d.y)); m1+=q; s1+=q*q; q=ph(p+d); m2+=q; s2+=q*q; q=ph(p+vec2(-d.x,d.y)); m3+=q; s3+=q*q; } }
    m0/=16.; m1/=16.; m2/=16.; m3/=16.; float a0=lu(abs(s0/16.-m0*m0)),a1=lu(abs(s1/16.-m1*m1)),a2=lu(abs(s2/16.-m2*m2)),a3=lu(abs(s3/16.-m3*m3)); o=m0; if(a1<a0){a0=a1;o=m1;} if(a2<a0){a0=a2;o=m2;} if(a3<a0)o=m3; float n=(ns(p*vec2(.75,.135))-.5)*.1+(ns(p*vec2(.135,.75)+40.)-.5)*.047; o=o*vec3(1.06,1.03,1.03)+n;`],
  arthread: ['', `float g=v*.667; vec2 i=floor(p/g),q=p-i*g; vec3 b=near5((i+.5)*g,g*.25); float n=(h2(i)-.5)*.063,lo=g*.16,hi=g*.84,w=g*.18; o=vec3(.914,.875,.788); for(int k=0;k<2;k++){ vec2 s=k==0?vec2(lo,lo):vec2(hi,lo),e=k==0?vec2(hi,hi):vec2(lo,hi); o=mix(o,vec3(.157,.08,.118),.35*(1.-smoothstep(w-.3,w+.3,seg(q-vec2(0.,.7),s,e)))); float d=seg(q,s,e); o=mix(o,b+n+(k==0?-.03:.07)-.03*smoothstep(0.,w,d),1.-smoothstep(w-.3,w+.3,d)); }`],
  artiles: ['', `float g=v*.667; vec2 i=floor(p/g),q=rot(-(h2(i*vec2(1.,5.))-.5)*.14)*(p-(i+.5)*g); vec3 b=near5((i+.5)*g,g*.25)+(h2(i*vec2(3.,1.))-.5)*.118; float w=g*.43; o=vec3(.847,.824,.776); if(abs(q.x)<w&&abs(q.y)<w){ o=b*.7; if(q.x<w-g*.08&&q.y<w-g*.08){ o=b; if(q.y<-w+g*.1||q.x<-w+g*.1)o=mix(o,vec3(1.),.3); o+=.05*(1.-length(q)/g); } }`],
  arpencil: ['', `float b=1.-lu(soft(p,4.6)),k=v*.01,L=l*255.,dg=min(255.,L*256./(256.-(b*255.)*.985)); vec2 q=p*1.5; float h=(1.-smoothstep(40.,150.,L))*(.5+.5*sin((q.x+q.y*.7)*1.05+ns(q*.05)*4.))*70.+(1.-smoothstep(15.,90.,L))*(.5+.5*sin((q.x-q.y*.8)*1.05))*55.,g=(ns(q*.8)-.5)*22.; o=clamp(250.-(255.-dg)*1.3*k-h*k+g,0.,255.)*k255*vec3(.985,.97,.935);`],
  arletters: ['', `float h=v*.667,w=h*.76; vec2 i=floor(p/vec2(w,h)),m=(i+.5)*vec2(w,h); vec3 q=near5(m,w*.3); float g=lu(q),z=.74+g*.4; vec2 d=(p-m)/vec2(w,h)/z+.5; float cols=ceil(220./w); vec2 k=wL(mod(i.y*cols+i.x,wN)); o=mix(vec3(.055,.043,.1),mix(q,vec3(1.),.1)*1.12+.055,max(bit(k,vec2(d.x*6.-.1,d.y*7.6-.3)),bit(k,vec2(d.x*6.-.75,d.y*7.6-.3))));`],
  arfold: [`float G; vec2 V(vec2 i){ return vec2((i.x+mod(i.y,2.)*.5+(h2(i)-.5)*.6)*G,(i.y+(h2(i.yx+7.)-.5)*.6)*G*.9); } bool inside(vec2 p,vec2 q,vec2 w,vec2 e){ float x=(w.x-q.x)*(p.y-q.y)-(w.y-q.y)*(p.x-q.x),y=(e.x-w.x)*(p.y-w.y)-(e.y-w.y)*(p.x-w.x),z=(q.x-e.x)*(p.y-e.y)-(q.y-e.y)*(p.x-e.x); return x>=0.&&y>=0.&&z>=0.||x<=0.&&y<=0.&&z<=0.; }`,
    `G=v*.667; vec2 b=floor(p/vec2(G,G*.9)); bool hit=false; for(int y=-1;y<=1;y++){ for(int x=-2;x<=1;x++){ if(hit)break; vec2 i=b+vec2(float(x),float(y)); vec2 q=V(i),w=V(i+vec2(1.,0.)),e=V(i+vec2(0.,1.)),r=V(i+1.); bool even=mod(i.y,2.)<.5; vec2 t0=even?q:q,t1=w,t2=even?e:r,s0=even?w:q,s1=r,s2=e; float z=-1.; vec2 m=vec2(0.); if(inside(p,t0,t1,t2)){ z=1.; m=(t0+t1+t2)/3.; } else if(inside(p,s0,s1,s2)){ z=0.; m=(s0+s1+s2)/3.; } if(z>=0.){ hit=true; o=near5(m,G*.2)+(z>.5?.063:-.055)+(h2(i*vec2(2.,1.)+vec2(z,0.))-.5)*.118; } } } if(!hit)o=near5(p,G*.2);`],
  archalk: ['', `float e=smoothstep(9.,46.,edge(p,1.2)*1.3)*(.72+.28*ns(p)),w=smoothstep(12.,70.,edge(p,3.6)*1.3); float x=max(max(c.r,c.g),max(c.b,.235)),n=min(c.r,min(c.g,c.b)); vec3 q=clamp((c-n)/(x-n+.118)*1.25+.15,0.,1.)*.92+.118; o=q*e+q*w*.55*v/110.+vec3(.03,.024,.07);`],
  arbowl: ['', `float R=min(110.,HH*.5)*.97; vec2 m=vec2(110.,HH*.5),q=(p-m)/R; float r=length(q); o=mix(soft(p,9.),vec3(.08,.118,.235),.42); o=mix(o,vec3(.04,.04,.118),.45*(1.-smoothstep(.85,1.1,length((p-m-vec2(0.,R*1.08))/vec2(R*.8,R*.13))))); if(r<1.){ float k=mix(1.,asin(r)/max(r,.001)/1.571,v*.01)*1.5; vec3 b=ph(m+q*R*k); float g=length(q-vec2(-.3,-.35)); b=mix(b,vec3(1.),.16*(1.-smoothstep(.2,.9,g))); b=mix(b,vec3(.08,.118,.314),.6*smoothstep(.72,1.,r)); o=mix(o,b,1.-smoothstep(.992,1.,r)); }
    o=mix(o,vec3(1.),.75*(1.-smoothstep(.85,1.1,length(rot(.6)*(q-vec2(-.42,-.6))/vec2(.2,.09))))); o=mix(o,vec3(1.),.4*(1.-smoothstep(.85,1.1,length(rot(.7)*(q-vec2(.5,.62))/vec2(.1,.035)))));`],
  arpond: ['', `float x=(sin(p.y*.11-T*3.2)*.6+sin(p.y*.047+T*1.7)*.5)*v,y=cos(p.y*.11-T*3.2)*.35*v; o=ph(p+vec2(-x,y))*vec3(.92,1.02,1.06)+vec3(0.,.016,.04); for(int i=0;i<4;i++){ float u=fract(T*.22+float(i)*.25); vec2 r=vec2(30.+u*150.,12.+u*62.); float d=abs(length((p-vec2(110.,.55*HH))/r)-1.)*r.y; o=scr(o,vec3(.4*(1.-u)*(1.-smoothstep(.6,1.8,d)))); }`],
  artown: ['vec3 toy(vec3 q){ float w=lu(q); return clamp((vec3(w)+(q-vec3(w))*1.55-.502)*1.12+.533,0.,1.); }', `float d=abs(p.y/HH-v*.01),r=smoothstep(.1,.2,d)*4.+smoothstep(.22,.4,d)*5.; o=toy(r>.05?soft(p,r):c);`],
  arprism: ['', `vec2 q=(p-vec2(110.,HH*.46))/vec2(110.,HH*.46); float r=length(q),an=atan(q.y,q.x),k=v*.667*smoothstep(.18,1.,r),s=mod(floor((an+3.1416)/6.2832*8.),2.)<.5?-1.:1.; vec2 d=vec2(cos(an),sin(an)),w=vec2(-sin(an),cos(an))*s*k*.35; o=vec3(ph(p+d*k+w).r,ph(p+w).g,ph(p-d*k+w).b)*1.04+.016;`],
  armelt: ['', `float x=p.x*1.5,n=ns(vec2(x*.07,3.))*.7+ns(vec2(x*.3,9.))*.3,st=HH*(.42+.22*ns(vec2(x*.025,1.))),L=v*.01*HH*.62*n,y=p.y; if(y>st){ float q=y-st; y=st+q*q/(q+L*1.15+1.); } o=ph(vec2(p.x,y))*(p.y>st?.93+.14*ns(vec2(x*.35,2.)):1.);`],
};
/** The whole shader of one filter. `word`: what Letter press is made of. */
export function artFrag(id: string, word?: string | null): string {
  const b = BODY[id]; if (!b) throw new Error('This filter does not exist'); const w = pressWord(word);
  return HEAD + (id === 'arletters' ? `${wordFn('wL', w)} const float wN=${f(w.length)};` : '') + b[0] + '\n' + START + b[1] + '\n' + END;
}
/** What a phone or a page sends with it. `at`: the moment a moving one is kept at. */
export const artUniforms = (x: Art, strength = 1, own?: number | null, at = 2.6, two = false): Record<string, number> => ({ T: at, A: Math.min(1, Math.max(0, strength)), v: Math.min(x.own.max, Math.max(x.own.min, own ?? x.own.v)), ...(x.second ? { two: two ? 1 : 0 } : {}) });
