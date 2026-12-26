// The eye: our own camera page, shown inside the app (a locked web view on phones, a frame in the web app). It opens the camera of this phone, looks with free vision
// files that stay on the phone, and tells the app in numbers and names what it sees. No picture leaves this page: it can talk to our server only to read files (see the page's rules in eye_page.py).
//   to the app: {t:'load',a,b} · {t:'ready'} · {t:'hand',n,s,x,y,w,o} · {t:'pose',p:[x,y,z in mm, seen in %] × 33} · {t:'name',k,l:[[name,score]],photo} · {t:'slow',ms} · {t:'bye'} · {t:'no',why}
//   from the app (window.eye): {t:'stop'} · {t:'go'} · {t:'flip'} · {t:'want',k} · {t:'photo',d} · {t:'paint',c,bad}
const C = JSON.parse(document.getElementById('c').textContent), Q = new URLSearchParams(location.search), v = document.getElementById('v'), o = document.getElementById('o'), F = C.files;
const DO = { hand: 'hand', pose: 'pose', name: 'name' }[Q.get('do')] ?? 'hand', FPS = { hand: 8, pose: 12, name: 1.6 }[DO], BONES = [11, 12, 11, 13, 13, 15, 12, 14, 14, 16, 11, 23, 12, 24, 23, 24, 23, 25, 25, 27, 24, 26, 26, 28, 27, 31, 28, 32];
const HOME = globalThis.location?.ancestorOrigins?.[0] || (globalThis.document?.referrer ? new URL(document.referrer).origin : globalThis.location?.origin);      // the web app this page stands in: nobody else gets a word
const say = m => { const s = JSON.stringify(m); if (globalThis.ReactNativeWebView) ReactNativeWebView.postMessage(s); else if (parent !== window) parent.postMessage({ eye: s }, HOME); else console.log(s); };      // only our own web app may put this page in a frame
let cam = Q.get('cam') === 'back' ? 'environment' : 'user', stream = null, look = null, kind = Q.get('kind') ?? 'things', timer = 0, run = 0, times = [], told = false, last = 0, paint = { c: '#ffffff', bad: [] }, loading = null, quiet = 0, fresh = false;

const MODEL = { hand: () => 'hands.task', pose: () => 'poses.task', name: () => ({ birds: 'birds.tflite', plants: 'plants.tflite', insects: 'insects.tflite', india: 'look.tflite' })[kind] ?? 'things.tflite' };
/** Can this browser do it? The small program is one that needs the fast path the files are made for (since 2021 on Android, 2023 on iPhone). */
const able = () => { try { return WebAssembly.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11])); } catch { return false; } };

/** Reads the files once and keeps them on the phone; the app shows how far it is. */
async function files(names) {
  if (names.some(n => !F[n])) throw new Error('files');
  let bag = null; try { bag = await caches.open('eye'); const good = new Set(Object.values(F).map(f => f.url)); for (const r of await bag.keys()) if (!good.has(new URL(r.url).pathname)) await bag.delete(r); } catch { /* no room to keep them: read them again next time */ }
  const have = await Promise.all(names.map(async n => { try { const h = await bag?.match(F[n].url); return h ? new Uint8Array(await h.arrayBuffer()) : null; } catch { return null; } }));
  const all = names.reduce((s, n, i) => s + (have[i] ? 0 : F[n].size), 0); let got = 0, said = 0;
  return Promise.all(names.map(async (n, i) => {
    if (have[i]?.length === F[n].size) return have[i];
    const r = await fetch(F[n].url); if (!r.ok) throw new Error(r.status === 503 ? 'wait' : 'files');
    const out = new Uint8Array(F[n].size), rd = r.body.getReader(); let at = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; if (at + value.length > out.length) throw new Error('files'); out.set(value, at); at += value.length; got += value.length; if (performance.now() - said > 200) { said = performance.now(); say({ t: 'load', a: got, b: all }); } }
    if (at !== out.length) throw new Error('files');
    try { await bag?.put(F[n].url, new Response(out)); } catch { /* the phone is full */ }
    return out;
  }));
}
let wasm = '';
async function open(name) {
  const [w, m] = await files(wasm ? [name] : ['vision.wasm', name]).then(l => wasm ? [null, l[0]] : l);
  if (w) wasm = URL.createObjectURL(new Blob([w], { type: 'application/wasm' }));
  const V = await import(F['vision.mjs'].url), way = { wasmLoaderPath: F['vision.js'].url, wasmBinaryPath: wasm }, base = { baseOptions: { modelAssetBuffer: m, delegate: 'CPU' } };
  if (DO === 'hand') return V.GestureRecognizer.createFromOptions(way, { ...base, runningMode: 'VIDEO', numHands: 1 });
  if (DO === 'pose') return V.PoseLandmarker.createFromOptions(way, { ...base, runningMode: 'VIDEO', numPoses: 1 });
  if (kind === 'india') return V.ImageEmbedder.createFromOptions(way, { ...base, runningMode: 'IMAGE', l2Normalize: true });
  return V.ImageClassifier.createFromOptions(way, { ...base, runningMode: 'IMAGE', maxResults: 3 });
}

