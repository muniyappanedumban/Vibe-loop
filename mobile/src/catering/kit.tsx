// Food, Catering & Events: the pieces the eight screens share (server calls, money lines, a provider's card, stars).
import React, { useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { C, S, T, vsp } from '../theme/tokens';
import { Avatar, Btn, Chip, Tag, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime, inr } from '../lib/locale';
import { mediaUri } from '../lib/mediaUri';
import { bold, failed } from '../screens/shop/bits';
import { ASPECTS, aspectWord, kindWord, linesFor, lineWord, stars, toWord, typeWord, type Card as PCard, type Licence, type Line as PLine, type Need, type Price, type Setup, type SetupWrap, type Start, type View as BView } from './rules';

export const K = 'app.catering.';
const e = encodeURIComponent;
export const api = {
  start: () => call<Start>('GET', '/catering/start'),
  providers: (path: string) => call<{ rows: PCard[] }>('GET', path),
  provider: (sid: string) => call<any>('GET', `/catering/providers/${e(sid)}`),
  days: (sid: string, month: string) => call<{ days: { day: string; free: boolean; why?: string }[]; earliest: string | null }>('GET', `/catering/providers/${e(sid)}/days?month=${e(month)}`),
  price: (sid: string, need: Need) => call<Price>('POST', `/catering/providers/${e(sid)}/price`, need),
  /** key: one random word per wizard, so a repeated tap never books twice; total: the price the customer saw, which the server checks. */
  book: (sid: string, need: Need, quote: boolean, note: string, key: string, total: number) => call<BView>('POST', `/catering/providers/${e(sid)}/book`, { ...need, quote, note, key, total }),
  bookings: (side: 'mine' | 'store', storeId?: string, past?: boolean, skip = 0) => call<{ rows: BView[] }>('GET', `/catering/bookings?side=${side}${storeId ? `&storeId=${e(storeId)}` : ''}${past ? '&past=1' : ''}${skip ? `&skip=${skip}` : ''}`),
  booking: (bid: string) => call<BView>('GET', `/catering/bookings/${e(bid)}`),
  step: (bid: string, step: string, body: Record<string, unknown>) => call<BView>('POST', `/catering/bookings/${e(bid)}/${e(step)}`, body),
  compare: (ids: string[]) => call<{ rows: import('./rules').Compare[] }>('GET', `/catering/compare?ids=${e(ids.join(','))}`),
  saved: () => call<{ ids: string[] }>('GET', '/catering/saved'),
  save: (ids: string[]) => call<{ ids: string[] }>('PUT', '/catering/saved', { ids }),
  papers: (bid: string) => call<{ kind: string; no: string; at: number; v: number }[]>('GET', `/catering/bookings/${e(bid)}/papers`),
  paperPath: (bid: string, kind: string) => `/catering/bookings/${e(bid)}/papers/${e(kind)}.pdf`,
  setup: (sid: string) => call<SetupWrap>('GET', `/catering/stores/${e(sid)}`),
  saveSetup: (sid: string, s: Setup) => call<{ setup: Setup }>('PUT', `/catering/stores/${e(sid)}`, s),
  licences: (sid: string) => call<{ licences: Licence[]; notice: { text: string } | null }>('GET', `/catering/licences/${e(sid)}`),
  desk: (sid: string) => call<import('./rules').Desk>('GET', `/catering/stores/${e(sid)}/desk`),
};

/** The main switch and the parts: shop + shopBookings + catering, as the server checks them. */
export const useCateringOn = () => { const shop = useSwitch('shop'), books = useSwitch('shopBookings'), on = useSwitch('catering'); return shop && books && on; };
export const useParts = () => ({ quotes: useSwitch('cateringQuotes'), staff: useSwitch('cateringStaff'), travel: useSwitch('cateringTravel'), fees: useSwitch('cateringFees'), plans: useSwitch('cateringPlans'), pdfs: useSwitch('cateringPdfs') });

export function useRun() {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  return { toast, show, busy, run };
}

export const Line = ({ a, b, sub, strong }: { a: string; b: string; sub?: string; strong?: boolean }) => <View style={{ paddingVertical: vsp(4) }}>
  <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md }}><Text style={[T.body, { flex: 1 }, strong && bold()]}>{a}</Text><Text style={[T.body, strong && bold()]}>{b}</Text></View>
  {sub ? <Text style={T.tiny}>{sub}</Text> : null}</View>;
/** A rating as the star icon and the number (no glyph as an icon). */
export const Stars = ({ n, after, big }: { n: number; after?: string; big?: boolean }) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: 3 }}><Icon name="star" size={big ? 16 : 12} /><Text style={big ? [T.body, bold()] : T.small}>{n.toFixed(1)}{after ?? ''}</Text></View>;
export const Head = ({ children }: { children: string }) => <Text style={[T.h3, { marginTop: S.lg, marginBottom: S.sm }]} accessibilityRole="header">{children}</Text>;
export const when = (ms: number | null | undefined) => (ms ? dateTime(ms) : '—');

