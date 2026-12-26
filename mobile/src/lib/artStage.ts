// The photo filters (lib/photoArt) on one GL context: the photo is loaded once, each filter is one shader, and a part of the picture can be painted with one
// filter and the rest with the next (the swipe). Used by the live preview, the small pictures and the finished photo. Nothing leaves the phone.
import { Platform } from 'react-native';
import { VERT } from './beautyCore';
import { ARTS, Art, artFrag, artOf, artUniforms } from './photoArt';
import { Mask, bakeFrag, offScreen, readPhoto } from './glBake';

export type Pic = { uri: string; w: number; h: number };
/** How a filter was made: enough to open it again and change it. */
export type How = { id: string; amt: number; v: number; word: string; at: number; second?: Pic | null };
export type Box = { x: number; y: number; w: number; h: number };
const CANT = 'This filter could not be drawn on this phone';
/** What texImage2D takes: the file itself on a phone, a loaded picture in a browser. */
export async function openPic(uri: string): Promise<any> {
  if (Platform.OS !== 'web') return { localUri: uri };
  const img: any = new (globalThis as any).Image(); await new Promise((ok, no) => { img.onload = ok; img.onerror = () => no(new Error('This photo could not be opened')); img.src = uri; }); return img;
}
export class ArtStage {
  private progs = new Map<string, { p: any; at: Map<string, any> }>(); private second: any = null; private gl: any;
  constructor(gl: any, source: any) {
    this.gl = gl; const tex = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); this.soft();
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  }
  private soft() { const gl = this.gl; for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); }
  /** The other photo of Two worlds, or none. */
  two(m: Mask | null) { const gl = this.gl; if (!m) { this.second = null; return; } this.second = gl.createTexture(); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.second); this.soft();
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, m.w, m.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, m.data); gl.activeTexture(gl.TEXTURE0); }
  /** Made ready before it is needed, so the first swipe doesn't wait. */
  ready(id: string, word = '') {
    const key = id === 'arletters' ? `${id}:${word}` : id; const have = this.progs.get(key); if (have) return have; const gl = this.gl;
    const sh = (type: number, src: string) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(CANT); return s; };
    const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, artFrag(id, word))); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(CANT);
    if (key.includes(':')) for (const [k, o] of this.progs) if (k.startsWith('arletters:')) { gl.deleteProgram(o.p); this.progs.delete(k); }      // one word at a time
    const made = { p, at: new Map<string, any>() }; this.progs.set(key, made); return made;
  }
  /** box: where on the canvas. cut: only this part of it, from the left. */
  paint(x: Art, how: { amt: number; v: number; word?: string; at: number }, box: Box, cut?: { x: number; w: number }) {
    const gl = this.gl; const o = this.ready(x.id, how.word); gl.useProgram(o.p); const at = (n: string) => { if (!o.at.has(n)) o.at.set(n, gl.getUniformLocation(o.p, n)); return o.at.get(n); };
    gl.uniform1i(at('t'), 0); gl.uniform2f(at('px'), 1 / box.w, 1 / box.h); for (const [k, n] of Object.entries(artUniforms(x, how.amt, how.v, how.at, !!this.second))) gl.uniform1f(at(k), n);
    if (x.second && this.second) gl.uniform1i(at('m'), 1);
    const loc = gl.getAttribLocation(o.p, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0); gl.viewport(box.x, box.y, box.w, box.h);
    if (cut) { gl.enable(gl.SCISSOR_TEST); gl.scissor(Math.round(box.x + cut.x), box.y, Math.max(0, Math.round(cut.w)), box.h); } gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); if (cut) gl.disable(gl.SCISSOR_TEST);
  }
}
const pause = () => new Promise(r => setTimeout(r, 0));
/** Small pictures of your photo, each with one filter, side by side in one file. The page stays awake between two of them. */
export async function artTiles(pic: Pic, ids: string[], going: () => boolean = () => true): Promise<{ uri: string; cols: number; rows: number; w: number; h: number } | null> {
  const list = ids.map(artOf).filter((x): x is Art => !!x); if (!list.length || !pic.w || !pic.h) return null;
  const w = 132, h = Math.round(w * Math.min(1.9, Math.max(0.6, pic.h / pic.w))), cols = Math.min(6, list.length), rows = Math.ceil(list.length / cols), W = cols * w, H = rows * h; const src = await openPic(pic.uri);
  const all = async (gl: any) => { const st = new ArtStage(gl, src); for (let i = 0; i < list.length; i++) { if (!going()) return false; const x = list[i];
    st.paint(x, { amt: 1, v: x.own.v, at: 2.6 }, { x: (i % cols) * w, y: H - (Math.floor(i / cols) + 1) * h, w, h }); if (i % 3 === 2) await pause(); } gl.flush(); return true; };
  const r = await offScreen(W, H, all, 0.85); return r && { uri: r.uri, cols, rows, w, h };
}
export const secondOf = (p: Pic): Promise<Mask> => readPhoto(p.uri, p.w, p.h, 640).then(r => ({ data: r.d as Uint8Array, w: r.w, h: r.h }));

// What each finished photo was made from, so another filter always starts from your own photo and "Original" brings it back.
const made = new Map<string, { from: Pic; how: How }>();
export const madeOf = (uri?: string | null) => (uri ? made.get(uri) ?? null : null);
/** The finished photo, a new JPEG at full size. */
export async function makeArt(from: Pic, how: How): Promise<Pic> {
  const x = ARTS.find(a => a.id === how.id); if (!x) throw new Error('This filter does not exist'); const m = x.second && how.second ? await secondOf(how.second) : undefined;
  const r = await bakeFrag(from.uri, from.w, from.h, artFrag(x.id, how.word), artUniforms(x, how.amt, how.v, how.at, !!m), undefined, m);
  if (made.size > 60) made.delete(made.keys().next().value as string); made.set(r.uri, { from, how }); return r;
}
