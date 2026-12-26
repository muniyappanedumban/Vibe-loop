// My own avatar (features.myAvatar, OFF): a page inside the app, locked like the camera page. It looks at photos the person picked, here on the phone, and draws the head that comes out of them.
// A photo is opened, looked at and let go of in one go: it is never sent, never kept, and with the page everything about it is gone. The app gets steps, colours and choices, no points and no picture of the person.
//   to the app: {t:'ready',gl} · {t:'load',a,b} · {t:'face',i,why} · {t:'made',r,q,seen} · {t:'drawn',holes} · {t:'shot',d,w} · {t:'no',why}
//   from the app (window.eye): {t:'photo',i,d} · {t:'work'} · {t:'forget'} · {t:'look',r,wear,level} · {t:'do',e} · {t:'say',l} · {t:'run',how} · {t:'turn',by} · {t:'shot',w,mark}
const cv = document.getElementById('v'), T = template(C.head), IN_LIPS = (() => { const l = LIPS_OUT.map(i => [T.p[i * 3], T.p[i * 3 + 1]]), s = new Set(); for (let i = 0; i < 468; i++) { const x = T.p[i * 3], y = T.p[i * 3 + 1]; let w = false; for (let a = 0, b = l.length - 1; a < l.length; b = a++) if (l[a][1] > y !== l[b][1] > y && x < (l[b][0] - l[a][0]) * (y - l[a][1]) / (l[b][1] - l[a][1]) + l[a][0]) w = !w; if (w || LIPS_OUT.includes(i)) s.add(i); } return s; })();

const LASH = new Set([...EYE_R.up, ...EYE_L.up]);
// ---------- photos ----------
let look = null, opening = null, seen = [];
async function eyes() {
  if (look) return look; if (!able()) throw new Error('old');
  opening ??= (async () => { const [w, m] = await files(['vision.wasm', 'face.task', 'vision.mjs', 'vision.js']), V = await import(F['vision.mjs'].url), wasm = URL.createObjectURL(new Blob([w], { type: 'application/wasm' }));
    return V.FaceLandmarker.createFromOptions({ wasmLoaderPath: F['vision.js'].url, wasmBinaryPath: wasm }, { baseOptions: { modelAssetBuffer: m, delegate: 'CPU' }, runningMode: 'IMAGE', numFaces: 3 }); })();
  try { return look = await opening; } finally { opening = null; }
}
const reason = e => ['old', 'files', 'wait'].includes(e?.message) ? e.message : navigator.onLine === false ? 'offline' : 'files';
async function photo(i, d) {
  if (typeof d !== 'string' || !/^data:image\/(jpeg|png|webp);base64,/.test(d)) return say({ t: 'face', i, why: 'photo' });
  let l; try { l = await eyes(); } catch (e) { return say({ t: 'no', why: reason(e) }); }
  let im = new Image(), c = document.createElement('canvas'); try {
    im.src = d; await im.decode(); const k = min(1, 1024 / max(im.naturalWidth, im.naturalHeight)); c.width = max(1, round(im.naturalWidth * k)); c.height = max(1, round(im.naturalHeight * k)); const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(im, 0, 0, c.width, c.height);
    let r = l.detect(c).faceLandmarks, at = null; const W = im.naturalWidth, H = im.naturalHeight, cut = o => { const n = min(1024, max(512, o.s)); c.width = c.height = n; x.drawImage(im, o.x, o.y, o.s, o.s, 0, 0, n, n); return l.detect(c).faceLandmarks; };      // a small face, as in a photo of the whole body: cut out of the big photo and looked at again
    if (!r.length) { const found = []; for (const o of windows(W, H)) { const f = cut(o).filter(q => abs(q[234].x - q[454].x) > .02); for (const q of f) found.push(round1(q.map(v => ({ x: (o.x + v.x * o.s) / W, y: (o.y + v.y * o.s) / H })), W, H) ?? o); if (f.length > 1 || several(found)) return say({ t: 'face', i, why: 'many' }); } at = found[0] ?? null; } else if (r.length === 1) at = round1(r[0], W, H);
    let cloth = null; if (at) { const n = min(1, 1024 / max(W, H)); c.width = round(W * n); c.height = round(H * n); x.drawImage(im, 0, 0, c.width, c.height); const big = { d: x.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height }; r = cut(at); if (r.length === 1) cloth = q => clothOf(big, { x: at.x * n, y: at.y * n, s: at.s * n }, q); }
    const p = r[0], w = c.width, h = c.height; if (r.length !== 1) return say({ t: 'face', i, why: refuse({ faces: r.length }) });
    const on = lay(T, p, w, h), I = { d: x.getImageData(0, 0, w, h).data, w, h }, look1 = colours(I, p), px = hypot((p[234].x - p[454].x) * w, (p[234].y - p[454].y) * h) / max(.35, cos(on.yaw * PI / 180)), m = { faces: 1, px: at ? px * min(1, at.s / w) : px, wide: px / w, ...on, ...look1, cloth: cloth?.(rgb(look1.skin)) ?? null }, why = refuse(m);
    if (!why) { seen = seen.filter(s => s.i !== i); seen.push({ i, ...m }); } say({ t: 'face', i, why });
  } catch { say({ t: 'face', i, why: 'photo' }); } finally { im.src = ''; im = null; c.width = c.height = 0; c = null; }      // the photo is gone here
}
function work() {
  if (!seen.length) return say({ t: 'no', why: 'photo' }); const s = coarse(together(T, seen)), q = quality(seen), f = seen.reduce((a, b) => abs(b.yaw) < abs(a.yaw) ? b : a), votes = k => { const n = {}; for (const m of seen) n[m[k]] = (n[m[k]] ?? 0) + 1; return Object.keys(n).sort((a, b) => n[b] - n[a] || (a === f[k] ? -1 : 1))[0]; };
  const e = steps(T, f.p), r = { shape: s, skin: f.skin, hair: votes('hair'), hairColour: f.hairColour, beard: votes('beard'), glasses: votes('glasses'), lips: f.lips, eyes: f.eyes, ...(seen.find(m => m.cloth) ? { cloth: seen.find(m => m.cloth).cloth } : {}) }, out = { uneven: round(uneven(T, f.p) * 1000) / 1000, eyes: round(e[7] * 10) / 10, px: round(f.px) };
  seen = []; say({ t: 'made', r, q, seen: out });
}