async function camera() {
  let s; try { s = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: cam, width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 15, max: 30 } } }); }
  catch (e) { throw new Error({ NotAllowedError: 'camera', NotReadableError: 'busy', AbortError: 'busy' }[e?.name] ?? 'nocamera'); }
  if (!run) { s.getTracks().forEach(t => t.stop()); return; }
  stream?.getTracks().forEach(t => t.stop()); stream = s; v.srcObject = s; v.className = o.className = cam === 'user' ? 'me' : ''; await v.play().catch(() => {});
  s.getVideoTracks()[0].onended = () => { if (run && stream === s) no('busy'); };      // a call or another app took the camera
}
const letGo = () => { stream?.getTracks().forEach(t => t.stop()); stream = null; v.srcObject = null; o.getContext('2d').clearRect(0, 0, o.width, o.height); };
function stop() { run = 0; clearTimeout(timer); letGo(); }
function no(why) { stop(); say({ t: 'no', why }); }
async function go() {
  if (run) return; const me = run = performance.now() + 1; times = [];
  try {
    if (!able()) throw new Error('old'); if (!navigator.mediaDevices?.getUserMedia && Q.get('photo') !== '1') throw new Error('nocamera');
    if (Q.get('photo') !== '1') await camera();
    if (!look) { loading ??= open(MODEL[DO]()); try { look = await loading; } finally { loading = null; } }
    if (run !== me) return; fresh = true; timer = setTimeout(turn, 0);
  } catch (e) { if (run === me || !run) no(['old', 'files', 'wait', 'camera', 'busy', 'nocamera'].includes(e?.message) ? e.message : navigator.onLine === false ? 'offline' : 'files'); }
}

const cut = document.createElement('canvas'); cut.width = cut.height = 224; const cx = cut.getContext('2d', { willReadFrequently: true });
/** The middle of the picture as a square, a little smaller than the frame: that is where people point. */
const middle = (s, w, h, part) => { const a = Math.min(w, h) * part; cx.drawImage(s, (w - a) / 2, (h - a) / 2, a, a, 0, 0, 224, 224); return cut; };
function names(photo) {
  if (kind === 'india') { const e = look.embed(cut).embeddings[0].floatEmbedding; return say({ t: 'name', k: kind, l: near(e), ...(photo ? { photo: 1 } : {}) }); }
  const l = (look.classify(cut).classifications[0]?.categories ?? []).filter(x => x.score > 0.02).map(x => [x.categoryName || x.displayName, Math.round(x.score * 100) / 100]);
  say({ t: 'name', k: kind, l, ...(photo ? { photo: 1 } : {}) });
}
function near(e) {      // the pictures of our own list whose numbers are nearest; the list lies next to this page
  const I = C.india; if (!I) return []; const best = new Map(), n = I.size;
  for (let i = 0; i < I.rows.length; i++) { let s = 0; for (let j = 0, a = i * n; j < n; j++) s += I.v[a + j] * e[j]; const id = I.rows[i]; if (s > (best.get(id) ?? -1)) best.set(id, s); }
  return [...best].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([id, s]) => [id, Math.round(s * 100) / 100]);
}

