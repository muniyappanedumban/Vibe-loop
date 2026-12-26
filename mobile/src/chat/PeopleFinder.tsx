// One people box for every place in Hush and Glow that adds somebody (owner, 13 Dec): New chat, New group, add to a group, People.
// Name or @ID; a whole phone number too when the admin has contactMatch on. A number is looked up only on a tap (limited per day) and the answer
// never says whether it has an account. "@name" also asks for exactly that ID, for people who keep out of search. Nobody is made findable here
// without their own tap. Server: friends, /users/{me}/following, /search/v2, /users/lookup, /me/contacts/*.
import React, { useEffect, useRef, useState } from 'react';
import { Steps } from '../components/Steps';
import { Text, View } from 'react-native';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { useSectionOn } from '../lib/useSection';
import { S } from '../theme/tokens';
import { CAvatar, CBtn, CCard, CInput, CRow, ct } from './ui';
import { CC } from './theme';
import { numberIn, peopleRows, Person, wordOf } from './people';
import { chat, useChat } from './useChat';
import { PartEnd } from './PartEnd';

const K = 'app.chat.PeopleFinder.';
export function PeopleFinder({ navigation, onPick, right, known = true, hide, glow, note, children, after }: { /** people who are in already */ hide?: readonly string[]; navigation: any; onPick?: (p: Person) => void; /** a button or tick at the end of a row */ right?: (p: Person) => React.ReactNode;
  /** list friends and people I follow before anything is typed */ known?: boolean; glow?: boolean; /** under people I don't know */ note?: string; /** shown while the box is empty */ children?: React.ReactNode; /** the same, under the contacts card */ after?: React.ReactNode }) {
  const me = useSession(s => s.activeId); const friends = useChat(s => s.friends); const askOn = useSwitch('findRequest'); const codeOn = useSectionOn('QrJoin'); const inviteOn = useSwitch('inviteAttribution'); const numbersOn = useConfig(s => (s.cfg.features as any).contactMatch === true);
  const [q, setQ] = useState(''); const [following, setFollowing] = useState<Person[]>([]); const [found, setFound] = useState<Person[]>([]); const [said, setSaid] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [done, setDone] = useState(false); const [findable, setFindable] = useState<boolean | null>(null);
  const turn = useRef(0); const num = numberIn(q); const w = wordOf(q); const exact = q.trim().startsWith('@');
  useEffect(() => { if (!numbersOn || !online()) return; const mine = scope(); call<{ on: boolean }>('GET', '/me/contacts/findable').then(r => { if (same(mine)) setFindable(r.on); }).catch(() => {}); }, [numbersOn, me]);
  // what you typed goes to the server too: the first 30 people you follow are not all of them
  useEffect(() => {
    const n = ++turn.current; setSaid(null); setFound([]); setDone(false); if (!me || !online() || num) return; const mine = scope(); const now = () => n === turn.current && same(mine);
    const t = setTimeout(() => {
      const jobs: Promise<unknown>[] = [call<{ items: Person[] }>('GET', `/users/${encodeURIComponent(me)}/following?q=${encodeURIComponent(w)}`).then(r => { if (now()) setFollowing(r.items); }).catch(() => {})];
      if (w.length >= 2) {
        jobs.push(call<{ people?: Person[] }>('GET', `/search/v2?q=${encodeURIComponent(w)}&type=people&limit=10`).then(r => { if (now()) setFound(f => [...(r.people ?? []), ...f]); }).catch((e: any) => { if (now()) setSaid(e?.message ?? null); }));
        if (exact) jobs.push(chat.lookup('@' + w).then(p => { if (now()) setFound(f => [p, ...f]); }).catch(() => {}));
      }
      Promise.all(jobs).then(() => { if (now()) setDone(true); });
    }, w ? 300 : 0);
    return () => clearTimeout(t);
  }, [w, num, exact, me]);
  const lookUp = () => { if (!num || busy) return; const mine = scope(); const n = turn.current; setBusy(true); setSaid(null);
    call<{ items: Person[] }>('POST', '/me/contacts/match', { phones: [num] }).then(r => { if (!same(mine) || n !== turn.current) return; setFound(r.items); if (!r.items.length) setSaid($t(K + 'nobody_number', 'Nobody to show. People are found by number only if they allow it.')); })
      .catch((e: any) => { if (same(mine) && n === turn.current) setSaid(e?.message ?? null); }).finally(() => setBusy(false)); };
  const beFound = () => { if (busy) return; const mine = scope(); setBusy(true); setSaid(null); call<{ on: boolean }>('PUT', '/me/contacts/findable', { on: true }).then(r => { if (same(mine)) setFindable(r.on); }).catch((e: any) => { if (same(mine)) setSaid(e?.message ?? null); }).finally(() => setBusy(false)); };
  const list = peopleRows({ me, q: num ? '' : q, friends: num || (!known && !w) ? [] : friends, following: num || (!known && !w) ? [] : following, found, hide });
  const row = (p: Person) => <CRow key={p.id} title={p.name} sub={['@' + p.handle.replace(/^@/, ''), p.together ? (p.together === 1 ? $t(K + 'one_together', '1 friend together') : $t(K + 'n_together', '{n} friends together').replace('{n}', String(p.together))) : ''].filter(Boolean).join(', ')} onPress={onPick ? () => onPick(p) : undefined} right={right?.(p)} lead={<CAvatar name={p.name} h={p.hue ?? 180} size={40} uri={p.avatar} />} />;
  const hint = numbersOn ? $t(K + 'search_number', 'Name, @ID or phone number') : $t(K + 'search', 'Name or @ID');
  return (
    <View>
      <CInput value={q} onChangeText={setQ} autoCapitalize="none" autoCorrect={false} maxLength={40} placeholder={hint} accessibilityLabel={hint} />
      {!q ? children : null}
      {!q && numbersOn ? <CCard style={{ marginBottom: S.lg }}>
        <CRow icon="phone" title={$t(K + 'contacts', 'Find people from my contacts')} onPress={() => navigation.navigate('FindByNumber', glow ? { module: 'glow' } : undefined)} />
        {findable === false ? <><CBtn small kind="ghost" title={$t(K + 'be_found', 'Let people who have my number find me')} disabled={busy} onPress={beFound} />
          <Text style={[ct.small, { marginTop: S.xs }]}>{$t(K + 'be_found_note', 'Nobody sees your number. You can turn this off at any time in Find people by number.')}</Text></> : null}
      </CCard> : null}
      {!q && askOn ? <CCard style={{ marginBottom: S.lg }}>
        {codeOn ? <CRow icon="qr" title={$t(K + 'scan', 'Scan a code')} onPress={() => navigation.navigate('QrJoin')} /> : null}
        {inviteOn ? <CRow icon="share" title={$t(K + 'invite', 'Invite someone new')} sub={$t(K + 'invite_note', 'Nothing is sent by itself')} onPress={() => navigation.navigate('InviteLink')} /> : null}
        <CRow icon="shield" title={$t('app.screens.ProfileParts.find_me', 'Who can find me')} onPress={() => navigation.navigate('WhoFindsMe')} />
      </CCard> : null}
      {!q ? after : null}
      {num ? numbersOn ? <CBtn icon="search" title={$t(K + 'look_up', 'Look up this number')} disabled={busy} onPress={lookUp} /> : <Text style={ct.small}>{$t(K + 'numbers_off', 'Finding people by number is switched off. Use their name or @ID.')}</Text> : null}
      {said ? <Text accessibilityLiveRegion="polite" style={[ct.small, { marginVertical: S.md, color: CC.ink }]}>{said}</Text> : null}
      {list.known.length ? <CCard style={{ marginBottom: S.lg }}><Steps items={list.known} row={row} /></CCard> : null}
      {list.others.length ? <><Text accessibilityRole="header" style={[ct.h3, { marginBottom: S.sm }]}>{$t(K + 'others', 'Other people on LoopVib')}</Text><CCard style={{ marginBottom: S.md }}>{list.others.map(row)}</CCard>
        {note ? <Text style={[ct.small, { marginBottom: S.md }]}>{note}</Text> : null}</> : null}
      {done && !num && !said && !list.known.length && !list.others.length && (w.length >= 2 || (known && !w)) ? w ? <Text style={[ct.small, { textAlign: 'center', marginVertical: S.lg }]}>{$t(K + 'nobody', 'Nobody found. If you know their exact @ID, type it with the @.')}</Text>
        : <PartEnd part="friends" none={<Text style={[ct.small, { textAlign: 'center', marginVertical: S.lg }]}>{$t(K + 'empty', 'Search for a friend by name, or let them scan your code.')}</Text>} /> : null}
    </View>
  );
}
