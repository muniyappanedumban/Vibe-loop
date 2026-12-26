// A photo drawn live through one shader (lib/mirror and friends). numbers() is asked for each picture; while `moving`, about 30 a second.
import React, { useCallback, useEffect, useImperativeHandle, useMemo, useRef } from 'react';
import { PixelRatio, View } from 'react-native';
import { openPic } from '../lib/artStage';
import { VERT } from '../lib/beautyCore';
export type ShaderRef = { draw: () => void };
export const ShaderView = React.forwardRef<ShaderRef, { uri: string; frag: string; w: number; h: number; numbers: (dt: number) => Record<string, number>; moving: boolean; onError: () => void }>(function ShaderView({ uri, frag, w, h, numbers, moving, onError }, ref) {
  const GLView = useMemo(() => { try { return require('expo-gl').GLView; } catch { return null; } }, []); const st = useRef<{ gl: any; p: any; ask: typeof numbers }>({ gl: null, p: null, ask: numbers }).current; st.ask = numbers; const less = Math.min(1, 900 / (Math.max(w, h) * PixelRatio.get()));
  const draw = useCallback((dt = 0) => { const { gl, p } = st; if (!gl || !p) return; try { const W = gl.drawingBufferWidth, H = gl.drawingBufferHeight; gl.viewport(0, 0, W, H); gl.uniform2f(gl.getUniformLocation(p, 'px'), 1 / W, 1 / H); for (const [k, v] of Object.entries(st.ask(dt))) gl.uniform1f(gl.getUniformLocation(p, k), v); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.flush(); gl.endFrameEXP?.(); } catch { onError(); } }, [onError, st]);
  useImperativeHandle(ref, () => ({ draw: () => draw() }), [draw]); useEffect(() => { draw(); });
  useEffect(() => { if (!moving) return; let raf = 0, last = 0; const go = (at: number) => { raf = requestAnimationFrame(go); if (at - last < 32) return; const dt = last ? Math.min(0.1, (at - last) / 1000) : 0; last = at; draw(dt); }; raf = requestAnimationFrame(go); return () => cancelAnimationFrame(raf); }, [moving, draw]);
  const begin = async (gl: any) => { try { const src = await openPic(uri); const sh = (k: number, s: string) => { const x = gl.createShader(k); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error('shader'); return x; }; const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, frag)); gl.linkProgram(p); gl.useProgram(p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src); gl.uniform1i(gl.getUniformLocation(p, 't'), 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW); const loc = gl.getAttribLocation(p, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0); st.gl = gl; st.p = p; draw(); } catch { onError(); } };
  if (!GLView) return null;
  return <View pointerEvents="none" style={{ width: w, height: h, overflow: 'hidden' }}><GLView key={uri} onContextCreate={begin} style={{ width: w * less, height: h * less, transform: [{ translateX: (w - w * less) / 2 }, { translateY: (h - h * less) / 2 }, { scale: 1 / less }] }} /></View>;
});