// ---------- the drawing ----------
const g = cv.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: true, preserveDrawingBuffer: false });
const VS = 'attribute vec3 p,n,c;attribute vec2 k;uniform vec4 a;uniform vec3 v;varying vec3 N,O,L;varying vec2 S;vec3 q(vec3 o){float w=k.x;float y=a.x*w,x=a.y*w,z=a.z*w;o=vec3(o.x*cos(z)-o.y*sin(z),o.x*sin(z)+o.y*cos(z),o.z);o=vec3(o.x,o.y*cos(x)-o.z*sin(x),o.y*sin(x)+o.z*cos(x));return vec3(o.x*cos(y)+o.z*sin(y),o.y,o.z*cos(y)-o.x*sin(y));}void main(){vec3 b=vec3(0.,-4.,-4.);vec3 o=q(p-b)+b;N=q(n);O=c;L=p;S=k;float d=1./(1.-o.z*.012);gl_Position=vec4((o.x)*v.x*d,(o.y-v.y)*v.x*d,-o.z*.02,1.);}';
const FS = 'precision highp float;varying vec3 N,O,L;varying vec2 S;uniform float st;uniform vec3 i,e,dc,tc;uniform float dr;void main(){vec3 n=normalize(N),c=O;if(S.y<-.5&&dr>.5&&L.z>-3.&&L.y<-12.4){float q=L.x*.75+L.y+21.;float in1=smoothstep(-2.05,-1.95,q)*(1.-smoothstep(8.45,8.55,q)),in2=smoothstep(-1.35,-1.25,q)*(1.-smoothstep(7.75,7.85,q));c=mix(c,mix(tc,dc,in2),in1);}float g=0.;if(S.y>1.5){vec3 m=normalize(L-e*vec3(sign(L.x),1.,1.));float r=length(m.xy-i.xy);float z=step(0.,m.z);c=mix(vec3(.96,.95,.94),O,z*(1.-smoothstep(.40,.46,r)));c=mix(c,O*.45,z*smoothstep(.30,.44,r)*(1.-smoothstep(.42,.48,r)));c=mix(c,vec3(.03),z*(1.-smoothstep(.17,.21,r)));c=mix(c,vec3(1.),z*(1.-smoothstep(.07,.10,length(m.xy-i.xy-vec2(-.13,.16)))));gl_FragColor=vec4(c*(.80+.25*max(0.,n.y*.3+n.z*.7)),1.);return;}g=max(0.,S.y);'
  + 'float d=dot(n,normalize(vec3(-.45,.55,.75)))*.5+.5,f=dot(n,normalize(vec3(.8,.1,.45)))*.5+.5;float w=.40+.60*pow(d,1.5)+.14*f*f;if(st>1.5){w=.62+.20*step(.55,d)+.20*step(.80,d);}if(st>.5&&st<1.5){c=mix(c,vec3(dot(c,vec3(.3,.59,.11)))*vec3(1.06,1.,.94),.28);w=.46+.62*d*d;}'
  + 'if(n.z<-.02)c*=.32;vec3 warm=mix(vec3(1.04,.90,.86),vec3(1.),smoothstep(.45,.95,w));vec3 o=c*w*warm;float rim=pow(1.-max(0.,n.z),3.);o+=rim*(st>1.5?0.:.20)*vec3(.85,.9,1.);float sp=pow(max(0.,dot(n,normalize(vec3(-.25,.35,.9)))),40.);o+=sp*(st>.5?.0:.10+g*.45);if(st>1.5)o*=smoothstep(.10,.26,n.z)*.75+.25;gl_FragColor=vec4(clamp(o,0.,1.),1.);}';
