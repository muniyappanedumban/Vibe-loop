// Draws a photo once through a shader in an off-screen GL context on this phone and gives the new picture. The photo itself is not changed or sent.
// Shared by the beauty looks (beautyBake) and Photo Maker (photoLooks). In a browser a plain canvas does the same.
import { Platform } from 'react-native';
import { VERT, bakeSize } from './beautyCore';
import { madeFrom } from './mineMark';

const CANT = 'The look could not be drawn on this phone';
function prepare(gl: any, frag: string) {
  const sh = (type: number, src: string) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(CANT); return s; };
  const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, frag)); gl.linkProgram(prog); gl.useProgram(prog); return prog;
}
/** A second small picture for the shader (uniform sampler2D m): four numbers for each point, the top row first. */
export type Mask = { data: Uint8Array; w: number; h: number };
function draw(gl: any, prog: any, source: any, w: number, h: number, more: Record<string, number>, mask?: Mask) {
  if (mask) { const mt = gl.createTexture(); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, mt); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, mask.w, mask.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, mask.data); gl.uniform1i(gl.getUniformLocation(prog, 'm'), 1); }
  const tex = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
  gl.uniform1i(gl.getUniformLocation(prog, 't'), 0); gl.uniform2f(gl.getUniformLocation(prog, 'px'), 1 / w, 1 / h); for (const [k, v] of Object.entries(more)) gl.uniform1f(gl.getUniformLocation(prog, k), v);
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  gl.viewport(0, 0, w, h); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.flush();
}
async function inBrowser(uri: string, frag: string, size: (w: number, h: number) => { w: number; h: number }, more: Record<string, number>, mask?: Mask) {
  const img: any = new (globalThis as any).Image(); await new Promise((ok, no) => { img.onload = ok; img.onerror = () => no(new Error('This photo could not be opened')); img.src = uri; });
  const { w, h } = size(img.naturalWidth, img.naturalHeight); const cv: any = (globalThis as any).document.createElement('canvas'); cv.width = w; cv.height = h;
  const gl = cv.getContext('webgl', { preserveDrawingBuffer: true }); if (!gl) throw new Error(CANT);
  try { draw(gl, prepare(gl, frag), img, w, h, more, mask); return { uri: cv.toDataURL('image/jpeg', 0.92) as string, w, h }; } finally { gl.getExtension('WEBGL_lose_context')?.loseContext(); }
}
/** more: extra numbers the shader asks for (uniform float). most: the longest side of the new picture. */
export async function bakeFrag(uri: string, width: number, height: number, frag: string, more: Record<string, number> = {}, most?: number, mask?: Mask, /** the new picture's own size (a piece of the photo) */ out?: { w: number; h: number }): Promise<{ uri: string; w: number; h: number }> {
  const size = (a: number, b: number) => { if (out) return out; const s = bakeSize(a, b); const k = most ? Math.min(1, most / Math.max(s.w, s.h, 1)) : 1; return { w: Math.round(s.w * k), h: Math.round(s.h * k) }; };
  if (Platform.OS === 'web') { const r = await inBrowser(uri, frag, size, more, mask); madeFrom(r.uri, uri); return r; }
  const { w, h } = size(width, height); if (!w) throw new Error('This photo\'s size is unknown');
  const { GLView } = require('expo-gl'); const gl: any = await GLView.createContextAsync();
  try {
    const prog = prepare(gl, frag); const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    const out = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, out); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, out, 0);
    draw(gl, prog, { localUri: uri }, w, h, more, mask); gl.endFrameEXP?.();
    const snap = await GLView.takeSnapshotAsync(gl, { framebuffer: fb, rect: { x: 0, y: 0, width: w, height: h }, format: 'jpeg', compress: 0.92 });
    return { uri: madeFrom(snap.uri, uri), w, h };
  } finally { try { await GLView.destroyContextAsync(gl); } catch {} }
}

/** A picture painted off the screen (go returns false = stopped half-way: then null). Used by the small filter and lens pictures and the finished lens photo. */
export async function offScreen(w: number, h: number, go: (gl: any) => Promise<boolean> | boolean, compress = 0.92): Promise<{ uri: string; w: number; h: number } | null> {
  if (Platform.OS === 'web') { const cv: any = (globalThis as any).document.createElement('canvas'); cv.width = w; cv.height = h; const gl = cv.getContext('webgl', { preserveDrawingBuffer: true }); if (!gl) return null;
    try { return (await go(gl)) ? { uri: cv.toDataURL('image/jpeg', compress), w, h } : null; } finally { gl.getExtension('WEBGL_lose_context')?.loseContext(); } }
  const { GLView } = require('expo-gl'); const gl: any = await GLView.createContextAsync();
  try { const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); const out = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, out); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, out, 0); if (!(await go(gl))) return null; gl.endFrameEXP?.();
    const s = await GLView.takeSnapshotAsync(gl, { framebuffer: fb, rect: { x: 0, y: 0, width: w, height: h }, format: 'jpeg', compress }); return { uri: s.uri, w, h };
  } finally { try { await GLView.destroyContextAsync(gl); } catch {} }
}

export const PLAIN = 'precision highp float; varying vec2 uv; uniform sampler2D t; void main(){ gl_FragColor=vec4(texture2D(t,uv).rgb,1.0); }';
export type Pixels = { d: Uint8Array | Uint8ClampedArray; w: number; h: number };
/** GL gives the bottom row first; everything else here counts from the top. */
export function topFirst(d: Uint8Array, w: number, h: number): Uint8Array { const o = new Uint8Array(d.length), n = w * 4; for (let y = 0; y < h; y++) o.set(d.subarray((h - 1 - y) * n, (h - y) * n), y * n); return o; }
/** The colours of a small copy of the photo, read on this phone. */
export async function readPhoto(uri: string, width: number, height: number, most: number): Promise<Pixels> {
  const fit = (a: number, b: number) => { const k = Math.min(1, most / Math.max(a, b, 1)); return { w: Math.max(1, Math.round(a * k)), h: Math.max(1, Math.round(b * k)) }; };
  if (Platform.OS === 'web') {
    const img: any = new (globalThis as any).Image(); await new Promise((ok, no) => { img.onload = ok; img.onerror = () => no(new Error('This photo could not be opened')); img.src = uri; });
    const { w, h } = fit(img.naturalWidth, img.naturalHeight); const cv: any = (globalThis as any).document.createElement('canvas'); cv.width = w; cv.height = h; const x = cv.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, w, h); return { d: x.getImageData(0, 0, w, h).data, w, h };
  }
  if (!width || !height) throw new Error("This photo's size is unknown"); const { w, h } = fit(width, height);
  const { GLView } = require('expo-gl'); const gl: any = await GLView.createContextAsync();
  try {
    const prog = prepare(gl, PLAIN); const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    const out = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, out); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, out, 0);
    draw(gl, prog, { localUri: uri }, w, h, {}); const d = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, d); gl.endFrameEXP?.(); return { d: topFirst(d, w, h), w, h };
  } finally { try { await GLView.destroyContextAsync(gl); } catch {} }
}
