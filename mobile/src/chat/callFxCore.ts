// Call effects for 1:1 calls (features.callBackground1to1 / features.callBeauty, both OFF). Pure part, for node tests.
import { BEAUTY_LOOKS, type BeautyLook } from '../lib/beautyCore';
export type CallTint = 'bright' | 'warm' | 'mono';
export type CallFx = 'none' | 'blur' | BeautyLook | CallTint;
/** Colour filters for the camera in a call (features.callFilters, OFF): Bright, Warm, Mono. Same pipeline as the beauty looks. */
export const CALL_TINTS: { key: CallTint; name: string }[] = [{ key: 'bright', name: 'Bright' }, { key: 'warm', name: 'Warm' }, { key: 'mono', name: 'Mono' }];
const TH = 'precision highp float; varying vec2 uv; uniform sampler2D t; uniform vec2 px;';
export const TINT_FRAG: Record<CallTint, string> = {
  bright: `${TH} void main(){ vec3 c=texture2D(t,uv).rgb; gl_FragColor=vec4(clamp(c*1.12+vec3(0.04),0.0,1.0),1.0); }`,
  warm: `${TH} void main(){ vec3 c=texture2D(t,uv).rgb; gl_FragColor=vec4(clamp(c*vec3(1.08,1.0,0.88),0.0,1.0),1.0); }`,
  mono: `${TH} void main(){ vec3 c=texture2D(t,uv).rgb; float y=dot(c,vec3(0.299,0.587,0.114)); gl_FragColor=vec4(vec3(y),1.0); }`,
};
export type FxEnv = { web: boolean; segmentation: boolean; webgl: boolean; capture: boolean; native?: boolean };
/** What this phone or browser can offer, in the order shown. Phones: background blur only (plugins/withCallBlur: ML Kit / Vision). */
export function fxChoices(cfg: { blur: boolean; beauty: boolean; filters?: boolean }, env: FxEnv): { key: CallFx; name: string }[] {
  if (env.native) return cfg.blur ? [{ key: 'none', name: 'No effect' }, { key: 'blur', name: 'Blur my background' }] : [];
  if (!env.web || !env.capture) return [];
  const out: { key: CallFx; name: string }[] = [];
  if (cfg.blur && env.segmentation) out.push({ key: 'blur', name: 'Blur my background' });
  if (cfg.beauty && env.webgl) out.push(...BEAUTY_LOOKS);
  if (cfg.filters && env.webgl) out.push(...CALL_TINTS);
  return out.length ? [{ key: 'none', name: 'No effect' }, ...out] : [];
}
/** The next choice when the one button is tapped. */
export function nextFx(cur: CallFx, choices: { key: CallFx }[]): CallFx {
  if (!choices.length) return 'none';
  const i = choices.findIndex(c => c.key === cur); return choices[(i + 1) % choices.length].key;
}
export const FX_FPS = 24;
