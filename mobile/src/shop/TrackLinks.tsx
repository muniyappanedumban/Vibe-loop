// "Your share links" for one order (track_links.py, switch trackLinks OFF): make a link, copy it, send it on WhatsApp, show a QR, stop it, see how often it was opened.
import React, { useCallback, useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { Btn, Card, Chip, Field, LoadError } from '../components/UI';
import { call, useSession } from '../lib/api';
import { t as $t, useFeature } from '../lib/config';
import { S, T } from '../theme/tokens';
import { dateTime } from '../lib/locale';

type Link = { token: string; url: string; until: number; opens: number; password: boolean; live: boolean };
const K = 'app.shop.TrackLinks.';
export const fullLink = (url: string) => `${useSession.getState().apiUrl.replace(/\/+$/, '')}${url}`;
const HOURS = [2, 12, 24, 72];

export function TrackLinks({ ref_, show, ride }: { ref_: string; show: (m: string, k?: any) => void; ride?: boolean }) {
  const on = useFeature('trackLinks'); const base = ride ? `/lift/rides/${encodeURIComponent(ref_)}/links` : `/shop-jobs/of/${encodeURIComponent(ref_)}/links`;
  const [rows, setRows] = useState<Link[] | null>(null), [help, setHelp] = useState<string | null>(null), [hours, setHours] = useState(24), [pw, setPw] = useState(''), [qr, setQr] = useState<string | null>(null), [busy, setBusy] = useState(false), [no, setNo] = useState<string | null>(null);
  const load = useCallback(() => { setNo(null); call<{ links: Link[]; help: string | null }>('GET', base).then(v => { setRows(v.links); setHelp(v.help); }).catch(e => setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again."))); }, [base]);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (on && no && rows === null) return <LoadError msg={`${$t(K + 'title', 'Your share links')}: ${no}`} onRetry={load} style={{ marginBottom: S.sm }} />;      // a link may still be open: never an empty list instead
  if (!on || rows === null) return null;
  const act = async (f: () => Promise<any>) => { if (busy) return; setBusy(true); try { await f(); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const QRCode = qr ? require('react-native-qrcode-svg').default : null;
  return <Card style={{ marginBottom: S.sm }}>
    <Text style={T.h3}>{$t(K + 'title', 'Your share links')}</Text>
    {help ? <Text style={T.small}>{help}</Text> : <Text style={T.small}>{(ride ? $t(K + 'ride_note', 'Anyone with the link sees your ride and where it is while you ride. Never a phone number, number plate or address.') : $t(K + 'note', 'Anyone with the link sees where the order is. Never your phone number or address.'))}</Text>}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginVertical: S.sm }}>{HOURS.map(h => <Chip key={h} label={$t(K + 'hours', '{n} hours').replace('{n}', String(h))} active={hours === h} onPress={() => setHours(h)} />)}</View>
    <Field label={$t(K + 'pw', 'Password (optional, 4 or more)')} value={pw} onChangeText={setPw} secureTextEntry />
    <Btn small title={$t(K + 'make', 'Make a share link')} disabled={busy} onPress={() => act(async () => { const v = await call<Link>('POST', base, { hours, password: pw }); setPw(''); await Clipboard.setStringAsync(fullLink(v.url)); show($t(K + 'copied', 'Link copied')); })} />
    {rows.map(l => <View key={l.token} style={{ marginTop: S.sm }}>
      <Text style={T.body}>{l.live ? $t(K + 'live', 'Open until {t}').replace('{t}', dateTime(new Date(l.until), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' })) : $t(K + 'ended', 'Ended')}{l.password ? ' · ' + $t(K + 'locked', 'with password') : ''}</Text>
      <Text style={T.small}>{$t(K + 'opens', 'Opened {n} times').replace('{n}', String(l.opens))}</Text>
      {l.live ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: 4 }}>
        <Btn small kind="ghost" title={$t(K + 'copy', 'Copy')} onPress={() => Clipboard.setStringAsync(fullLink(l.url)).then(() => show($t(K + 'copied', 'Link copied')))} />
        <Btn small kind="ghost" title={$t(K + 'send', 'Send in a chat app')} onPress={() => Share.share({ message: (ride ? $t(K + 'ride_msg', 'Follow my ride here: ') : $t(K + 'msg', 'Follow my order here: ')) + fullLink(l.url) }).catch(() => show($t(K + 'no_app', 'That app is not on this phone'), 'err'))} />
        <Btn small kind="ghost" title={qr === l.url ? $t(K + 'hide_qr', 'Hide QR') : 'QR'} onPress={() => setQr(qr === l.url ? null : l.url)} />
        <Btn small kind="ghost" title={$t(K + 'stop', 'Stop')} disabled={busy} onPress={() => act(() => call('DELETE', `${base}/${l.token}`))} />
      </View> : null}
      {qr === l.url && QRCode ? <View style={{ alignSelf: 'center', backgroundColor: '#fff', padding: 10, borderRadius: 12, marginTop: S.sm }}><QRCode value={fullLink(l.url)} size={170} /></View> : null}
    </View>)}
  </Card>;
}
