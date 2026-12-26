"""The movements of the 3D people for the workshop: every number comes from backend/app/assets/eye/body_fit.mjs, the file the phone uses too, worked out by node for one body. Nothing is written twice.
broken(files, file) -> what its own check says of every body and movement (pack.py checked writes it down)
names(file) -> {id: name}; rows(node, file, body, name) -> {secs, round, props, frames: [{R: 52 x 9, X: 52 x 3, face: {shape: 0..1}}]}"""
import json, os, re, subprocess

FIT = "body_fit.mjs"
SAY = "Hello, good to see you. Let me show you something new today."      # what the lips do in the movements that talk
JS = r"""
import { readFileSync } from 'node:fs'; import { gunzipSync } from 'node:zlib'; import { pathToFileURL } from 'node:url';
const [fit, how, ...a] = process.argv.slice(2), F = await import(pathToFileURL(fit).href), body = f => { let b = readFileSync(f); if (b[0] === 0x1f) b = gunzipSync(b); return F.prepare(F.readBody(b.buffer.slice(b.byteOffset, b.byteOffset + b.length))); };
if (how === 'check') { const out = {}; for (const f of a) { const B = body(f); out[B.id] = Object.fromEntries(Object.keys(F.MOVES).map(m => [m, F.check(B, m)])); } console.log(JSON.stringify(out)); }
else { const [f, name, fps, most] = a, B = body(f), m = F.MOVES[name], rounds = Math.max(1, Math.floor(most / m.s)), secs = Math.min(+most, m.s * rounds), n = Math.max(2, Math.round(secs * fps)), say = m.talk ? F.mouthTrack(process.env.SAY, secs) : null, r = v => Math.round(v * 1e5) / 1e5, frames = [];
  for (let i = 0; i < n; i++) { const t = i / fps, u = (t / m.s) % 1, P = F.poseOf(name, u), S = F.solve(B, P), w = F.faceAt(P, say ? F.mouthAt(say, t) : null, t < secs - .2 ? F.blinkAt(t, .37) : 0); frames.push({ R: S.R.map(x => x.map(r)), X: S.X.map(x => x.map(r)), face: Object.fromEntries(Object.entries(w).filter(([k, v]) => B.shape[k] && v > .004).map(([k, v]) => [k, r(Math.min(1.4, v))])) }); }
  console.log(JSON.stringify({ secs, round: m.s, still: Math.min(n - 1, Math.round(m.still * m.s * fps)), props: m.props ?? [], frames })); }
"""


def ident(name): a = re.sub(r"[^A-Za-z0-9 ]", "", name).split(); return a[0].lower() + "".join(x.capitalize() for x in a[1:])


def names(fit):
    """Read from the file, not run: a line in MOVES starts with the name in quotes. The movements of two people together are not among them."""
    s = open(fit, encoding="utf-8").read(); s = s[s.index("export const MOVES"):].split("\nexport ", 1)[0]; return {ident(n): n for n in re.findall(r"^  '([^']+)': \{ g: '", s, re.M)}


def _node(node, *a):
    r = subprocess.run([node, "--input-type=module", "-", *map(str, a)], input=JS, capture_output=True, text=True, timeout=600, env={**os.environ, "SAY": SAY})
    if r.returncode: raise SystemExit("The movement could not be worked out: " + (r.stderr.strip().splitlines() or ["?"])[-1][:200])
    return json.loads(r.stdout)


def rows(node, fit, body, name, fps=24, most=6): return _node(node, fit, "make", body, name, fps, most)


def broken(files, fit, node="node"):
    """{id in the app: {movement: what is wrong with it, nothing when it is good}} by the check of the movements' own file."""
    return _node(node, fit, "check", *files)