let P = null, U = null, B = null, lost = false;
function program() { const mk = (t, s) => { const o = g.createShader(t); g.shaderSource(o, s); g.compileShader(o); if (!g.getShaderParameter(o, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(o) || 'gl'); return o; }; P = g.createProgram(); g.attachShader(P, mk(g.VERTEX_SHADER, VS)); g.attachShader(P, mk(g.FRAGMENT_SHADER, FS)); ['p', 'n', 'c', 'k'].forEach((x, i) => g.bindAttribLocation(P, i, x)); g.linkProgram(P); if (!g.getProgramParameter(P, g.LINK_STATUS)) throw new Error('gl'); U = Object.fromEntries(['a', 'v', 'st', 'i', 'e', 'dc', 'tc', 'dr'].map(x => [x, g.getUniformLocation(P, x)])); B = [0, 1, 2, 3].map(() => g.createBuffer()); B.i = g.createBuffer(); }

/** One mesh made of parts: points, colours, how much each point turns with the head, and how it shines (2: an eye). */
class Mesh { constructor() { this.p = []; this.c = []; this.k = []; this.f = []; }
  at(x, y, z, c, w = 1, s = 0) { this.p.push(x, y, z); this.c.push(...c); this.k.push(w, s); return this.p.length / 3 - 1; }
  grid(nu, nv, point, colour, w = 1, s = 0, shut = true) { const b = this.p.length / 3; for (let j = 0; j <= nv; j++) for (let i = 0; i < nu + (shut ? 0 : 1); i++) { const q = point(i / nu, j / nv); this.at(q[0], q[1], q[2], typeof colour === 'function' ? colour(i / nu, j / nv, q) : colour, typeof w === 'function' ? w(q, j / nv) : w, s); }
    const n = nu + (shut ? 0 : 1); for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const a = b + j * n + i, a2 = b + j * n + (i + 1) % n; this.f.push(a, a + n, a2, a2, a + n, a2 + n); } return b; }
  ball(x, y, z, a, b, c, col, s = 0, nu = 18, nv = 12) { return this.grid(nu, nv, (u, v) => { const t = v * PI, q = u * 2 * PI; return [x + a * sin(t) * sin(q), y + b * cos(t), z + c * sin(t) * cos(q)]; }, col, 1, s); }
  tube(l, r, col, shut, s = .6) { const n = l.length, at1 = i => l[shut ? (i + n) % n : cl(i, 0, n - 1)]; return this.grid(7, shut ? n : n - 1, (u, v) => { const i = round(v * (shut ? n : n - 1)), o = at1(i), a = at1(i - 1), b = at1(i + 1), d = norm([b[0] - a[0], b[1] - a[1], b[2] - a[2]]), e = norm(cross(d, abs(d[2]) > .9 ? [0, 1, 0] : [0, 0, 1])), h = cross(d, e), q = -u * 2 * PI; return [0, 1, 2].map(k => o[k] + (e[k] * cos(q) + h[k] * sin(q)) * r); }, col, 1, s); } }
