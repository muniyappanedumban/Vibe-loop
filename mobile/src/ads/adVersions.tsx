// The versions of one ad on its page (owner's ads text, 26 Dec): each with its status and when it is shown (features.adsVersionDates, OFF), and
// "Change" and "Make a copy" as on the Ads Manager website (features.adsSamePages, OFF). For a festival: one picture from Friday to Sunday, the usual
// one before and after; the ad itself goes on. Only WHEN changes with the dates, so an approved version stays approved.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Field } from '../components/UI';
import { Card } from '../components/CompactCard';
import { moduleCall } from '../lib/api';
import { dateTime } from '../lib/locale';
import { t as $t, useSwitch } from '../lib/config';
import type { Part } from '../lib/adEnquiry';
import { datesProblem, formatName, istText, readIst } from './adWords';
import { SayTag } from './adExtras';
import { AdGamePick } from './adGame';

const call = moduleCall('ads'); const K = 'app.ads.versions.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
export const MOST_VERSIONS = 10;      // the server's own limit for one campaign
type Camp = { id: string; status: string; startAt: number; endAt: number };
const when = (ms: number) => dateTime(ms, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const no = (e: any) => e?.message || $t(K + 'net', 'That didn’t go through. Check your connection and try again.');
const shown = (p: Part) => (p.showFrom && p.showUntil ? $t(K + 'both', 'Shown from {a} until {b}') : p.showFrom ? $t(K + 'from', 'Shown from {a}') : p.showUntil ? $t(K + 'until', 'Shown until {b}') : $t(K + 'always', 'Shown as long as the ad runs'))
  .replace('{a}', p.showFrom ? when(p.showFrom) : '').replace('{b}', p.showUntil ? when(p.showUntil) : '');

function Dates({ p, c, done }: { p: Part; c: Camp; done: () => void }) {
  const [f, setF] = useState({ from: istText(p.showFrom), until: istText(p.showUntil) }), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  const d = { from: readIst(f.from), until: readIst(f.until, true) }, bad = datesProblem(d, c);
  const save = async (b: { from: number | null; until: number | null }) => { if (busy) return; setBusy(true); setErr(null); try { await call('PUT', `/business/creatives/${encodeURIComponent(p.id)}/dates`, b); done(); } catch (e) { setErr(no(e)); } finally { setBusy(false); } };
  return <View style={{ marginTop: S.sm }}>
    <Field label={$t(K + 'first', 'First day (empty: from the start of the ad)')} placeholder="25-12-2026" value={f.from} onChangeText={from => setF({ ...f, from })} maxLength={16} autoCapitalize="none" />
    <Field label={$t(K + 'last', 'Last day (empty: until the end of the ad)')} placeholder="27-12-2026" value={f.until} onChangeText={until => setF({ ...f, until })} maxLength={16} autoCapitalize="none" />
    <Text accessibilityLiveRegion="polite" style={[T.small, bad ? { color: C.danger } : null]}>{bad ?? $t(K + 'ist', 'India time. You can add a time: 25-12-2026 18:30')}</Text>
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 4 }]}>{err}</Text> : null}
    <View style={wrap}><Btn small title={busy ? $t(K + 'saving', 'Saving…') : $t(K + 'save', 'Save the dates')} disabled={busy || !!bad || (d.from == null && d.until == null)} onPress={() => save(d)} />
      {p.showFrom || p.showUntil ? <Btn small kind="ghost" title={$t(K + 'away', 'Take the dates away')} disabled={busy} onPress={() => save({ from: null, until: null })} /> : null}</View>
  </View>;
}

/** `dates`: this account may choose them (GET /ads/allowed). `gap`: when no version could be shown. `fix`: the form that changes one, null when the page shows it already. */
export function AdVersions({ c, parts, gap, dates, fix, onDone }: { c: Camp; parts: Part[]; gap?: { from: number; until: number } | null; dates: boolean; fix: (p: Part, close: () => void) => React.ReactNode; onDone: () => void }) {
  const same = useSwitch('adsSamePages'), game = useSwitch('playableAd'); const [at, setAt] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  const over = ['cancelled', 'completed', 'archived'].includes(c.status), mayDate = dates && !over, mayChange = same && !over;
  if (!parts.length || !(mayDate || mayChange || (game && !over) || parts.some(p => p.showFrom || p.showUntil))) return null;
  const close = () => { setAt(''); onDone(); };
  const copy = async (p: Part) => { if (busy) return; setBusy(true); setErr(null); try { const r = await call<{ gameLeftOut?: boolean }>('POST', `/business/creatives/${encodeURIComponent(p.id)}/copy`, { campaignId: c.id }); if (r?.gameLeftOut) setErr($t(K + 'no_game', 'The small game could not come along. The ad is copied without it.')); onDone(); } catch (e) { setErr(no(e)); } finally { setBusy(false); } };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t(K + 'title', 'Versions of this ad')}</Text>
    {mayDate ? <Text style={[T.small, { marginTop: 2 }]}>{$t(K + 'sub', 'For a festival, show one picture from Friday to Sunday and the usual one before and after. The ad goes on.')}</Text> : null}
    {gap && !over ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.warn, marginTop: S.sm }]}>{$t(K + 'gap', 'From {a} until {b} no version is shown, so the ad rests then.').replace('{a}', when(gap.from)).replace('{b}', when(gap.until))}</Text> : null}
    {parts.map(p => { const form = at === `${p.id}:change` ? fix(p, close) : null; return <View key={p.id} style={{ marginTop: S.md, paddingTop: S.md, borderTopWidth: 1, borderTopColor: C.line }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Text style={[T.body, { flex: 1 }]} numberOfLines={2}>{p.title || formatName(p.format)}</Text><SayTag c={p} /></View>
      <Text style={[T.small, { marginTop: 2 }]}>{`${formatName(p.format)}. ${shown(p)}`}</Text>
      {at === `${p.id}:dates` && mayDate ? <Dates p={p} c={c} done={close} /> : form}
      {game && !over ? <AdGamePick id={p.id} status={p.status} done={onDone} /> : null}
      {mayDate || mayChange ? <View style={wrap}>
        {mayDate ? <Btn small kind="ghost" icon="calendar" title={at === `${p.id}:dates` ? $t(K + 'close', 'Close') : $t(K + 'choose', 'Choose the days')} onPress={() => setAt(at === `${p.id}:dates` ? '' : `${p.id}:dates`)} /> : null}
        {mayChange && fix(p, close) ? <Btn small kind="ghost" icon="text" title={form ? $t(K + 'close', 'Close') : $t(K + 'change', 'Change')} onPress={() => setAt(form ? '' : `${p.id}:change`)} /> : null}
        {mayChange && parts.length < MOST_VERSIONS ? <Btn small kind="ghost" icon="copy" title={$t(K + 'copy', 'Make a copy')} disabled={busy} onPress={() => copy(p)} /> : null}
      </View> : null}
    </View>; })}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{err}</Text> : null}
  </Card>;
}
