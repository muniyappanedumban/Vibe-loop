// The four drawn pictures of one's own avatar for films, stickers and stories (features.avatarUse, OFF): asked once, made on this phone, kept by our server for this person alone.
// The 3D head draws them (engines/FaceBox); a phone that can't show it gives the flat drawing with the same four faces.
import React, { useEffect, useRef, useState } from 'react';
import { PixelRatio, Platform, Text, View } from 'react-native';
import { same, scope } from '../lib/accountScope';
import { call } from '../lib/api';
import { FILE, cleanRecipe, levelOf, type Offer } from '../lib/myAvatar';
import type { Face } from '../lib/moods';
import { t as $t } from '../lib/config';
import { isLowEnd } from '../lib/deviceClass';
import { POSES, type MineToo, type Pose } from '../lib/people';
import { svgFile } from '../lib/svgFile';
import { uploadMedia } from '../lib/uploads';
import { peopleChanged } from '../lib/usePeople';
import { FaceBox, type FaceBoxRef } from '../engines/FaceBox';
import type { FaceSays } from '../engines/faceRules';
import { wrap } from '../ideas/kit';
import { MeFace } from './engines/MeFace';
import { Btn, Card } from './UI';
import { C, S, T } from '../theme/tokens';
const K = 'app.components.AvatarShots.', SIZE = 900, DOTS = Platform.OS === 'ios' ? SIZE / PixelRatio.get() : SIZE;      // an iPhone draws two or three dots for one: the file has to stay 900 wide
const FACES: Record<Pose, Face> = { plain: { smile: 0.25 }, talk: { open: 0.7, smile: 0.1 }, blink: { blink: 1, smile: 0.25 }, laugh: { open: 0.35, smile: 1, brow: 0.5 } };
const rest = (ms: number) => new Promise(q => setTimeout(q, ms));
async function asFile(d: string, p: Pose): Promise<string> { if (Platform.OS === 'web') return d; const F: any = await import('expo-file-system/legacy'), uri = `${F.cacheDirectory}${FILE}-${p}-${Date.now()}.png`; await F.writeAsStringAsync(uri, d.slice(d.indexOf(',') + 1), { encoding: 'base64' }); return uri; }

export function AvatarShots({ mine, wear, onDone }: { mine: MineToo; wear: string; onDone?: () => void }) {
  const [go, setGo] = useState(false), [step, setStep] = useState(0), [no, setNo] = useState(''), [o, setO] = useState<Offer | null>(null), [face, setFace] = useState<Face>(FACES.plain), [solid, setSolid] = useState(!isLowEnd());
  const box = useRef<FaceBoxRef>(null), svg = useRef<any>(null), live = useRef(true), wait = useRef<((m: FaceSays | null) => void) | null>(null), up = useRef<FaceSays | null>(null); useEffect(() => { live.current = true; return () => { live.current = false; wait.current?.(null); }; }, []);
  const hear = (m: FaceSays | null) => { if (m?.t === 'ready') up.current = m; if (!m || m.t === 'ready' || m.t === 'shot' || m.t === 'no') { const f = wait.current; wait.current = null; f?.(m); } };
  const next = (secs: number) => new Promise<FaceSays | null>(ok => { const t = setTimeout(() => { wait.current = null; ok(null); }, secs * 1000); wait.current = m => { clearTimeout(t); ok(m); }; });
  const make = async () => {
    if (go) return; setGo(true); setNo(''); setStep(0); const who = scope(), on = () => live.current && same(who), made: string[] = [], sent: string[] = []; let done = false;
    try {
      const x = await call<Offer>('GET', '/me/avatar'); if (!on()) return; if (!x.mine) throw new Error($t(K + 'none', 'Make your avatar first.')); if (x.mine.made === 'photo' && !x.agreed) throw new Error($t(K + 'agree', 'First agree again on the page of your avatar that your photos may be looked at on your phone.')); setO(x); await rest(60);
      const r = cleanRecipe(x.mine.recipe), c = x.clothes.find(i => i.id === wear), tell = (m: any) => box.current?.tell(m); let head = solid;
      if (head) { const s = up.current ?? await next(12); head = s?.t === 'ready' && s.gl; if (head) { tell({ t: 'look', r, wear: c ? { main: c.main, trim: c.trim, neck: c.neck, ...(c.drape ? { drape: c.drape } : {}) } : null, level: levelOf(x.levels, x.mine.level) }); tell({ t: 'run', how: 'still' }); } }
      if (head) for (const p of POSES) { tell({ t: 'do', e: FACES[p] }); await rest(150); const a = next(12); tell({ t: 'shot', w: SIZE }); const m = await a; if (!on()) return; if (m?.t !== 'shot') { head = false; made.length = 0; break; } made.push(await asFile(m.d, p)); setStep(made.length); }
      if (!head) { setSolid(false); setStep(0); for (const p of POSES) { setFace(FACES[p]); await rest(120); if (!on()) return; made.push((await svgFile(svg.current, DOTS, DOTS, FILE)).uri); setStep(made.length); } }      // all four from one hand: never two of each kind
      const files = {} as Record<Pose, string>; for (const [i, p] of POSES.entries()) { files[p] = (await uploadMedia(made[i], 'image/png', `${FILE}.png`)).url.split('?')[0]; sent.push(files[p]); if (!on()) return; setStep(5 + i); }
      await call('PUT', '/me/avatar/pictures', { wear, files, was: x.mine.at, ok: true }); done = true; if (!on()) return; peopleChanged(); onDone?.();
    } catch (e: any) { if (on()) setNo(e?.message || $t(K + 'fail', 'Not done. Try again.')); } finally { if (sent.length && !done && same(who)) call('POST', '/me/avatar/pictures/loose', { files: sent }).catch(() => {}); if (live.current) { setGo(false); } if (Platform.OS !== 'web') import('expo-file-system/legacy').then((F: any) => made.forEach(u => F.deleteAsync(u, { idempotent: true }).catch(() => {}))).catch(() => {}); }
  };
  const c = o?.clothes.find(i => i.id === wear) ?? null;
  return <Card style={{ gap: S.sm }}>
    <Text style={T.body}>{mine.allowed ? (mine.stale ? $t(K + 'again', 'Your avatar has changed. Its 4 pictures have to be drawn again.') : $t(K + 'clothes', 'For these clothes 4 new pictures of your avatar are drawn.')) : $t(K + 'ask', 'To use your avatar in films and stickers, our server keeps 4 drawn pictures of it. Only you can use them. They go through the same safety check as every upload. Your photo is never sent. You can take them away again at any time.')}</Text>
    {go ? <Text accessibilityLiveRegion="polite" style={T.small}>{(step < 5 ? $t(K + 'draws', 'Drawing {n} of 4') : $t(K + 'sends', 'Keeping {n} of 4')).replace('{n}', String(Math.min(4, step < 5 ? step + 1 : step - 4)))}</Text> : <View style={wrap}><Btn small icon="check" title={mine.allowed ? $t(K + 'draw', 'Draw them') : $t(K + 'yes', 'Yes, draw and keep them')} onPress={() => void make()} /></View>}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{no}</Text> : null}
    {go && o ? <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', opacity: 0.02, width: 2, height: 2, overflow: 'hidden' }}>{solid ? <FaceBox ref={box} onSay={hear} onGone={() => hear(null)} label="" style={{ width: 2, height: 2 }} /> : null}
      {o.mine ? <MeFace ref={svg} r={cleanRecipe(o.mine.recipe)} size={300} face={face} clothes={c} /> : null}</View> : null}
  </Card>;
}
