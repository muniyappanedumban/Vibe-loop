// My invite link (features.inviteAttribution, OFF): one link to share, how many joined with it (a count, never who), a new link when the old
// one got around, and, in the first 7 days, who invited me. Server: invite_links.py.
import { FriendPoints } from '../shop/FriendPoints';
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { t as $t, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { SkeletonCard } from '../lib/motion';
import { Btn, Card, Field, Header, LoadError, Row, Screen, Section, Toggle, useToast } from '../components/UI';
import { C, S, T } from '../theme/tokens';

type Gift = { friends: number; need: number; days: number; got: boolean; show: boolean };
type Mine = { code: string; link: string; joined: number; fewerThan5: boolean; gift?: Gift };
type Said = { said: boolean; canSay?: boolean };
/** The thank-you for bringing friends who stay (features.inviteRewards, OFF): a ring around the profile photo, never money. A number, never who. */
function InviteGift({ g, busy, onShow }: { g: Gift; busy: boolean; onShow: (v: boolean) => void }) {
  const left = Math.max(0, g.need - g.friends), K = 'app.screens.InviteLink.';
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{g.got ? $t(K + 'gift_thanks', "Thank you for bringing friends") : $t(K + 'gift', "A thank-you for bringing friends")}</Text>
    {g.got ? <Row icon="user" title={$t(K + 'ring', "Ring around your photo")} sub={$t(K + 'ring_sub', "People see it on your profile")} right={<Toggle value={g.show} onChange={v => { if (!busy) onShow(v); }} label={$t(K + 'ring', "Ring around your photo")} />} />
      : <><Text style={[T.body, { marginTop: S.xs }]}>{(left === 1 ? $t(K + 'gift_one', "{n} joined, 1 more for the gift") : $t(K + 'gift_left', "{n} joined, {m} more for the gift")).replace('{n}', String(g.friends)).replace('{m}', String(left))}</Text>
        <View accessible accessibilityLabel={$t('app.screens.InviteLink.joined', 'Friends who joined')} accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: g.need, now: g.friends }} style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginVertical: S.sm, overflow: 'hidden' }}><View style={{ width: `${Math.round((g.friends / g.need) * 100)}%`, height: 8, backgroundColor: C.violet }} /></View>
        <Text style={T.small}>{$t(K + 'gift_sub', "The gift is a ring around your profile photo. It isn't money. A friend counts after using LoopVib on {d} days, counted once a day.").replace('{d}', String(g.days))}</Text></>}
  </Card>;
}
type Points = { points: number; spent: number; left: number; uses: { id: 'adCredit' | 'partyExtra'; cost: number }[] };
/** Points for friends who really joined (features.invitePoints, OFF). Never cash: a person asks for one ad credit or one Party extra, and staff give it by hand. */
function InvitePoints({ show }: { show: (m: string, kind?: 'err') => void }) {
  const on = useSwitch('invitePoints'); const [p, setP] = useState<Points | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; if (on) call<Points>('GET', '/me/invite/points').then(r => { if (live) setP(r); }).catch(() => { if (live) setP(null); }); return () => { live = false; }; }, [on]);
  if (!on || !p) return null;
  const what = { adCredit: $t('app.screens.InviteLink.points_ad', 'One ad credit'), partyExtra: $t('app.screens.InviteLink.points_party', 'One Party extra') };
  const use = (id: 'adCredit' | 'partyExtra') => { if (busy) return; setBusy(true); call<Points>('POST', '/me/invite/points/use', { what: id }).then(r => { setP(r); show($t('app.screens.InviteLink.points_asked', 'Asked. Our team gives it by hand.')); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t('app.screens.InviteLink.points', 'Invite points: {n}').replace('{n}', String(p.left))}</Text>
    <Text style={[T.small, { marginTop: S.xs }]}>{$t('app.screens.InviteLink.points_sub', 'You get points when a friend really joins and stays. They are not money.')}</Text>
    {p.uses.map(x => <Btn key={x.id} small kind="ghost" style={{ marginTop: S.sm }} disabled={busy || p.left < x.cost} title={$t('app.screens.InviteLink.points_use', '{what} for {n} points').replace('{what}', what[x.id]).replace('{n}', String(x.cost))} onPress={() => use(x.id)} />)}
  </Card>;
}
type Place = { district: string; name: string; state: string; joined: number };
/** Which districts bring the most people this month (features.districtInvites, OFF): districts only, never people; the server rounds every number down. */
function DistrictInvites() {
  const on = useSwitch('districtInvites'); const [b, setB] = useState<{ items: Place[]; mine: (Place & { rank: number }) | null } | null>(null); const [all, setAll] = useState(false);
  useEffect(() => { let live = true; if (on) call<{ items: Place[]; mine: (Place & { rank: number }) | null }>('GET', '/invites/districts').then(r => { if (live) setB(r); }).catch(() => { if (live) setB(null); }); return () => { live = false; }; }, [on]);
  if (!on || !b) return null;
  const line = (p: Place, n: number) => <Row key={p.district} icon="pin" title={`${n}. ${p.name}`} sub={$t('app.screens.InviteLink.district_n', 'At least {n} people joined this month').replace('{n}', String(p.joined))} />;
  return <Section title={$t('app.screens.InviteLink.districts', 'Districts that invite the most')}><Card>
    {b.items.length ? (all ? b.items : b.items.slice(0, 5)).map((p, i) => line(p, i + 1)) : <Text style={T.small}>{$t('app.screens.InviteLink.districts_none', 'Nothing to show yet this month.')}</Text>}
    {b.mine && !(all ? b.items : b.items.slice(0, 5)).some(p => p.district === b.mine!.district) ? line(b.mine, b.mine.rank) : null}
    {!all && b.items.length > 5 ? <Btn small kind="ghost" style={{ marginTop: S.sm }} title={$t('app.screens.InviteLink.districts_all', 'Show more')} onPress={() => setAll(true)} /> : null}
  </Card></Section>;
}
export function InviteLink() {
  const { toast, show } = useToast(); const [m, setM] = useState<Mine | null>(null); const [said, setSaid] = useState<Said | null>(null);
  const [err, setErr] = useState<string | null>(null); const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState(false);
  const load = () => {
    if (!online()) return setErr($t('app.screens.InviteLink.sign_in', 'Sign in to see your invite link.')); setErr(null);
    Promise.all([call<Mine>('GET', '/me/invite'), call<Said>('GET', '/me/invited-by')]).then(([a, b]) => { setM(a); setSaid(b); }).catch(e => setErr(e.message));
  };
  useEffect(load, []);
  const run = (f: () => Promise<any>) => { if (busy) return; setBusy(true); f().catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const PLAY = 'https://play.google.com/store/apps/details?id=app.vibeloop.mobile';      // owner 21 Dec: share LoopVib's Play page with every invite
  const words = m ? $t('app.screens.InviteLink.message_play', 'Join me on LoopVib: {link} My invite code is {code}. Get the app: {play}').replace('{link}', m.link).replace('{code}', m.code).replace('{play}', PLAY) : '';
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.InviteLink.title', 'Invite friends')} sub={$t('app.screens.InviteLink.sub', 'Your own link and code')} />
    {err ? <LoadError msg={err} onRetry={load} /> : !m ? <SkeletonCard media={false} /> : <>
      <Card>
        <Text selectable style={T.h3}>{m.code}</Text>
        <Text selectable style={[T.small, { marginTop: S.xs, marginBottom: S.md }]}>{m.link}</Text>
        <Btn title={$t('app.screens.InviteLink.share', 'Share my invite')} icon="send" onPress={() => { Share.share({ message: words }).catch(() => {}); }} />
        <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t('app.screens.InviteLink.copy', 'Copy link')} icon="link" onPress={() => Clipboard.setStringAsync(m.link).then(() => show($t('app.screens.InviteLink.copied', 'Link copied')))} />
      </Card>
      {m.gift ? <InviteGift g={m.gift} busy={busy} onShow={v => run(async () => { const r = await call<{ show: boolean }>('PUT', '/me/invite/frame', { show: v }); setM(x => (x?.gift ? { ...x, gift: { ...x.gift, show: r.show } } : x)); })} /> : null}
      <InvitePoints show={show} /><FriendPoints />
      <Card style={{ marginTop: S.md }}>
        <Text style={T.body}>{m.fewerThan5 ? $t('app.screens.InviteLink.few', 'Fewer than 5 people joined with your code.') : $t('app.screens.InviteLink.many', 'At least {n} people joined with your code.').replace('{n}', String(m.joined))}</Text>
        <Text style={[T.small, { marginTop: S.xs }]}>{$t('app.screens.InviteLink.private', 'Counted once a day. You never see who, to protect them.')}</Text>
        {!ask ? <Btn small kind="ghost" style={{ marginTop: S.md }} title={$t('app.screens.InviteLink.renew', 'Make a new code')} disabled={busy} onPress={() => setAsk(true)} />
          : <><Text style={[T.small, { marginTop: S.md }]} accessibilityLiveRegion="polite">{$t('app.screens.InviteLink.renew_sure', 'Your old code will stop working.')}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
              <Btn small title={$t('app.screens.InviteLink.renew', 'Make a new code')} disabled={busy} onPress={() => run(async () => { setM(await call<Mine>('POST', '/me/invite/new')); setAsk(false); })} />
              <Btn small kind="ghost" title={$t('app.screens.InviteLink.keep', 'Keep this one')} disabled={busy} onPress={() => setAsk(false)} /></View></>}
      </Card>
      {said?.said ? <Section title={$t('app.screens.InviteLink.who', 'Who invited you')}><Card>
        <Text style={T.body}>{$t('app.screens.InviteLink.told', 'You told us someone invited you. They see only a number, not your name.')}</Text>
        <Btn small kind="ghost" style={{ marginTop: S.md }} title={$t('app.screens.InviteLink.undo', 'Take it back')} disabled={busy} onPress={() => run(async () => { await call('DELETE', '/me/invited-by'); setSaid(await call<Said>('GET', '/me/invited-by')); })} />
      </Card></Section> : said?.canSay ? <Section title={$t('app.screens.InviteLink.who', 'Who invited you')}><Card>
        <Field label={$t('app.screens.InviteLink.their_code', 'Their invite code')} value={code} onChangeText={setCode} autoCapitalize="characters" maxLength={20} />
        <Btn small style={{ marginTop: S.md }} title={$t('app.screens.InviteLink.save', 'Save')} disabled={busy || code.trim().length < 4} onPress={() => run(async () => { await call('POST', '/me/invited-by', { code: code.trim() }); setSaid({ said: true }); setCode(''); })} />
      </Card></Section> : null}
      <DistrictInvites />
    </>}
  </Screen>{toast}</View>;
}
