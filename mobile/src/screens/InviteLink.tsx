// My invite link (features.inviteAttribution, OFF): one link to share, how many joined with it (a count, never who), a new link when the old
// one got around, and, in the first 7 days, who invited me. Server: invite_links.py.
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { SkeletonCard } from '../lib/motion';
import { Btn, Card, Field, Header, LoadError, Screen, Section, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';

type Mine = { code: string; link: string; joined: number; fewerThan5: boolean };
type Said = { said: boolean; canSay?: boolean };
export function InviteLink() {
  const { toast, show } = useToast(); const [m, setM] = useState<Mine | null>(null); const [said, setSaid] = useState<Said | null>(null);
  const [err, setErr] = useState<string | null>(null); const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState(false);
  const load = () => {
    if (!online()) return setErr($t('app.screens.InviteLink.sign_in', 'Sign in to see your invite link.')); setErr(null);
    Promise.all([call<Mine>('GET', '/me/invite'), call<Said>('GET', '/me/invited-by')]).then(([a, b]) => { setM(a); setSaid(b); }).catch(e => setErr(e.message));
  };
  useEffect(load, []);
  const run = (f: () => Promise<any>) => { if (busy) return; setBusy(true); f().catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const words = m ? $t('app.screens.InviteLink.message', 'Join me on LoopVib: {link} My invite code is {code}').replace('{link}', m.link).replace('{code}', m.code) : '';
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.InviteLink.title', 'Invite friends')} sub={$t('app.screens.InviteLink.sub', 'Your own link and code')} />
    {err ? <LoadError msg={err} onRetry={load} /> : !m ? <SkeletonCard media={false} /> : <>
      <Card>
        <Text selectable style={T.h3}>{m.code}</Text>
        <Text selectable style={[T.small, { marginTop: S.xs, marginBottom: S.md }]}>{m.link}</Text>
        <Btn title={$t('app.screens.InviteLink.share', 'Share my invite')} icon="send" onPress={() => { Share.share({ message: words }).catch(() => {}); }} />
        <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t('app.screens.InviteLink.copy', 'Copy link')} icon="link" onPress={() => Clipboard.setStringAsync(m.link).then(() => show($t('app.screens.InviteLink.copied', 'Link copied')))} />
      </Card>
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
    </>}
  </Screen>{toast}</View>;
}
