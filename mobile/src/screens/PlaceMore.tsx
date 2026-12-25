// Places group (backend places_next.py; switches placeHolidays, placeBusy, placeQA, placeAccess, placeMenu, placeOffers, placeBadges,
// placeTips, townPages, all OFF). Each part asks the server and hides itself when its switch is off (404). Only the business that claimed
// a place may change it; the server says so (403) and the edit part then hides.
import React, { useEffect, useState } from 'react';
import { Platform, Text, View } from 'react-native';
import { pickMedia } from '../lib/media';
import { useSession } from '../lib/api';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Field } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { call } from '../lib/api';
import { showIsoDate, toIsoDate } from '../lib/whenField';
import { t as $t, useSwitch } from '../lib/config';
import { inr } from '../lib/locale';

const K = 'app.places.more.'; const e = encodeURIComponent; const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm };
const rs = (p: number) => inr(p);
const get = <X,>(url: string, set: (x: X | null) => void) => call<X>('GET', url).then(set, () => set(null));

export function PlaceMore({ pid }: { pid: string }) {
  const p = `/places/${e(pid)}`;
  const [busy, setBusy] = useState<{ now: string; quietHour: number | null } | null>(null); const [hol, setHol] = useState<{ next: string[]; note: string; closedToday: boolean } | null>(null);
  const [acc, setAcc] = useState<{ parking: boolean; ramp: boolean; lift: boolean; toilet: boolean; note: string } | null | undefined>(undefined); const [menu, setMenu] = useState<{ items: { name: string; price: number }[] } | null>(null);
  const [qa, setQa] = useState<{ items: { id: string; q: string; a: string | null; by: string }[] } | null>(null); const [tips, setTips] = useState<{ items: { id: string; text: string; by: string }[] } | null>(null);
  const [badge, setBadge] = useState<{ claimed: boolean; gst: boolean; visited: boolean } | null>(null);
  const [ask, setAsk] = useState(''); const [tip, setTip] = useState(''); const [ans, setAns] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null); const [tapped, setTapped] = useState(false);
  const load = () => { get(`${p}/busy`, setBusy); get(`${p}/holidays`, setHol); call<any>('GET', `${p}/access`).then(setAcc, () => setAcc(undefined)); get(`${p}/menu`, setMenu); get(`${p}/questions`, setQa); get(`${p}/tips`, setTips); get(`${p}/badges`, setBadge); };
  useEffect(load, [pid]);
  const run = (x: Promise<any>) => x.then(() => { setMsg(null); load(); }, er => setMsg(er instanceof Error ? er.message : String(er)));
  const busyWord = busy ? ({ busy: $t(K + 'busy', 'Busy now'), quiet: $t(K + 'quiet', 'Quiet now'), usual: $t(K + 'usual', 'As usual now'), unknown: $t(K + 'unknown', 'Not enough taps yet') } as Record<string, string>)[busy.now] : '';
  return <View style={{ gap: S.sm, marginTop: S.sm }}>
    {badge ? <View style={wrap}>{badge.claimed ? <Chip label={$t(K + 'b_claimed', 'Claimed')} active /> : null}{badge.gst ? <Chip label={$t(K + 'b_gst', 'GST on file')} active /> : null}{badge.visited ? <Chip label={$t(K + 'b_visit', 'Visited by LoopVib')} active /> : null}</View> : null}
    {busy ? <View style={[wrap, { alignItems: 'center' }]}><Text style={T.body}>{busyWord}{busy.quietHour != null ? ` · ${$t(K + 'quiet_at', 'usually quiet around {h}:00').replace('{h}', String(busy.quietHour))}` : ''}</Text>
      {!tapped ? <Btn small kind="ghost" title={$t(K + 'here', 'I am here')} onPress={() => { setTapped(true); void run(call('POST', `${p}/here`)); }} /> : null}</View> : null}
    {hol && (hol.closedToday || hol.next.length) ? <Text style={T.small}>{hol.closedToday ? $t(K + 'closed_today', 'Closed today') + ' · ' : ''}{$t(K + 'closed_on', 'Closed on')}: {hol.next.map(d => showIsoDate(d)).join(', ')}{hol.note ? ` · ${hol.note}` : ''}</Text> : null}
    {acc ? <Text style={T.small}>{[acc.parking && $t(K + 'parking', 'Parking'), acc.ramp && $t(K + 'ramp', 'Ramp'), acc.lift && $t(K + 'lift', 'Lift'), acc.toilet && $t(K + 'toilet', 'Toilet')].filter(Boolean).join(' · ')}{acc.note ? ` · ${acc.note}` : ''}</Text> : null}
    {menu?.items.length ? <View><Text style={T.h3}>{$t(K + 'menu', 'Prices')}</Text>{menu.items.map((m, i) => <Text key={i} style={T.small}>{m.name} · {rs(m.price)}</Text>)}</View> : null}
    {qa ? <View style={{ gap: S.xs }}><Text style={T.h3}>{$t(K + 'qa', 'Questions')}</Text>
      {qa.items.map(q => <View key={q.id}><Text style={T.small}>@{q.by}: {q.q}</Text>{q.a ? <Text style={T.small}>{$t(K + 'answer', 'Answer')}: {q.a}</Text>
        : <FieldRow><View style={{ flex: 1 }}><Field placeholder={$t(K + 'answer_it', 'Answer (the business that claimed it)')} value={ans[q.id] ?? ''} onChangeText={v => setAns({ ...ans, [q.id]: v })} /></View>
          <Btn small kind="ghost" title={$t(K + 'send', 'Send')} disabled={(ans[q.id] ?? '').trim().length < 3} onPress={() => void run(call('POST', `${p}/questions/${e(q.id)}/answer`, { text: ans[q.id].trim() }))} /></FieldRow>}</View>)}
      <Field label={$t(K + 'ask', 'Ask about this place')} value={ask} onChangeText={setAsk} maxLength={300} />
      <Btn small kind="ghost" title={$t(K + 'send', 'Send')} disabled={ask.trim().length < 3} onPress={() => void run(call('POST', `${p}/questions`, { text: ask.trim() }).then(() => setAsk('')))} /></View> : null}
    {tips ? <View style={{ gap: S.xs }}><Text style={T.h3}>{$t(K + 'tips', 'Tips from people')}</Text>{tips.items.map(t => <Text key={t.id} style={T.small}>@{t.by}: {t.text}</Text>)}
      <Field label={$t(K + 'tip', 'Leave a short tip')} value={tip} onChangeText={setTip} maxLength={200} />
      <Btn small kind="ghost" title={$t(K + 'send', 'Send')} disabled={tip.trim().length < 3} onPress={() => void run(call('POST', `${p}/tips`, { text: tip.trim() }).then(() => setTip('')))} /></View> : null}
    {badge?.claimed ? <OwnerEdit pid={pid} done={load} /> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </View>;
}

