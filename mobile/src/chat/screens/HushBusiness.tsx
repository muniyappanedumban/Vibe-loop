// Hush Business (R169 5.1; server: backend/app/hush_business.py, features.hushBusiness OFF): a business's private side. Only the settings the
// server acts on today are shown (its "status" says which); the others wait there, so no switch here is only a label.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CInput, CNotReady, CRow, CToggleRow, useCToast, ct } from '../ui';
import { S } from '../../theme/tokens';
import { call } from '../../lib/api';
import { confirm } from '../../lib/dialog';
import { t as $t, useConfig } from '../../lib/config';
import { useChat } from '../useChat';
import { PartEnd } from '../PartEnd';
import { useShown } from '../vault';
import { useInboxOn } from './BizInbox';

type Card = { name: string | null; category: string | null; about: string | null; hours: string | null; settings: Record<string, string | number>; status: Record<string, 'active' | 'later'> };
const FIELDS = ['name', 'category', 'about', 'hours'] as const; const MAX = { name: 80, category: 40, about: 500, hours: 120 };
const LABEL = () => ({ name: $t('app.chat.HushBusiness.name', 'Business name'), category: $t('app.chat.HushBusiness.category', 'What you do'), about: $t('app.chat.HushBusiness.about', 'About'), hours: $t('app.chat.HushBusiness.hours', 'Opening hours') });
/** The settings with two values: [setting, the value when on, the value when off, words]. Consent is always required, so it is a line, not a switch. */
export const SWITCHES = () => [
  ['identity', 'on', 'off', $t('app.chat.HushBusiness.identity', 'Show my business card to customers I chat with')],
  ['privateProfile', 'customers', 'nobody', $t('app.chat.HushBusiness.private_profile', 'Customers may open my card')],
  ['privateOffers', 'consented', 'off', $t('app.chat.HushBusiness.offers_on', 'Private offers to customers who said yes')],
  ['privateGroups', 'on', 'off', $t('app.chat.HushBusiness.groups_on', 'Private business groups (Professional Circles)')],
] as [string, string, string, string][];