const norm = v => { const l = hypot(...v) || 1; return v.map(x => x / l); }, cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], col = h => rgb(/^#[0-9a-f]{6}$/i.test(h) ? h : '#888888').map(v => (v / 255) ** 1.08), dim = (c, t) => c.map(v => v * (1 - t)), blend = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));

let R = null, WEAR = null, LEVEL = 1, M = null, faceN = 0, base = null, live = null, faceTri = null, ribs = null, sub = null, EYE = [3.2, 2.6, 2.6], broken = 0;
function build() {
  if (!R) return; const face = shaped(T, R.shape), H = whole(T, face), m = new Mesh(), skin = col(R.skin), hairC = col(R.hairColour), clothC = col(R.cloth ?? '#1f9e9a'), lips = col(R.lips), at3 = i => [face[i * 3], face[i * 3 + 1], face[i * 3 + 2]], st3 = R.beard, half = H.half; broken = holes(H.f);
  // the head: skin, lips, and a beard or moustache as colour in the skin
  const n = H.p.length / 3; for (let i = 0; i < n; i++) { const x = H.p[i * 3], y = H.p[i * 3 + 1], z = H.p[i * 3 + 2]; let c = skin; if (i < 468) { const tx = abs(T.p[i * 3]), ty = T.p[i * 3 + 1]; c = blend(c, [c[0], c[1] * .72, c[2] * .70], .30 * exp(-(((tx - 4.2) / 1.9) ** 2 + ((ty + .6) / 1.7) ** 2)));
      const under = max(st(-5.6, -6.5, ty), st(-1.6, -4.2, ty) * st(4.3, 5.6, tx), st(-2.8, -4.4, ty) * st(2.9, 3.6, tx)), over = st(2.9, 2.3, tx) * st(-2.3, -2.7, ty) * st(-4.3, -3.6, ty), b = st3 === 'Beard' ? max(under, over) * .94 : st3 === 'Stubble' ? max(under, over) * .34 : st3 === 'Moustache' ? over * .94 : 0;
      if (b > 0 && !IN_LIPS.has(i)) { c = blend(c, hairC, b); if (st3 === 'Beard') { const q = under * .32; H.p[i * 3 + 1] -= q * st(-6, -9, ty) * 1.4; H.p[i * 3 + 2] += q; } } if (IN_LIPS.has(i)) c = LIPS_OUT.includes(i) ? blend(c, lips, .5) : lips; if (LASH.has(i)) c = blend(c, [.07, .05, .06], .72); } else if (st3 === 'Beard' || st3 === 'Stubble') { const b = st(-3.4, -5.2, y) * st(-7.5, -3.5, z); c = blend(c, hairC, b * (st3 === 'Beard' ? .9 : .3)); }
    m.at(x, y, z, c); } m.f.push(...H.f); faceN = n; faceTri = H.f;
  // eyes, the mouth from inside, ears
  const ex = (abs(face[33 * 3]) + abs(face[133 * 3])) / 2, ey = (face[33 * 3 + 1] + face[133 * 3 + 1] + face[159 * 3 + 1] + face[145 * 3 + 1]) / 4, er = hypot(face[33 * 3] - face[133 * 3], face[33 * 3 + 1] - face[133 * 3 + 1]) * .56, ez = face[159 * 3 + 2] - er * .93; EYE = [ex, ey, ez]; m.eyes = m.p.length / 3; for (const s of [-1, 1]) m.ball(s * ex, ey, ez, er, er, er, col(R.eyes), 2, 26, 18);
  m.eyesEnd = m.p.length / 3; const lw = abs(face[78 * 3]), my = (face[13 * 3 + 1] + face[14 * 3 + 1]) / 2, mz = face[13 * 3 + 2]; m.ball(0, my - .5, mz - 2.3, lw * .98, 1.5, 1.5, [.25, .05, .07]); m.teeth = m.p.length / 3; m.grid(12, 2, (u, v) => { const x = (u - .5) * lw * 1.5; return [x, my + .28 - v * .55, mz - .55 - (x / lw) ** 2 * 1.1]; }, [.97, .96, .92], 1, .3, false);
  for (const s of [-1, 1]) if (R.hair !== 'Headscarf') { m.ball(s * (half + .18), 1.1, -3.1, .62, 1.75, 1.15, dim(skin, .05)); m.ball(s * (half + .52), 1.1, -2.85, .34, 1.05, .62, dim(skin, .22)); if (R.extra === 'Earrings') m.ball(s * (half + .45), -.95, -2.7, .36, .36, .36, [1, .80, .25], .8, 12, 8); }
  // brows lie on the face and move with it
  ribs = { from: m.f.length, b: m.p.length / 3, thick: [.55, .8, 1.1][R.brows ?? 1] ?? .8 }; for (let q = 0; q < 2; q++) { const b = m.p.length / 3; for (let i = 0; i < 10; i++) m.at(0, 0, 0, dim(R.hair === 'None' || R.hair === 'Headscarf' || R.hair === 'Turban' ? blend(hairC, [.12, .08, .07], .5) : hairC, .25)); for (let i = 0; i < 4; i++) m.f.push(...(!q ? [b + i, b + i + 5, b + i + 1, b + i + 1, b + i + 5, b + i + 6] : [b + i, b + i + 1, b + i + 5, b + i + 1, b + i + 6, b + i + 5])); }
  ribs.to = m.f.length; if (R.extra === 'Bindi') { const o = at3(9); m.ball(0, o[1] + .1, o[2] + .06, .3, .3, .16, [.72, .06, .16], .3, 12, 8); }
  hair(m, face, half, HAIR[R.hair]?.cloth ? clothC : hairC, H.p); glasses(m, face, half); bust(m, skin);
  const f = Uint16Array.from(m.f); M = { p: Float32Array.from(m.p), n: new Float32Array(m.p.length), c: Float32Array.from(m.c), k: Float32Array.from(m.k), f, m }; base = Float64Array.from(H.p); live = Float64Array.from(base);
  sub = LEVEL > 1 ? finer(faceTri, faceN) : null; normals(M.p, M.f, M.n, 0, M.f.length); say({ t: 'drawn', holes: broken }); sent = false; draw();
}
/** Level 2: every triangle of the head becomes four, and the new points are pulled round. */
function finer(f, n) { const e = new Map(), pair = [], tri = [], mid2 = (a, b) => { const k = a < b ? a * 65536 + b : b * 65536 + a; let i = e.get(k); if (i === undefined) { i = n + pair.length / 2; e.set(k, i); pair.push(a, b); } return i; }; for (let i = 0; i < f.length; i += 3) { const [a, b, c] = [f[i], f[i + 1], f[i + 2]], x = mid2(a, b), y = mid2(b, c), z = mid2(c, a); tri.push(a, x, z, x, b, y, z, y, c, x, y, z); } const t = n + pair.length / 2; return { pair, tri: Uint16Array.from(tri), p: new Float32Array(t * 3), n: new Float32Array(t * 3), c: new Float32Array(t * 3), k: new Float32Array(t * 2).map((_, i) => i % 2 ? 0 : 1), total: t }; }
function normals(p, f, n, from, to) { for (let i = from; i < to; i++) { const q = f[i] * 3; n[q] = n[q + 1] = n[q + 2] = 0; } for (let i = from; i < to; i += 3) { const a = f[i] * 3, b = f[i + 1] * 3, c = f[i + 2] * 3, ux = p[b] - p[a], uy = p[b + 1] - p[a + 1], uz = p[b + 2] - p[a + 2], vx = p[c] - p[a], vy = p[c + 1] - p[a + 1], vz = p[c + 2] - p[a + 2], x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx; for (const q of [a, b, c]) { n[q] += x; n[q + 1] += y; n[q + 2] += z; } } for (let j = from; j < to; j++) { const i = f[j] * 3, l = hypot(n[i], n[i + 1], n[i + 2]) || 1; n[i] /= l; n[i + 1] /= l; n[i + 2] /= l; } }      // seen twice, a point stays as it is

const HAIR = { Short: { f: 6.4, s: 1.6, b: -3.2, up: 1.0 }, Fade: { f: 6.8, s: 4.2, b: 1.5, up: .55 }, Bun: { f: 6.6, s: 1.2, b: -3.6, up: .6 }, Curls: { f: 6.1, s: -.6, b: -4.5, up: 2.0, curl: .55 }, Bob: { f: 6.2, s: -7.2, b: -8.2, up: 1.0, fall: 1 }, Long: { f: 6.6, s: -17, b: -19, up: .9, fall: 1 }, Waves: { f: 6.4, s: -15.5, b: -17, up: 1.2, fall: 1, wave: .8 }, Headscarf: { f: 7.3, s: -11, b: -14, up: 1.1, fall: 1, cloth: 1 }, Turban: { f: 6.3, s: 2.6, b: -1.5, up: 3.6, cloth: 1, fold: 1 } };
function hair(m, face, half, c, H) {
  const h = HAIR[R.hair]; if (!h) return; const grow = face[10 * 3 + 1] - 8.26, F0 = h.f + grow, O = [0, 1.6, -3.8], V = []; for (let i = 0; i < H.length; i += 3) { const v = [H[i] - O[0], H[i + 1] - O[1], H[i + 2] - O[2]], l = hypot(...v); V.push([v[0] / l, v[1] / l, v[2] / l, l]); }
  const skull = d => { let s = 0, w = 1e-9; for (const v of V) { const k = v[0] * d[0] + v[1] * d[1] + v[2] * d[2]; if (k < .82) continue; const q = exp((k - 1) * 90); s += v[3] * q; w += q; } return s / w; };      // how far out the head is in this direction
  const edge = u => { const q = abs(u <= .5 ? u : u - 1) * 2; return lerp(lerp(F0 - O[1], h.s - O[1], st(.20, .38, q)), h.b - O[1], st(.5, .8, q)); };      // u: 0 the forehead, .25 the side, .5 behind
  const NU = 56, NV = 30, rows = []; for (let i = 0; i < NU; i++) { const u = i / NU, q = u * 2 * PI, y1 = edge(u), out = (t, th = 1) => { const d = [sin(t) * sin(q), cos(t), sin(t) * cos(q)], thick = (h.cloth ? .75 : .42) + h.up * (.35 + .65 * max(0, d[1])) * th, r = skull(d) + thick; return [d[0] * r, d[1] * r, d[2] * r]; };
    let lo = 0, hi = PI * .56; const fall = y1 < -1; if (fall) lo = hi = PI / 2; else for (let k = 0; k < 16; k++) { const t = (lo + hi) / 2; if (out(t)[1] > y1) lo = t; else hi = t; } const arc = hi, rim = out(arc), len = fall ? rim[1] - y1 : 0, total = arc * 9 + len, col1 = [];
    for (let j = 0; j <= NV; j++) { const v = j / NV, s = v * total, t = min(s / 9, arc), fr = max(0, s - arc * 9), thin = h.cloth || fall ? 1 : lerp(1, .15, st(.72, 1, v)), o = out(t, thin); let k = 1; if (h.curl) k += h.curl * .13 * (sin(q * 9 + v * 4) * cos(v * 21)); if (h.fold) k += .03 * sin(v * 26 + q * 1.5); if (h.wave) k += .05 * h.wave * sin(s * 1.1 + q * 2) * st(.3, .8, v);
      const inn = fr ? (h.cloth ? .16 * st(0, 9, fr) : -.10 * st(5, 14, fr) + .03 * st(0, 4, fr)) : 0, x = o[0] * (k + inn), z = o[2] * (k + inn) * (fr && o[2] > 0 ? lerp(1, .5, st(0, 5, fr)) : 1); col1.push([O[0] + x, O[1] + (fr ? rim[1] - fr : o[1] * k), O[2] + z]); } rows.push(col1); }
  m.grid(NU, NV, (u, v) => rows[round(u * NU) % NU][round(v * NV)], (u, v) => h.fold ? dim(c, .16 * (.5 + .5 * sin(v * 26 + u * 9.4))) : h.cloth ? c : blend(dim(c, .12), c, .5 + .5 * sin(u * 2 * PI * 22)), q => h.fall ? st(-19, -6, q[1]) * .75 + .25 : 1, h.cloth ? .05 : .35);
  if (R.hair === 'Bun') m.ball(0, face[10 * 3 + 1] + 5.2, -5.2, 2.7, 2.4, 2.7, c, .35); if (h.cloth && h.fall) m.grid(30, 8, (u, v) => { const q = (u - .5) * 2.1 * PI * .5, y = lerp(face[152 * 3 + 1] + .6, -15.5, v), r = lerp(half * .72, half + 2.8, st(0, .7, v)); return [sin(q) * r, y - cos(q) * .6, -2.2 + cos(q) * lerp(5.4, 7.2, v)]; }, (u, v) => dim(c, .10 + .08 * sin(u * 20 + v * 6)), q => st(-15, -7, q[1]) * .8 + .1, .05, false);
}
function glasses(m, face, half) { if (R.glasses === 'None' || !R.glasses) return; const ink = [.09, .09, .12], z = max(face[6 * 3 + 2], face[159 * 3 + 2]) + .75, y = (face[159 * 3 + 1] + face[145 * 3 + 1]) / 2 - .25, x0 = abs(face[159 * 3]), rx = 2.15, ry = R.glasses === 'Square' ? 1.65 : 1.95, sq = R.glasses === 'Square' ? .45 : 1;
  for (const s of [-1, 1]) { m.tube(Array.from({ length: 28 }, (_, i) => { const a = i / 28 * 2 * PI, X = sin(a), Y1 = cos(a); return [s * (x0 + sign1(X) * abs(X) ** sq * rx), y + sign1(Y1) * abs(Y1) ** sq * ry, z - max(0, sign1(X) * abs(X) ** sq) * .75]; }), .17, ink, true); m.tube([[s * (x0 + rx), y + .5, z - .8], [s * (half + .35), y + .6, z - 3], [s * (half + .5), y + .5, -2.6]], .15, ink, false); }
  m.tube([[-(x0 - rx), y + .5, z], [0, y + .8, z + .15], [x0 - rx, y + .5, z]], .15, ink, false); }
function bust(m, skin) { const w = WEAR ?? {}, main = col(w.main ?? '#2f6fff'), trim = col(w.trim ?? '#1e4fd0'), drape = w.drape ? col(w.drape) : null, neck = w.neck ?? 'round';
  const L = [[-1, 3.6, 4.4, -6.2], [-5, 4.3, 4.6, -5.4], [-9.5, 4.3, 4.4, -4.4], [-12.2, 4.8, 4.8, -3.9], [-13.8, 7.0, 5.5, -3.6], [-15, 10.0, 6.2, -3.4], [-16.6, 12.6, 6.9, -3.2], [-19, 14.0, 7.5, -3.0], [-23, 14.4, 8.0, -2.8], [-28, 14.6, 8.4, -2.6]], n = L.length - 1;
  const at = v => { const i = min(n - 1, Math.floor(v * n)), t = v * n - i, a = L[i], b = L[i + 1]; return a.map((x, k) => lerp(x, b[k], t)); };
  m.grid(96, 72, (u, v) => { const q = u * 2 * PI, [y, a, b, z] = at(v), sh = st(-13, -19, y); return [sin(q) * a, y - abs(sin(q)) ** 2 * sh * .9, z + cos(q) * b]; }, (u, v, q) => { const x = abs(q[0]), f = q[2] > -3 ? 1 : 0, cut = neck === 'vee' ? -13.2 - f * max(0, 3.8 - x) * 1.25 : neck === 'collar' ? -10.8 : neck === 'open' ? -14.6 - f * max(0, 1 - (x / 6) ** 2) * 1.6 : -13.4; if (q[1] > cut + .45) return skin; if (q[1] > cut - .45) return trim;
      if (neck === 'collar' && f && x < .55) return trim; return main; }, q => st(-14.5, -8, q[1]), -1); }

/** Puts the moved face, the brows and the eyes into the buffers and draws once. */
const E = { blink: 0, open: 0, smile: 0, brow: 0, wink: false, yaw: 0, pitch: 0, roll: 0, lx: 0, ly: 0 }; let sent = false;
function draw(w = cv.width, h = cv.height) {
  if (!M || !g || lost || !w) return; if (!P) program(); moved(base, E, live); const p = M.p; for (let i = 0; i < live.length; i++) p[i] = live[i];
  for (let q = 0; q < 2; q++) { const l = BROWS[q], b = ribs.b + q * 10; for (let i = 0; i < 5; i++) { const u = l[i], d = l[9 - i], hi = [0, 1, 2].map(k => live[u * 3 + k]), lo = [0, 1, 2].map(k => live[d * 3 + k]), c = hi.map((v, k) => (v + lo[k]) / 2), t = ribs.thick * (i === 0 ? .45 : 1); for (let k = 0; k < 3; k++) { p[(b + i) * 3 + k] = lerp(c[k], hi[k], t) + (k === 2 ? .20 : 0); p[(b + i + 5) * 3 + k] = lerp(c[k], lo[k], t) + (k === 2 ? .20 : 0); } } }
  const back = [E.blink, max(E.blink, E.wink ? 1 : 0)], half2 = (M.m.eyesEnd - M.m.eyes) / 2; for (let i = M.m.eyes; i < M.m.eyesEnd; i++) p[i * 3 + 2] = M.m.p[i * 3 + 2] - back[i - M.m.eyes < half2 ? 0 : 1] * 1.1;      // a lid comes down in front of the eye
  const fN = faceTri.length; normals(p, M.f, M.n, 0, fN); normals(p, M.f, M.n, ribs.from, ribs.to); g.viewport(0, 0, w, h); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.enable(g.DEPTH_TEST); g.disable(g.CULL_FACE); g.useProgram(P);
  g.uniform4f(U.a, E.yaw, E.pitch, E.roll, 0); g.uniform3f(U.v, 1 / 17.2, -1.9, 0); g.uniform1f(U.st, { Soft: 0, Clay: 1, Comic: 2 }[R.style] ?? 0); g.uniform3f(U.i, cl(E.lx, -1, 1) * .22, cl(E.ly, -1, 1) * .16, 0); g.uniform3f(U.e, ...EYE); g.uniform1f(U.dr, WEAR?.drape ? 1 : 0); g.uniform3f(U.dc, ...col(WEAR?.drape ?? '#888888')); g.uniform3f(U.tc, ...col(WEAR?.trim ?? '#1e4fd0'));
  const send = (i, a, n) => { g.bindBuffer(g.ARRAY_BUFFER, B[i]); g.bufferData(g.ARRAY_BUFFER, a, g.DYNAMIC_DRAW); g.enableVertexAttribArray(i); g.vertexAttribPointer(i, n, g.FLOAT, false, 0, 0); }, tri = f => { g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, B.i); g.bufferData(g.ELEMENT_ARRAY_BUFFER, f, g.DYNAMIC_DRAW); g.drawElements(g.TRIANGLES, f.length, g.UNSIGNED_SHORT, 0); };
  const flip = M.n; send(0, p, 3); send(1, flip, 3); send(2, M.c, 3); send(3, M.k, 2); if (!sub) return void tri(M.f);
  tri(M.f.subarray(fN)); const s = sub, n = faceN; s.p.set(p.subarray(0, n * 3)); s.n.set(flip.subarray(0, n * 3)); if (!s.done) { s.c.set(M.c.subarray(0, n * 3)); }
  for (let i = 0; i < s.pair.length; i += 2) { const a = s.pair[i] * 3, b = s.pair[i + 1] * 3, o = (n + i / 2) * 3, dx = p[b] - p[a], dy = p[b + 1] - p[a + 1], dz = p[b + 2] - p[a + 2], ka = (dx * flip[a] + dy * flip[a + 1] + dz * flip[a + 2]) / 2, kb = -(dx * flip[b] + dy * flip[b + 1] + dz * flip[b + 2]) / 2; for (let k = 0; k < 3; k++) { s.p[o + k] = (p[a + k] + p[b + k]) / 2 - (ka * flip[a + k] + kb * flip[b + k]) * .28; s.n[o + k] = flip[a + k] + flip[b + k]; if (!s.done) s.c[o + k] = (M.c[a + k] + M.c[b + k]) / 2; } }
  s.done = true; send(0, s.p, 3); send(1, s.n, 3); send(2, s.c, 3); send(3, s.k, 2); tri(s.tri);
}

