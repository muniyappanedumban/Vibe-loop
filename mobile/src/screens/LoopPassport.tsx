// LoopVib Passport (server loop_passport.py; loopPassport, OFF): profile, store, rides and parcels, in three designs. The Creator Passport and the Gaming Passport stay and are two more pages.
import { arrows } from '../lib/rtlRules';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import QRCode from 'react-native-qrcode-svg';
import { OffNote } from '../components/OffNote';
import { shareMessage } from '../components/ShareProfileCard';
import { Btn, Card, Chip, Header, LoadState, Row, Screen, Section, Segmented, ToggleRow, useToast } from '../components/UI';
import { call, online, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { inr, date, num } from '../lib/locale';
import { PaperFiles } from '../shop/PaperFiles';
import { appearanceMode, isDark } from '../theme/appearance';
import { S, T } from '../theme/tokens';

const K = 'app.screens.LoopPassport.';
type Page = 'profile' | 'store' | 'rides'; type Design = 'classic' | 'card' | 'bold'; type Look = 'light' | 'dark' | 'glass'; type Who = 'everyone' | 'friends' | 'me'; type Tones = [string, string, string, string, string];
export type Pass = { page: Page; title: string; name: string; sub: string; since: number; link: string | null; note: string; level: { name: string; next: string | null; left: number; percent: number }; facts: { key: string; name: string; value: number | string; money?: boolean }[];
  stamps: { key: string; name: string; at: number | null }[]; trips: { from: string; to: string; km: number; at: number; parcel: boolean }[]; design: Design; colours: Record<Design, Record<Look, Tones>>; who?: Record<Page, Who>; money?: boolean; showTrips?: boolean; stores?: { id: string; name: string }[] };
const day = (t: number) => date(new Date(t), { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });
export const lookNow = (): Look => (appearanceMode('social') === 'glass' ? 'glass' : isDark('social') ? 'dark' : 'light');

/** The passport itself. The colours come with it, so a saved copy looks the same. */
export function PassportFace({ d, design, look }: { d: Pass; design: Design; look: Look }) {
  const [bg, ink, soft, acc, two] = d.colours[design][look]; const s = (size: number, color = ink, bold = false) => ({ fontSize: size, lineHeight: Math.round(size * 1.35), color, fontWeight: (bold ? '800' : '400') as '800' | '400' }); const v = d.level; const card = design === 'card', classic = design === 'classic';
  const word = (k: string, n: string) => $t(K + 'f_' + k, n);
  return <LinearGradient colors={design === 'bold' || look === 'glass' ? [bg, two] : [bg, bg]} style={{ borderRadius: 28, padding: vsp(22), overflow: 'hidden', ...(classic ? { borderWidth: 2, borderColor: acc } : {}) }}>
    <View style={card ? { margin: -10, marginBottom: 12, padding: vsp(16), borderRadius: 22, backgroundColor: two } : { marginBottom: 14 }}><Text style={s(15, acc, true)}>{$t("app.screens.LoopPassport.loopvib", "LoopVib")}</Text><Text style={s(13, soft)}>{$t(K + 't_' + d.page, d.title)}</Text>
      <Text accessibilityRole="header" style={[s(design === 'bold' ? 32 : 26, ink, true), { marginTop: classic ? 20 : 10 }]}>{d.name}</Text><Text style={s(14, soft)}>{d.sub}</Text><Text style={s(13, soft)}>{$t(K + 'since', 'Since {d}').replace('{d}', day(d.since))}</Text></View>
    <Text style={s(20, acc, true)}>{$t(K + 'l_' + v.name, v.name)}</Text><View accessible accessibilityLabel={`${v.percent}%`} style={{ height: 8, borderRadius: 4, borderWidth: 1, borderColor: soft, overflow: 'hidden', marginVertical: 6 }}><View style={{ height: 8, width: `${Math.max(3, v.percent)}%`, backgroundColor: acc }} /></View>
    <Text style={s(12, soft)}>{v.next ? $t(K + 'more_to', '{n} more to {l}').replace('{n}', num(v.left, 3)).replace('{l}', $t(K + 'l_' + v.next, v.next)) : $t(K + 'top', 'The highest level')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginTop: 14, marginHorizontal: -5 }}>{d.facts.map(f => <View key={f.key} style={{ width: '50%', padding: vsp(5) }}><View style={card ? { backgroundColor: two, borderRadius: 14, padding: vsp(10) } : classic ? { borderTopWidth: 1, borderTopColor: acc, paddingTop: vsp(6) } : {}}><Text style={s(22, ink, true)}>{f.money ? inr(Number(f.value)) : typeof f.value === 'number' ? num(f.value, 3) : f.value}</Text><Text style={s(12, soft)}>{word(f.key, f.name)}</Text></View></View>)}</View>
    {d.stamps.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 12 }}>{d.stamps.map(x => <View key={x.key} style={{ borderWidth: 2, borderColor: acc, borderRadius: classic ? 40 : 12, paddingHorizontal: vsp(12), paddingVertical: vsp(8), alignItems: 'center' }}><Text style={s(13, ink, true)}>{$t(K + 's_' + x.key, x.name)}</Text>{x.at ? <Text style={s(11, soft)}>{day(x.at)}</Text> : null}</View>)}</View> : null}
    {d.link ? <View style={{ alignSelf: 'flex-end', backgroundColor: '#fff', padding: vsp(8), borderRadius: 10, marginTop: 14 }} accessible accessibilityLabel={$t('app.screens.Passport.qr', 'QR code of your profile link')}><QRCode value={d.link} size={92} color="#0E1838" backgroundColor="#fff" /></View> : null}
    <Text style={[s(11, soft), { marginTop: 12 }]}>{$t(K + 'note', 'Made by LoopVib from finished orders and trips. Not an identity document.')}</Text></LinearGradient>;
}