/** For the business that claimed the place: holidays, access, prices, an offer. The server refuses anybody else (403); then this hides. */
function OwnerEdit({ pid, done }: { pid: string; done: () => void }) {
  const p = `/places/${e(pid)}`; const [open, setOpen] = useState(false); const [days, setDays] = useState(''); const [acc, setAcc] = useState({ parking: false, ramp: false, lift: false, toilet: false });
  const [menu, setMenu] = useState(''); const [offer, setOffer] = useState(''); const [od, setOd] = useState('7'); const [msg, setMsg] = useState<string | null>(null); const [no, setNo] = useState(false);
  if (no) return null;
  const run = (x: Promise<any>) => x.then(() => { setMsg($t(K + 'saved', 'Saved.')); done(); }, er => { if ((er as any)?.status === 403) setNo(true); else setMsg(er instanceof Error ? er.message : String(er)); });
  if (!open) return <Btn small kind="ghost" title={$t(K + 'edit', 'My place: holidays, access, prices, offer')} onPress={() => setOpen(true)} />;
  return <View style={{ gap: S.sm }}>
    <Field label={$t(K + 'days', 'Closed days, DD-MM-YYYY with commas')} value={days} onChangeText={setDays} />
    <Btn small kind="ghost" title={$t(K + 'save', 'Save')} onPress={() => run(call('PUT', `${p}/holidays`, { days: days.split(',').map(x => toIsoDate(x.trim())).filter(Boolean) }))} />
    <View style={wrap}>{(['parking', 'ramp', 'lift', 'toilet'] as const).map(k => <Chip key={k} label={$t(K + k, k)} active={acc[k]} onPress={() => setAcc({ ...acc, [k]: !acc[k] })} />)}</View>
    <Btn small kind="ghost" title={$t(K + 'save', 'Save')} onPress={() => run(call('PUT', `${p}/access`, acc))} />
    <Btn small kind="ghost" title={$t(K + 'read_board', 'Read a photo of the price board')} onPress={() => void readBoard(pid).then(x => { if (x.items.length) setMenu(x.items.map(i => `${i.name}, ${i.price / 100}`).join('\n')); setMsg(x.note); }, er => setMsg(er instanceof Error ? er.message : String(er)))} />
    <Field label={$t(K + 'menu_lines', 'Prices, one per line: name, rupees')} value={menu} onChangeText={setMenu} multiline />
    <Btn small kind="ghost" title={$t(K + 'save', 'Save')} onPress={() => run(call('PUT', `${p}/menu`, { items: menu.split('\n').map(l => l.split(',')).filter(x => x.length >= 2 && x[0].trim()).map(x => ({ name: x[0].trim(), price: Math.round(Number(x[x.length - 1]) * 100) || 0 })) }))} />
    <Field label={$t(K + 'offer', 'An offer (shown in the district)')} value={offer} onChangeText={setOffer} maxLength={140} />
    <View style={wrap}>{['1', '7', '14', '30'].map(d => <Chip key={d} label={$t(K + 'days_n', '{n} days').replace('{n}', d)} active={od === d} onPress={() => setOd(d)} />)}</View>
    <Btn small kind="ghost" title={$t(K + 'save', 'Save')} disabled={offer.trim().length < 3} onPress={() => run(call('PUT', `${p}/offer`, { text: offer.trim(), until: Date.now() + Number(od) * 86_400_000 }))} />
    {msg ? <Text style={T.small}>{msg}</Text> : null}
  </View>;
}

