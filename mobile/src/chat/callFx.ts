// Web 1:1 calls: change the camera frames in this browser before they are sent (nothing extra goes to the server).
// blur = @livekit/track-processors BackgroundBlur (person segmentation); beauty looks = the same shaders as photos (beautyCore).
import { FRAG, VERT, type BeautyLook } from '../lib/beautyCore';
import { FX_FPS, TINT_FRAG, type CallFx, type CallTint, type FxEnv } from './callFxCore';

export async function fxEnv(): Promise<FxEnv> {
  const g: any = globalThis; const web = typeof g.document !== 'undefined';
  if (!web) { let native = false; try { native = typeof require('react-native').NativeModules?.WebRTCModule?.mediaStreamTrackSetVideoEffects === 'function'; } catch {} return { web: false, segmentation: false, webgl: false, capture: false, native }; }
  const c = g.document.createElement('canvas');
  let segmentation = false; try { segmentation = !!(await import('@livekit/track-processors')).supportsBackgroundProcessors?.(); } catch {}
  return { web, segmentation, webgl: !!c.getContext?.('webgl'), capture: typeof c.captureStream === 'function' };
}

type Running = { track: MediaStreamTrack; stop: () => void };
async function blurTrack(cam: MediaStreamTrack): Promise<Running> {
  const LK: any = await import('livekit-client'); const P: any = await import('@livekit/track-processors');
  const lt = new LK.LocalVideoTrack(cam, undefined, true); await lt.setProcessor(P.BackgroundBlur(12));
  const out: MediaStreamTrack = lt.processor?.processedTrack; if (!out) throw new Error("This browser can't blur the background");
  return { track: out, stop: () => { lt.stopProcessor?.().catch?.(() => {}); } };
}
function beautyTrack(cam: MediaStreamTrack, look: BeautyLook | CallTint): Running {
  const g: any = globalThis; const v = g.document.createElement('video'); v.muted = true; v.playsInline = true; v.srcObject = new g.MediaStream([cam]); v.play?.().catch?.(() => {});
  const s = cam.getSettings?.() ?? {}; const w = s.width || 640, h = s.height || 480;
  const cv = g.document.createElement('canvas'); cv.width = w; cv.height = h; const gl = cv.getContext('webgl');
  if (!gl) throw new Error("This browser can't use camera looks");
  const sh = (k: number, src: string) => { const x = gl.createShader(k)!; gl.shaderSource(x, src); gl.compileShader(x); return x; };
  const prog = gl.createProgram()!; gl.attachShader(prog, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, (FRAG as Record<string, string>)[look] ?? TINT_FRAG[look as CallTint])); gl.linkProgram(prog); gl.useProgram(prog);
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
  for (const [k, val] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, val);
  gl.uniform1i(gl.getUniformLocation(prog, 't'), 0); gl.uniform2f(gl.getUniformLocation(prog, 'px'), 1 / w, 1 / h); gl.viewport(0, 0, w, h);
  let on = true; const timer = setInterval(() => { if (!on || v.readyState < 2) return; gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, v); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); }, 1000 / FX_FPS);
  const out: MediaStreamTrack = cv.captureStream(FX_FPS).getVideoTracks()[0];
  return { track: out, stop: () => { on = false; clearInterval(timer); out.stop(); v.srcObject = null; } };
}

/** Swaps what the call sends (and the self view) for the changed frames; 'none' puts the camera back. Returns the stream to show. */
export function callFx(pc: any, cam: MediaStreamTrack, base: MediaStream) {
  let run: Running | null = null;
  const send = async (t: MediaStreamTrack) => { const s = pc.getSenders?.().find((x: any) => x.track?.kind === 'video'); await s?.replaceTrack?.(t); };
  if (typeof (cam as any)._setVideoEffects === 'function' && typeof (globalThis as any).document === 'undefined') return {   // phone: the camera's own frames are changed natively ("vlBlur")
    async set(fx: CallFx): Promise<MediaStream> { (cam as any)._setVideoEffects(fx === 'blur' ? ['vlBlur'] : []); return base; },
    stop() { try { (cam as any)._setVideoEffects([]); } catch {} },
  };
  return {
    async set(fx: CallFx): Promise<MediaStream> {
      const next = fx === 'none' ? null : fx === 'blur' ? await blurTrack(cam) : beautyTrack(cam, fx);
      await send(next ? next.track : cam); run?.stop(); run = next;
      const g: any = globalThis; return next ? new g.MediaStream([next.track, ...base.getAudioTracks()]) : base;
    },
    stop() { run?.stop(); run = null; },
  };
}