// ---------- moving ----------
let how = 'full', goal = {}, words = null, wordAt = 0, hand = null, turned = 0, tipped = 0, frame = 0, last = 0, blinkAt = 2;
function size() { const r = min(2, devicePixelRatio || 1) * (LEVEL > 1 ? 1 : .8), w = max(2, round(cv.clientWidth * r)), h = max(2, round(cv.clientHeight * r)), s = min(w, h); if (cv.width !== s || cv.height !== s) { cv.width = cv.height = s; cv.style.objectFit = 'contain'; } }
function tick(now) {
  frame = 0; const t = now / 1000, slow = how === 'save' ? 100 : LEVEL > 1 ? 28 : 45, talking = !!words; if (now - last < slow) return next(); const dt = min(.2, (now - last) / 1000); last = now; const near = (a, b, k) => a + (b - a) * (1 - exp(-k * dt)), idle = how === 'full';
  let open = goal.open ?? 0; if (talking) { const i = Math.floor((now - wordAt) / 83); if (i >= words.length) { words = null; say({ t: 'said' }); } else open = words[i]; }
  if (idle && t > blinkAt + .16) blinkAt = t + 2.2 + (sin(t * 91) + 1) * 1.6; const b = idle && t > blinkAt ? sin(cl((t - blinkAt) / .16) * PI) : 0;
  E.blink = max(goal.blink ?? 0, b); E.wink = !!goal.wink; E.open = near(E.open, open, 16); E.smile = near(E.smile, goal.smile ?? .25, 8); E.brow = near(E.brow, goal.brow ?? 0, 8); E.yaw = near(E.yaw, turned + (goal.yaw ?? 0) + (idle && !hand ? sin(t * .55) * .16 : 0), 9); E.pitch = near(E.pitch, tipped + (idle && !hand ? sin(t * .4) * .04 : 0), 9); E.roll = near(E.roll, goal.tilt ?? 0, 9); E.lx = near(E.lx, idle ? sin(t * .7) * .5 : 0, 5); E.ly = near(E.ly, idle ? sin(t * .5) * .3 : 0, 5);
  size(); try { draw(); } catch (e) { console.error(String(e)); return say({ t: 'no', why: 'files' }); } next();
}
let rest = 0; const next = () => { if (frame || document.hidden) return; if (how === 'full' || words || hand || performance.now() < rest) frame = requestAnimationFrame(tick); }, wake = () => { rest = performance.now() + 900; next(); };
const still = () => { Object.assign(E, { blink: goal.blink ?? 0, wink: !!goal.wink, open: goal.open ?? 0, smile: goal.smile ?? .25, brow: goal.brow ?? 0, yaw: turned + (goal.yaw ?? 0), pitch: tipped, roll: goal.tilt ?? 0, lx: 0, ly: 0 }); size(); draw(); };
cv.addEventListener('pointerdown', e => { hand = [e.clientX, e.clientY, turned, tipped]; try { cv.setPointerCapture(e.pointerId); } catch { /* gone */ } wake(); });
cv.addEventListener('pointermove', e => { if (!hand) return; turned = cl(hand[2] + (e.clientX - hand[0]) / max(80, cv.clientWidth) * 3, -1.9, 1.9); tipped = cl(hand[3] + (e.clientY - hand[1]) / max(80, cv.clientHeight) * 1.6, -.5, .5); if (how === 'still') still(); else wake(); }); for (const n of ['pointerup', 'pointercancel']) cv.addEventListener(n, () => { hand = null; wake(); });
/** A picture with nothing behind the head, and a small mark that says what it is. */
function shot(w, mark) { if (!M) return say({ t: 'no', why: 'files' }); const s = cl(w | 0, 256, 1600), was = [cv.width, cv.height], c = document.createElement('canvas'); cv.width = cv.height = s; draw(s, s); c.width = c.height = s; const x = c.getContext('2d'); x.drawImage(cv, 0, 0); [cv.width, cv.height] = was; draw();
  const l = String(mark ?? '').slice(0, 24); if (l) { x.font = `600 ${round(s * .034)}px system-ui,sans-serif`; const tw = x.measureText(l).width, h = s * .058, X = (s - tw) / 2 - h * .45, Y1 = s * .925; x.fillStyle = 'rgba(16,18,28,.62)'; x.beginPath(); x.roundRect ? x.roundRect(X, Y1, tw + h * .9, h, h / 2) : x.rect(X, Y1, tw + h * .9, h); x.fill(); x.fillStyle = '#fff'; x.textBaseline = 'middle'; x.fillText(l, X + h * .45, Y1 + h * .53); }
  say({ t: 'shot', d: c.toDataURL('image/png'), w: s }); }