export function HushBusiness({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).hushBusiness === true); const inbox = useInboxOn(); const { toast, show } = useCToast(); const convs = useChat(s => s.convs); const shown = useShown();
  const [c, setC] = useState<Card | null>(null); const [no, setNo] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [offer, setOffer] = useState(''); const [circle, setCircle] = useState(''); const [who, setWho] = useState<string[]>([]);
  const load = () => { setNo(null); call<Card>('GET', '/me/hush-business').then(setC).catch(e => setNo(e?.message ?? $t('app.chat.HushBusiness.failed', 'Could not load'))); };
  useEffect(() => { if (on) load(); }, [on]);
  const title = $t('app.chat.HushBusiness.title', 'Hush Business');
  if (!on) return <CScreen><CHeader title={title} /><CNotReady what={$t('app.chat.HushBusiness.off', 'Hush Business is switched off')} why={$t('app.chat.HushBusiness.off_why', "LoopVib hasn't turned this on yet.")} /></CScreen>;
  if (!c) return <CScreen><CHeader title={title} /><Text style={ct.small}>{no ?? $t('app.chat.HushBusiness.loading', 'Loading…')}</Text>{no ? <CBtn small kind="ghost" title={$t('app.chat.HushBusiness.retry', 'Try again')} onPress={load} /> : null}</CScreen>;
  const run = async (fn: () => Promise<string>) => { if (busy) return; setBusy(true); try { show(await fn()); } catch (e: any) { show(e?.message ?? $t('app.chat.HushBusiness.not_saved', 'Not saved'), true); } finally { setBusy(false); } };
  const put = (body: object) => run(async () => { setC(await call<Card>('PUT', '/me/hush-business', body)); return $t('app.chat.HushBusiness.saved', 'Saved'); });
  const set = (k: string, v: string) => put({ settings: { [k]: v } }); const L = LABEL();
  const people = convs.filter(x => shown(x.id) && !x.group && !x.request && !x.locked && x.members[0]).map(x => x.members[0]);   // locked and vault-hidden chats aren't named here
  const send = async () => { if (!(await confirm({ title: $t('app.chat.HushBusiness.send_title', 'Send this offer?'), message: $t('app.chat.HushBusiness.send_body', 'It goes to every customer who said yes to your offers, in their chat with you.'), ok: $t('app.chat.HushBusiness.send', 'Send offer') }))) return;
    run(async () => { const r = await call<{ sent: number; queued: number }>('POST', '/me/hush-business/offers', { text: offer.trim() }); setOffer(''); return $t('app.chat.HushBusiness.sent', 'Sent to {n} customers').replace('{n}', String(r.sent + r.queued)); }); };
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title={title} sub={$t('app.chat.HushBusiness.sub', 'Private: only customers you chat with see it. Never in search or Glow.')} />
    <CCard style={{ marginBottom: S.md }}>
      {FIELDS.map(k => <CInput key={k} label={L[k]} value={c[k] ?? ''} maxLength={MAX[k]} multiline={k === 'about'} onChangeText={v => setC({ ...c, [k]: v })} />)}
      <CBtn small title={$t('app.chat.HushBusiness.save', 'Save')} disabled={busy} onPress={() => put(Object.fromEntries(FIELDS.map(k => [k, (c[k] ?? '').trim()])))} /></CCard>
    <CCard style={{ marginBottom: S.md }}>
      {SWITCHES().filter(([k]) => c.status[k] === 'active').map(([k, yes, off, label]) => <CToggleRow key={k} label={label} value={c.settings[k] === yes} onChange={v => set(k, v ? yes : off)} />)}
      <Text style={ct.small}>{$t('app.chat.HushBusiness.consent', 'Offers reach only people who agreed. They can take it back at any time.')}</Text></CCard>
    {inbox ? <CRow icon="chats" title={$t('app.chat.BizInbox.title', 'Team inbox')} sub={$t('app.chat.HushBusiness.inbox_sub', 'Answer customers together')} onPress={() => navigation.navigate('BizInbox')} /> : null}
    {c.settings.privateOffers === 'consented' ? <CCard style={{ marginBottom: S.md }}><Text style={ct.h3}>{$t('app.chat.HushBusiness.offer', 'Private offer')}</Text>
      <CInput label={$t('app.chat.HushBusiness.offer_hint', 'At most 3 a day')} value={offer} maxLength={500} multiline onChangeText={setOffer} />
      <CBtn small title={$t('app.chat.HushBusiness.send', 'Send offer')} disabled={busy || !offer.trim()} onPress={send} /></CCard> : null}
    {c.settings.privateGroups === 'on' ? <CCard><Text style={ct.h3}>{$t('app.chat.HushBusiness.circle', 'New Professional Circle')}</Text>
      <CInput label={$t('app.chat.HushBusiness.circle_name', 'Name')} value={circle} maxLength={80} onChangeText={setCircle} />
      {people.length ? people.map(p => <CToggleRow key={p.id} label={p.name} value={who.includes(p.id)} onChange={v => setWho(w => (v ? [...w, p.id] : w.filter(x => x !== p.id)))} />) : <PartEnd part="convs" none={<Text style={ct.small}>{$t('app.chat.HushBusiness.no_people', 'Chat with someone first, then add them here.')}</Text>} />}
      <CBtn small title={$t('app.chat.HushBusiness.make', 'Make the group')} disabled={busy || !circle.trim() || !who.length} onPress={() => run(async () => { const r = await call<{ id: string }>('POST', '/me/hush-business/circles', { title: circle.trim(), members: who }); setCircle(''); setWho([]); navigation.navigate('ChatRoom', { id: r.id }); return $t('app.chat.HushBusiness.made', 'Group made'); })} /></CCard> : null}
  </CScreen>{toast}</View>;
}