/** Every line of a price as the server sent it, with who pays whom. The customer's total goes to the provider; the fees go to LoopVib. */
export function Money({ p, lines, side, total, fees }: { p?: Price | null; lines?: PLine[]; side: 'customer' | 'provider'; total?: number; fees?: number }) {
  const ls = linesFor(lines ?? p?.lines ?? [], side); const tot = total ?? p?.total ?? 0; const fee = fees ?? p?.fees ?? 0;
  return <View>{ls.map((l, i) => <Line key={l.key + i} a={lineWord(l.key, $t)} b={inr(l.amount)} sub={[l.basis, toWord(l, $t)].filter(Boolean).join(' · ')} />)}
    <View style={{ height: 1, backgroundColor: C.line, marginVertical: 4 }} />
    <Line strong a={side === 'customer' ? $t(K + 'total_provider', 'You pay the provider') : $t(K + 'total_you', 'The customer pays you')} b={inr(tot)} />
    {fee ? <Line a={side === 'customer' ? $t(K + 'fees_loopvib', 'You pay LoopVib') : $t(K + 'fees_store', 'You pay LoopVib')} b={inr(fee)} /> : null}
    {p?.estimated ? <Tag label={$t(K + 'estimated', 'Estimated')} color={C.ink} bg={C.violetSoft} /> : null}
    {p?.explain?.length ? <View style={{ marginTop: S.sm }}>{p.explain.map((x, i) => <Text key={i} style={T.small}>· {x}</Text>)}</View> : null}
    <Text style={[T.small, { marginTop: 4 }]}>{side === 'customer' ? $t(K + 'direct', 'Food, staff, travel and equipment you pay the provider directly, as with a home helper. Only LoopVib’s own fee goes to LoopVib.') : $t(K + 'direct_you', 'The customer pays you directly. Only LoopVib’s fee and commission go to LoopVib.')}</Text>
  </View>;
}

export function ProviderCard({ p, onPress, right }: { p: PCard; onPress?: () => void; right?: React.ReactNode }) {
  const about = [p.km != null ? $t(K + 'km', '{n} km away').replace('{n}', String(p.km)) : '', typeWord(p.type, $t), kindWord(p.kind, $t), p.cuisines.slice(0, 3).join(', ')].filter(Boolean).join(' · ');
  const line2 = [p.guests ? $t(K + 'guests_range', '{a}–{b} guests').replace('{a}', String(p.guests.least)).replace('{b}', String(p.guests.most)) : '', p.perGuestFrom != null ? $t(K + 'from_per_guest', 'from {p} a guest').replace('{p}', inr(p.perGuestFrom)) : '', p.minValue != null ? $t(K + 'min_value', 'min {p}').replace('{p}', inr(p.minValue)) : ''].filter(Boolean).join(' · ');
  return <Card style={{ marginTop: S.md }} onPress={onPress}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}>
    <Avatar name={p.name} uri={p.logo ? mediaUri(p.logo) : null} size={56} />
    <View style={{ flex: 1, minWidth: 0 }}><Text style={bold()} numberOfLines={1}>{p.name}</Text><Text style={T.small}>{about}</Text>{line2 ? <Text style={T.small}>{line2}</Text> : null}
      <View style={{ flexDirection: 'row', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>{p.stars != null ? <Stars n={p.stars} /> : null}<Text style={T.small}>{$t(K + 'done_n', '{n} events done').replace('{n}', String(p.done))}</Text>{p.free === false ? <Tag label={$t(K + 'busy_day', 'Busy that day')} color={C.ink} bg={C.violetSoft} /> : null}</View></View>
    {right}</View></Card>;
}

/** Licence badges ("FSSAI · checked") and the admin's footer line, as the server sends them: only what the admin shows and only when checked. */
export function LicenceBadges({ licences, notice, footer }: { licences?: Licence[] | null; notice?: { text: string } | null; footer?: boolean }) {
  const ls = (licences ?? []).filter(l => l.verified);
  if (footer) return notice?.text ? <Text style={[T.tiny, { marginTop: S.lg, textAlign: 'center' }]} accessibilityRole="text">{notice.text}</Text> : null;
  if (!ls.length) return null;
  return <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginTop: S.sm }} accessibilityLabel={$t(K + 'licences_checked', 'Licences checked by LoopVib')}>{ls.map(l => <Tag key={l.paper} label={`${l.name} · ${$t(K + 'checked', 'checked')}`} color={C.ink} bg={C.violetSoft} />)}</View>;
}
/** The same badges and footer for a restaurant or food store page (GET /catering/licences/{sid}); nothing when the switch is off or the server has nothing. */
export function StoreLicences({ id, footer }: { id: string; footer?: boolean }) {
  const on = useSwitch('catering'); const [d, setD] = useState<{ licences: Licence[]; notice: { text: string } | null } | null>(null);
  useEffect(() => { let live = true; setD(null); if (on && id) api.licences(id).then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, [on, id]);
  return d ? <LicenceBadges licences={d.licences} notice={d.notice} footer={footer} /> : null;
}

/** The provider's own website and its LoopVib Site, when it has them. */
export function WebsiteButtons({ p }: { p: { site?: string | null; loopvibSite?: string | null } }) {
  if (!p.site && !p.loopvibSite) return null;
  return <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap', marginTop: S.sm }}>
    {p.site ? <Btn small kind="ghost" icon="globe" title={$t(K + 'website', 'Website')} onPress={() => Linking.openURL(p.site!).catch(() => {})} /> : null}
    {p.loopvibSite ? <Btn small kind="ghost" icon="link" title={$t(K + 'loopvib_site', 'LoopVib Site')} onPress={() => Linking.openURL(p.loopvibSite!).catch(() => {})} /> : null}</View>;
}

/** One to five, by tapping; one row for each aspect of a review. */
export function StarsPick({ value, onChange }: { value: Record<string, number>; onChange: (v: Record<string, number>) => void }) {
  return <View>{ASPECTS.map(a => <View key={a} style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: vsp(4) }}><Text style={T.body}>{aspectWord(a, $t)}</Text>
    <View style={{ flexDirection: 'row', gap: 4 }}>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={String(n)} icon="star" says={$t(K + 'stars_n', '{n} of 5').replace('{n}', String(n))} active={n <= (value[a] ?? 0)} onPress={() => onChange({ ...value, [a]: stars(n) })} />)}</View></View>)}</View>;
}