const num = (v, a, b) => typeof v === 'number' && Number.isFinite(v) ? cl(v, a, b) : undefined;
globalThis.eye = m => { switch (m?.t) {
  case 'photo': void photo(m.i | 0, m.d); break;
  case 'work': work(); break;
  case 'forget': seen = []; break;
  case 'look': R = { ...m.r }; WEAR = m.wear ?? null; LEVEL = m.level === 2 ? 2 : 1; try { build(); if (how === 'full') next(); else still(); } catch (e) { console.error(String(e?.stack ?? e)); say({ t: 'no', why: 'files' }); } break;
  case 'do': goal = { blink: num(m.e?.blink, 0, 1), open: num(m.e?.open, 0, 1), smile: num(m.e?.smile, -.5, 1), brow: num(m.e?.brow, -1, 2.2), yaw: num(m.e?.yaw, -1.6, 1.6), tilt: num(m.e?.tilt, -.4, .4), wink: m.e?.wink === true }; if (how === 'still') still(); else wake(); break;
  case 'say': if (how === 'still') { say({ t: 'said' }); break; } words = mouth(m.l); wordAt = performance.now(); next(); break;
  case 'run': how = ['full', 'save', 'still'].includes(m.how) ? m.how : 'full'; if (how === 'still') { words = null; if (M) still(); } else wake(); break;
  case 'turn': turned = num(m.by, -1.9, 1.9) ?? 0; tipped = 0; if (how === 'still') still(); else wake(); break;
  case 'shot': shot(m.w, m.mark); break;
} };
addEventListener('message', e => { if (e.source === parent && parent !== window) globalThis.eye(e.data); });
document.addEventListener('visibilitychange', () => { if (!document.hidden && M) { if (how === 'still') still(); else wake(); } }); addEventListener('resize', () => { if (M) { size(); draw(); } }); addEventListener('pagehide', () => { seen = []; look?.close?.(); look = null; });
cv.addEventListener('webglcontextlost', e => { e.preventDefault(); lost = true; }); cv.addEventListener('webglcontextrestored', () => { lost = false; P = null; if (M) { sent = false; draw(); } });
say({ t: 'ready', gl: !!g, files: !!F['face.task'] && !!F['vision.wasm'] });