/** Mine, or a page somebody shows to me (route.params.id). */
export function LoopPassport({ route, navigation }: any) {
  const on = useSwitch('loopPassport'), creator = useSwitch('creatorPassport'), games = useSwitch('gamingPassport'), shop = useSwitch('shop'), lift = useSwitch('lift'), parcels = useSwitch('shopParcels'); const id: string | undefined = route?.params?.id; const account = useSession(x => x.activeId); const { toast, show } = useToast();
  const [page, setPage] = useState<Page>(route?.params?.page ?? 'profile'), [store, setStore] = useState<string>(route?.params?.storeId ?? ''), [d, setD] = useState<Pass | null>(null), [err, setErr] = useState<string | null>(null), [n, setN] = useState(0), [busy, setBusy] = useState(false), [look, setLook] = useState<Look>(lookNow()), [mineToo, setMineToo] = useState(false);
  useEffect(() => { setD(null); setErr(null); if (!on || !online()) return; let live = true; const q = `?page=${page}${store ? `&storeId=${encodeURIComponent(store)}` : ''}`;
    call<Pass>('GET', id ? `/users/${encodeURIComponent(id)}/loop-passport${q}` : `/me/loop-passport${q}`).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(e?.message ?? 'Try again'); }); return () => { live = false; }; }, [on, id, page, store, account, n]);
  const title = $t(K + 'title', 'LoopVib Passport'); if (!on || !online()) return <Screen><Header title={title} /><OffNote text={$t('app.screens.Passport.off', 'This isn’t available right now.')} of={['loopPassport']} /></Screen>;
  const put = async (b: object) => { if (busy || !d) return; setBusy(true); const was = d; try { const r = await call<any>('PUT', '/me/loop-passport', b); setD(x => (x ? { ...x, design: r.design, who: r.who, money: r.money, showTrips: r.showTrips } : x)); } catch (e: any) { setD(was); show(e.message, 'err'); } finally { setBusy(false); } };
  const pages: { key: Page; label: string }[] = [{ key: 'profile', label: $t(K + 'p_profile', 'Profile') }, ...(shop ? [{ key: 'store' as Page, label: $t(K + 'p_store', 'Store') }] : []), ...(lift || parcels ? [{ key: 'rides' as Page, label: $t(K + 'p_rides', 'Rides') }] : [])];
  return <Screen><Header title={title} />{!id && pages.length > 1 ? <Segmented value={page} onChange={setPage} options={pages} /> : null}
    {!id && page === 'store' && (d?.stores?.length ?? 0) > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.sm }}>{d!.stores!.map((x, i) => <Chip key={x.id} label={x.name} active={store ? store === x.id : i === 0} onPress={() => setStore(x.id)} />)}</View> : null}
    {!d ? page === 'store' && !id && err ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t(K + 'no_store', 'A store of yours shows here once it is open.')}</Text></Card> : <LoadState loading={!err} err={err} onRetry={() => setN(x => x + 1)} /> : <View style={{ gap: S.md, marginTop: S.md }}><PassportFace d={d} design={d.design} look={id ? lookNow() : look} />
      {d.trips.length ? <Card><Text style={T.h3}>{$t(K + 'trips', 'Trips')}</Text>{d.trips.map((x, i) => <Row key={i} icon={x.parcel ? 'layers' : 'pin'} title={arrows(`${x.from} → ${x.to}`)} sub={`${x.km} km, ${day(x.at)}`} />)}</Card> : null}
      {id ? null : <><Section title={$t(K + 'design', 'Design')}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{([['classic', 'Classic'], ['card', 'Card'], ['bold', 'Bold']] as [Design, string][]).map(([k, l]) => <Chip key={k} label={$t(K + 'd_' + k, l)} active={d.design === k} onPress={() => put({ design: k })} />)}</View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>{([['light', 'Light'], ['dark', 'Dark'], ['glass', 'Glass']] as [Look, string][]).map(([k, l]) => <Chip key={k} label={$t(K + 'k_' + k, l)} active={look === k} onPress={() => setLook(k)} />)}</View></Section>
        <Section title={$t(K + 'who', 'Who can see this page')}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{([['everyone', 'Everyone'], ['friends', 'Friends'], ['me', 'Only me']] as [Who, string][]).map(([k, l]) => <Chip key={k} label={$t(K + 'w_' + k, l)} active={d.who?.[page] === k} onPress={() => put({ who: { [page]: k } })} />)}</View></Section>
        <Section title={$t(K + 'share', 'Share or save')}>{d.link ? <Btn small icon="send" style={{ alignSelf: 'flex-start', marginBottom: S.sm }} title={$t('app.screens.Passport.share', 'Share profile link')} onPress={() => { Share.share({ message: shareMessage(d.name, d.link!) }).catch(() => {}); }} /> : null}
          <PaperFiles path={`/me/loop-passport/file?page=${page}&look=${look}${store ? `&storeId=${encodeURIComponent(store)}` : ''}${mineToo ? '&own=true' : ''}`} name={`loopvib-passport-${page}`} show={show} />
          <Card style={{ marginTop: S.sm }}><ToggleRow label={$t(K + 'mine', 'A full copy for me, with money and trips')} value={mineToo} onChange={setMineToo} />
            {page === 'rides' ? <ToggleRow label={$t(K + 'show_trips', 'Show my trips to others')} value={d.showTrips === true} onChange={v => { void put({ trips: v }); }} /> : <ToggleRow label={$t(K + 'show_money', 'Show money to others')} value={d.money === true} onChange={v => { void put({ money: v }); }} />}</Card></Section>
        {creator || games ? <Card style={{ paddingVertical: vsp(4) }}>{creator ? <Row icon="user" title={$t('app.screens.Passport.title', 'Creator Passport')} onPress={() => navigation.navigate('Passport')} /> : null}{games ? <Row icon="star" title={$t('app.screens.Competitions.passport', 'Gaming Passport')} onPress={() => navigation.navigate('GamePassport')} /> : null}</Card> : null}</>}</View>}
    {toast}</Screen>;
}
/** On a profile or a store's page: only when that person shows this page to me. */
export function LoopPassportRow({ id, page = 'profile', storeId, navigation }: { id: string; page?: Page; storeId?: string; navigation: any }) {
  const on = useSwitch('loopPassport'); const [d, setD] = useState<Pass | null>(null);
  useEffect(() => { setD(null); if (!on || !online() || !id) return; let live = true; call<Pass>('GET', `/users/${encodeURIComponent(id)}/loop-passport?page=${page}${storeId ? `&storeId=${encodeURIComponent(storeId)}` : ''}`).then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, [on, id, page, storeId]);
  return d ? <Row icon="star" title={$t(K + 't_' + page, d.title)} sub={$t(K + 'l_' + d.level.name, d.level.name)} onPress={() => navigation.navigate('LoopPassport', { id, page, storeId })} /> : null;
}