/** placeMenu: one photo of the board to the server's own free reader; the lines come back to check, nothing is saved yet. */
async function readBoard(pid: string): Promise<{ items: { name: string; price: number }[]; note: string }> {
  const f = await pickMedia('camera', 'images'); if (!f) return { items: [], note: '' };
  const { apiUrl, token } = useSession.getState(); const body = new FormData();
  if (Platform.OS === 'web') body.append('photo', await (await fetch(f.uri)).blob(), 'board.jpg'); else body.append('photo', { uri: f.uri, name: 'board.jpg', type: 'image/jpeg' } as any);
  const r = await fetch(`${apiUrl}/places/${e(pid)}/menu/read`, { method: 'POST', headers: { authorization: `Bearer ${token}` }, body });
  const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(typeof d?.detail === 'string' ? d.detail : $t(K + 'read_fail', 'The photo could not be read. Type the prices in.'));
  return d;
}

/** Above the list when a district is chosen: its places by kind and the offers there (townPages, placeOffers). */
export function TownStrip({ district }: { district: string }) {
  const [t, setT] = useState<{ places: number; claimed: number; byKind: Record<string, number> } | null>(null); const [o, setO] = useState<{ items: { place: string; name: string; text: string }[] } | null>(null);
  useEffect(() => { if (!district) return; get(`/town-pages/${e(district)}`, setT); get(`/places/offers?district=${e(district)}`, setO); }, [district]);
  if (!t && !o?.items.length) return null;
  return <View style={{ gap: S.xs, marginTop: S.sm }}>
    {t ? <Text style={T.small}>{$t(K + 'town', '{n} places, {c} claimed').replace('{n}', String(t.places)).replace('{c}', String(t.claimed))} · {Object.entries(t.byKind).slice(0, 6).map(([k, n]) => `${k} ${n}`).join(', ')}</Text> : null}
    {o?.items.length ? <View><Text style={T.h3}>{$t(K + 'offers', 'Offers here')}</Text>{o.items.map(x => <Text key={x.place} style={T.small}>{x.name}: {x.text}</Text>)}</View> : null}
  </View>;
}

/** Claim by a code to the phone number the map lists for the place (placeClaimSms, OFF). Without it the photo check by staff stays. */
export function ClaimSms({ pid, done }: { pid: string; done: () => void }) {
  const on = useSwitch('placeClaimSms'); const [sent, setSent] = useState<string | null>(null); const [code, setCode] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  if (!on) return null;
  const fail = (e: any) => setMsg(e?.message ?? $t('app.places.more.fail', 'Not done. Try again.'));
  return <View style={{ gap: S.sm, marginBottom: S.md }}>
    <Btn small kind="ghost" title={sent ? $t('app.places.more.sms_again', 'Send the code again') : $t('app.places.more.sms', "Get a code on the place's phone")} onPress={() => call<any>('POST', `/business-list/${encodeURIComponent(pid)}/sms-code`).then(x => { setSent(x.sentTo); setMsg(null); }, fail)} />
    {sent ? <><Text style={T.small}>{$t('app.places.more.sms_sent', 'Code sent to {n}').replace('{n}', sent)}</Text>
      <Field label={$t('app.places.more.sms_code', 'The 6-digit code')} value={code} onChangeText={v => setCode(v.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" />
      <Btn small title={$t('app.places.more.sms_check', 'Check')} disabled={code.length !== 6} onPress={() => call('POST', `/business-list/${encodeURIComponent(pid)}/sms-check`, { code }).then(done, fail)} /></> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </View>;
}
