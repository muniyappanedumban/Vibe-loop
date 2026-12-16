// Saving somebody's photo or video without the watermark: free, from the plan, or at a price shown first (server clean_saves.py; switch cleanSaves, OFF).
// Nothing is ever paid without a yes to the exact price. One unlock is for one file and stays.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T, C } from '../theme/tokens';
import { Btn } from './UI';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { rupeeText } from '../lib/applyFee';
import { askFrom, askLine, canPay, newIdem, type MakerStatus, type PriceAsk } from '../lib/maker';
import { cleanLine } from '../lib/cleanSave';

const K = 'app.components.CleanSave.';
export function CleanSave({ postId, item, offer, busy: other, onUnlocked }: { postId: string; item: number; offer: MakerStatus; busy: boolean; onUnlocked: () => Promise<void> | void }) {
  const [s, setS] = useState(offer), [busy, setBusy] = useState(false), [ask, setAsk] = useState<PriceAsk | null>(null), [err, setErr] = useState<string | null>(null); const idem = useRef(newIdem()), pack = useRef(newIdem());
  useEffect(() => { setAsk(null); setErr(null); idem.current = newIdem(); }, [postId, item]); useEffect(() => setS(offer), [offer]);
  const go = async (f: () => Promise<void>) => { if (busy || other) return; setBusy(true); setErr(null); try { await f(); } catch (e: any) { const p = askFrom(e?.status, e?.body); if (p) setAsk(p); else { if (e?.status === 409) { idem.current = newIdem(); pack.current = newIdem(); } setErr(e?.message ?? $t(K + 'failed', "That didn't work. Try again.")); } } finally { setBusy(false); } };
  const save = (payPaise?: number) => go(async () => { const r = await call<{ clean: MakerStatus | null }>('POST', `/posts/${encodeURIComponent(postId)}/clean-save`, { item, idem: idem.current, ...(payPaise ? { payPaise } : {}) }); if (r.clean) setS(r.clean); setAsk(null); await onUnlocked(); });
  const buy = () => go(async () => { setS(await call<MakerStatus>('POST', '/maker/pack', { tool: 'clean', payPaise: s.pack!.paise, idem: pack.current })); pack.current = newIdem(); setAsk(null); });
  const none = !s.unlimited && !s.freeLeft && !s.credits;
  return <View style={{ paddingHorizontal: S.md, paddingVertical: S.sm, gap: 6 }}>
    <Btn small kind="ghost" icon="download" style={{ alignSelf: 'flex-start' }} title={busy ? '…' : $t(K + 'save', 'Save without watermark')} disabled={busy || other} onPress={() => save()} />
    <Text style={T.small}>{cleanLine(s)}</Text>
    {ask ? <View accessibilityLiveRegion="polite"><Text style={T.body}>{askLine(ask)}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{canPay(ask) ? <Btn small icon="cash" title={`${$t(K + 'pay', 'Pay and save')} · ${rupeeText(ask.paise)}`} disabled={busy} onPress={() => save(ask.paise)} /> : null}<Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={() => setAsk(null)} /></View></View> : null}
    {none && s.pack ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={$t(K + 'pack', 'Buy {n} for {price}').replace('{n}', String(s.pack.n)).replace('{price}', rupeeText(s.pack.paise))} disabled={busy} onPress={buy} /> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
  </View>;
}
