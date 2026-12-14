// Call effects for 1:1 calls (features.callBackground1to1 / features.callBeauty, both OFF). Pure part, for node tests.
import { BEAUTY_LOOKS, type BeautyLook } from '../lib/beautyCore';
export type CallFx = 'none' | 'blur' | BeautyLook;
export type FxEnv = { web: boolean; segmentation: boolean; webgl: boolean; capture: boolean; native?: boolean };
/** What this phone or browser can offer, in the order shown. Phones: background blur only (plugins/withCallBlur: ML Kit / Vision). */
export function fxChoices(cfg: { blur: boolean; beauty: boolean }, env: FxEnv): { key: CallFx; name: string }[] {
  if (env.native) return cfg.blur ? [{ key: 'none', name: 'No effect' }, { key: 'blur', name: 'Blur my background' }] : [];
  if (!env.web || !env.capture) return [];
  const out: { key: CallFx; name: string }[] = [];
  if (cfg.blur && env.segmentation) out.push({ key: 'blur', name: 'Blur my background' });
  if (cfg.beauty && env.webgl) out.push(...BEAUTY_LOOKS);
  return out.length ? [{ key: 'none', name: 'No effect' }, ...out] : [];
}
/** The next choice when the one button is tapped. */
export function nextFx(cur: CallFx, choices: { key: CallFx }[]): CallFx {
  if (!choices.length) return 'none';
  const i = choices.findIndex(c => c.key === cur); return choices[(i + 1) % choices.length].key;
}
export const FX_FPS = 24;
