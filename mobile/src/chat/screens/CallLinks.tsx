// EM-12-043 Hush call links (API backend/app/call_links.py, switch callLinks): make a time-limited link that lets
// someone call you without being friends first, and open one you were sent. Group-call links live in Group info (#353).
import React, { useEffect, useState } from 'react';
import { View, Text, Share } from 'react-native';
import { CC } from '../theme';
import { CScreen, CHeader, CCard, CBtn, CChip, CRow, useCToast } from '../ui';
import { call } from '../../lib/api';
import { useRefreshable } from '../../lib/refreshScope';

const off = (e: any) => (e?.status === 404 ? 'This isn’t switched on yet, or the link has expired.' : e?.message ?? 'Something went wrong');
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function CallLinks() {
  const [media, setMedia] = useState<'audio' | 'video'>('audio'); const [hours, setHours] = useState(24); const [uses, setUses] = useState(1);
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const fetchData = () => call<{ items: any[] }>('GET', '/calls/links').then(r => { setRows(r.items); setErr(null); });
  useRefreshable(() => fetchData().then(() => setErr(null)), rows != null);
  const load = () => fetchData().catch(e => setErr(off(e)));
  useEffect(() => { load(); }, []);
  const make = () => call<any>('POST', '/calls/links', { media, hours, uses }).then(r => { load(); Share.share({ message: `Call me on VibeLoop Hush: ${r.url}` }).catch(() => {}); }).catch(e => show(off(e), true));
  const revoke = (id: string) => call('DELETE', `/calls/links/${id}`).then(() => { show('Link turned off'); load(); }).catch(e => show(off(e), true));
  return (<View style={{ flex: 1, backgroundColor: CC.bg }}><CScreen>
    <CHeader title="Call links" sub="Let someone call you for a while, even if you aren't friends yet" />
    {err ? <CCard><Text style={{ color: CC.inkSoft }}>{err}</Text></CCard> : <>
      <CCard style={{ marginBottom: 10 }}>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
          <CChip label="Voice" active={media === 'audio'} onPress={() => setMedia('audio')} /><CChip label="Video" active={media === 'video'} onPress={() => setMedia('video')} />
        </View>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>{[1, 24, 168].map(h => <CChip key={h} label={h === 1 ? '1 hour' : h === 24 ? '1 day' : '1 week'} active={hours === h} onPress={() => setHours(h)} />)}</View>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>{[1, 5, 20].map(n => <CChip key={n} label={n === 1 ? 'One call' : `${n} calls`} active={uses === n} onPress={() => setUses(n)} />)}</View>
        <CBtn title="Create and share link" icon="share" onPress={make} />
        <Text style={{ color: CC.inkSoft, fontSize: 12, marginTop: 8 }}>Blocked people can't use it, and "Who can call me: nobody" still wins. Turn a link off any time.</Text>
      </CCard>
      {rows?.length ? <CCard>{rows.map(r => <CRow key={r.id} icon={r.media === 'video' ? 'video' : 'phone'} title={`…${r.endsWith} · ${r.used}/${r.uses} used`} sub={`Ends ${when(r.expiresAt)}`}
        right={<CBtn small kind="ghost" title="Turn off" onPress={() => revoke(r.id)} />} />)}</CCard> : rows ? <Text style={{ color: CC.inkSoft }}>No active links.</Text> : null}
    </>}
  </CScreen>{toast}</View>);
}

/** Opened from vibeloop://open/CallLinkOpen?t=<token>. Shows who you'd call; Call redeems the link then rings them. */
export function CallLinkOpen({ route, navigation }: any) {
  const t: string = route?.params?.t ?? ''; const [p, setP] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { call<any>('GET', `/calls/links/${encodeURIComponent(t)}/preview`).then(setP).catch(e => setErr(off(e))); }, [t]);
  const go = () => call<any>('POST', `/calls/links/${encodeURIComponent(t)}/redeem`).then(r => navigation.replace('Call', { peer: p.owner, media: r.media })).catch(e => setErr(off(e)));
  const pull = () => call<any>('GET', `/calls/links/${encodeURIComponent(t)}/preview`).then(r => { setP(r); setErr(null); });
  return (<View style={{ flex: 1, backgroundColor: CC.bg }}><CScreen onRefresh={pull}>
    <CHeader title="Call link" />
    {err ? <CCard><Text style={{ color: CC.inkSoft }}>{err}</Text></CCard> : p ? <CCard>
      <Text style={{ color: CC.ink, fontSize: 20, fontWeight: '800' }}>{p.owner.name}</Text>
      <Text style={{ color: CC.inkSoft, marginBottom: 12 }}>{p.owner.handle} · {p.media === 'video' ? 'Video call' : 'Voice call'} · link ends {when(p.expiresAt)}</Text>
      <CBtn title={p.media === 'video' ? 'Start video call' : 'Start voice call'} icon={p.media === 'video' ? 'video' : 'phone'} onPress={go} />
    </CCard> : null}
  </CScreen></View>);
}