function draw(p) {
  const w = v.videoWidth, h = v.videoHeight, g = o.getContext('2d'); if (o.width !== w) { o.width = w; o.height = h; } g.clearRect(0, 0, w, h); if (!p) return;
  g.lineWidth = Math.max(3, w / 110); g.lineCap = 'round';
  for (let i = 0; i < BONES.length; i += 2) { const a = p[BONES[i]], b = p[BONES[i + 1]]; if (a.visibility < 0.5 || b.visibility < 0.5) continue; const bad = paint.bad.includes(BONES[i]) && paint.bad.includes(BONES[i + 1]); g.strokeStyle = bad ? '#ffb020' : paint.c; g.beginPath(); g.moveTo(a.x * w, a.y * h); g.lineTo(b.x * w, b.y * h); g.stroke(); }
  g.fillStyle = paint.c; for (const i of [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]) if (p[i].visibility >= 0.5) { g.beginPath(); g.arc(p[i].x * w, p[i].y * h, Math.max(4, w / 90), 0, 7); g.fill(); }
}
function turn() {
  if (!run) return; const t = performance.now();
  try {
    if (v.readyState >= 2 && v.videoWidth && look && t > last) {
      last = t;
      if (DO === 'hand') {
        const r = look.recognizeForVideo(v, t), p = r.landmarks[0];
        if (p) { const m = [0, 5, 9, 13, 17], x = m.reduce((s, i) => s + p[i].x, 0) / 5, y = m.reduce((s, i) => s + p[i].y, 0) / 5, d = (a, b) => Math.hypot(p[a].x - p[b].x, (p[a].y - p[b].y) * v.videoHeight / v.videoWidth), w = d(0, 9), g = r.gestures[0]?.[0];
          const open = [[8, 6], [12, 10], [16, 14], [20, 18]].filter(([a, b]) => d(0, a) > d(0, b) * 1.1).length; quiet = 0;
          say({ t: 'hand', n: g && g.categoryName !== 'None' ? g.categoryName : '', s: Math.round((g?.score ?? 0) * 100) / 100, x: Math.round((cam === 'user' ? 1 - x : x) * 1000) / 1000, y: Math.round(y * 1000) / 1000, w: Math.round(w * 1000) / 1000, o: open }); }
        else if (quiet++ === 0) say({ t: 'hand', n: '', s: 0, x: 0, y: 0, w: 0, o: 0 });
      } else if (DO === 'pose') {
        const r = look.detectForVideo(v, t), p = r.landmarks[0], w = r.worldLandmarks[0]; draw(p); quiet = p ? 0 : quiet + 1;
        if (p) say({ t: 'pose', p: w.flatMap((a, i) => [Math.round(a.x * 1000), Math.round(a.y * 1000), Math.round(a.z * 1000), Math.round((p[i].visibility ?? 0) * 100)]) }); else if (quiet === 1) say({ t: 'pose', p: [] });
      } else { middle(v, v.videoWidth, v.videoHeight, 0.8); names(false); }
      if (fresh) { fresh = false; say({ t: 'ready' }); return void (timer = setTimeout(turn, 30)); }      // the very first look is slow: only then is it ready
      const took = performance.now() - t; times.push(took); if (times.length > 24) times.shift();
      if (!told && times.length === 24) { const ms = [...times].sort((a, b) => a - b)[12]; if (ms > (DO === 'name' ? 1500 : 300)) { told = true; say({ t: 'slow', ms: Math.round(ms) }); } }
    }
  } catch (e) { console.error(String(e)); return no('files'); }
  const took = performance.now() - t; timer = setTimeout(turn, Math.max((quiet > FPS * 8 ? 3 : 1) * 1000 / FPS - took, took * 0.6, 8));      // rests longer while nobody is there, and always leaves the phone time for the app
}

async function want(k) {
  if (DO !== 'name' || k === kind && look) return; kind = k; clearTimeout(timer); const old = look; look = null; old?.close(); if (!run) return;
  const me = run; try { const l = await open(MODEL.name()); if (run !== me || kind !== k) return l.close(); look = l; fresh = true; timer = setTimeout(turn, 0); } catch (e) { no(['files', 'wait'].includes(e?.message) ? e.message : 'files'); }
}
async function photo(d) {
  if (typeof d !== 'string' || !/^data:image\/(jpeg|png|webp);base64,/.test(d)) return; const i = new Image(); i.src = d;
  try { await i.decode(); if (!look) { loading ??= open(MODEL[DO]()); try { look = await loading; } finally { loading = null; } } middle(i, i.naturalWidth, i.naturalHeight, 1); names(true); } catch (e) { say({ t: 'no', why: ['files', 'wait'].includes(e?.message) ? e.message : 'photo' }); }
}
globalThis.eye = m => { switch (m?.t) {
  case 'stop': stop(); say({ t: 'bye' }); break;
  case 'go': go(); break;
  case 'flip': cam = cam === 'user' ? 'environment' : 'user'; if (run) camera().catch(e => no(e.message)); break;
  case 'want': want(String(m.k)); break;
  case 'photo': photo(m.d); break;
  case 'paint': paint = { c: /^#[0-9a-f]{6}$/i.test(m.c) ? m.c : '#ffffff', bad: Array.isArray(m.bad) ? m.bad : [] }; break;
} };
addEventListener('message', e => { if (e.source === parent && parent !== window) globalThis.eye(e.data); });
let slept = false; document.addEventListener('visibilitychange', () => { if (document.hidden) { slept = !!run; stop(); } else if (slept) { slept = false; go(); } });
addEventListener('pagehide', stop);
go();
