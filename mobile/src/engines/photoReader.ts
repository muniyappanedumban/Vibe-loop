// Reads many photos one after another in a small size, on this phone (Make space, features.spaceSaver). One drawing place for all of them, and each photo is let go before the next one comes.
import { Platform } from 'react-native';
import { readPhoto, topFirst, type Pixels } from '../lib/glBake';

/** A photo of more points than this is left out: opening it could take all the memory of a small phone. */
export const MOST_POINTS = 17_000_000;
export type Reader = { read: (uri: string, w: number, h: number) => Promise<Pixels | null>; close: () => Promise<void> };
const V = 'attribute vec2 p; varying vec2 uv; void main(){ uv=vec2(p.x*.5+.5,.5-p.y*.5); gl_Position=vec4(p,0.,1.); }', F = 'precision highp float; varying vec2 uv; uniform sampler2D t; void main(){ gl_FragColor=vec4(texture2D(t,uv).rgb,1.0); }';
export async function photoReader(most: number): Promise<Reader> {
  if (Platform.OS === 'web') return { read: (u, w, h) => readPhoto(u, w, h, most).catch(() => null), close: async () => {} };
  const { GLView } = require('expo-gl'); const gl: any = await GLView.createContextAsync(), part = (type: number, src: string) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const prog = gl.createProgram(); gl.attachShader(prog, part(gl.VERTEX_SHADER, V)); gl.attachShader(prog, part(gl.FRAGMENT_SHADER, F)); gl.linkProgram(prog); gl.useProgram(prog); const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW); const at = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0); gl.uniform1i(gl.getUniformLocation(prog, 't'), 0);
  const fb = gl.createFramebuffer(), side = Math.min(8192, Number(gl.getParameter(gl.MAX_TEXTURE_SIZE)) || 4096); const texture = () => { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return t; };
  return { close: async () => { try { await GLView.destroyContextAsync(gl); } catch { /* gone */ } },
    async read(uri, w0, h0) {
      if (!w0 || !h0 || Math.max(w0, h0) > side || w0 * h0 > MOST_POINTS) return null; const k = Math.min(1, most / Math.max(w0, h0)), w = Math.max(1, Math.round(w0 * k)), h = Math.max(1, Math.round(h0 * k)); while (gl.getError()) { /* an old fault is not this photo's */ }
      const out = texture(); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, out, 0); const src = texture();
      try { gl.activeTexture(gl.TEXTURE0); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, { localUri: uri }); gl.viewport(0, 0, w, h); gl.clearColor(1, 0, 1, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); const d = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, d); gl.endFrameEXP?.(); return gl.getError() ? null : { d: topFirst(d, w, h), w, h }; }
      catch { return null; } finally { gl.deleteTexture(src); gl.deleteTexture(out); await new Promise(r => setTimeout(r, 0)); }
    } };
}
