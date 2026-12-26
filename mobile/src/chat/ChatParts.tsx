// Small chat parts the server had and the app had no button for (vibeloop4, 26 Dec). Each behind the switch it always had, all OFF:
// ask for a file (dropRequest), a shop's item as a card (bizCatalog), nicknames beside messages (groupNicknames), a story only this
// group sees (groupStories), and what the people who look after a group did (catalogue 30, area 10).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { CBtn, CCard, CChip, CInput, CRow, ct } from './ui';
import type { Msg } from './useChat';
import { call, online } from '../lib/api';
import { rupeesOf } from '../lib/bizShopRules';
import { itemId, useCatalogOn } from '../lib/catalog10k';
import { t as $t, useConfig } from '../lib/config';
import { pickMedia, uploadPicked } from '../lib/media';
import { useGet } from '../lib/useGet';
import { Again } from './Again';
import { ago } from '../lib/util';
import { S } from '../theme/tokens';

type Show = (m: string, err?: boolean) => void;
const K = 'app.chat.ChatParts.';
const useOn = (k: string) => useConfig(x => (x.cfg.features as any)[k] === true);
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.');

/** In the plus menu: ask for a file, with the words in the message box. */
export function AskFileChip({ cid, text, close, sent, show }: { cid: string; text: string; close: () => void; sent: () => void; show: Show }) {
  const on = useOn('dropRequest'); if (!on) return null;
  const ask = () => { const t = text.trim(); if (!t) return show($t(K + 'ask_file_first', 'Type what you need first, for example the signed form'), true);
    close(); call('POST', `/conv/${cid}/file-request`, { text: t.slice(0, 200) }).then(sent).catch(e => show(failed(e), true)); };
  return <CChip icon="clip" label={$t(K + 'ask_file', 'Ask for a file')} onPress={ask} />;
}

/** Under a message that asks for a file: send it (as a reply, that is how the server knows), or whether it came. */
export function FileAskLine({ m, onSend }: { m: Msg; onSend: () => void }) {
  const r = m.ref as any; if (r?.type !== 'filereq' || m.deleted) return null;
  const me = m.from === 'me', came = r.status === 'sent';
  return <View style={{ alignSelf: me ? 'flex-end' : 'flex-start', marginBottom: S.sm }}>
    {came ? <Text style={ct.small}>{$t(K + 'file_came', 'The file was sent')}</Text>
      : me ? <Text style={ct.small}>{$t(K + 'file_wait', 'Waiting for the file')}</Text>
      : <CBtn small kind="ghost" icon="clip" title={$t(K + 'send_file', 'Send the file')} onPress={onSend} />}
  </View>;
}

type Thing = { id: string; title: string; price: number; picture: string | null; active: boolean };
/** For the shop, in a chat with a customer: put one of its items in the chat as a card. */
export function SendItem({ cid, onClose, show }: { cid: string; onClose: () => void; show: Show }) {
  const { d, err, load } = useGet<Thing[]>('/me/catalogue'); const [find, setFind] = useState(''); const [busy, setBusy] = useState(false);
  const q = find.trim().toLowerCase(), items = (d ?? []).filter(x => x.active && x.title.toLowerCase().includes(q));
  const send = (x: Thing) => { setBusy(true); call('POST', `/conv/${cid}/catalogue-card`, { productId: x.id }).then(onClose).catch(e => show(failed(e), true)).finally(() => setBusy(false)); };
  return <CCard style={{ marginTop: S.sm }}>
    <Text style={ct.h3}>{$t(K + 'send_item', 'Send an item')}</Text>
    {err ? <CBtn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={() => { load(); }} /> : !d ? <Text style={ct.small}>{$t(K + 'loading', 'Loading…')}</Text> : null}
    {d && d.length > 6 ? <CInput label={$t(K + 'find_item', 'Find an item')} value={find} onChangeText={setFind} maxLength={40} /> : null}
    {items.slice(0, 8).map(x => <CRow key={x.id} title={x.title} sub={rupeesOf(x.price) ?? $t(K + 'ask_price', 'Ask for the price')} right={<CBtn small kind="ghost" disabled={busy} title={$t(K + 'send', 'Send')} onPress={() => send(x)} />} />)}
    {d && !items.length ? <Text style={ct.small}>{d.length ? $t(K + 'no_match', 'No item by that name.') : $t(K + 'no_items', 'Add items to your shop first.')}</Text> : null}
    <CBtn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={onClose} />
  </CCard>;
}

/** Who is called what in this group: id → nickname. The real name stays beside it, so nobody can pass for somebody else. */
export function useNicknames(cid: string, ids: string[], group?: boolean): Record<string, string> {
  const on = useOn('groupNicknames') && !!group; const [n, setN] = useState<Record<string, string>>({}); const some = ids.slice(0, 100).join(',');
  useEffect(() => { if (!on || !some || !online()) { setN(o => (Object.keys(o).length ? {} : o)); return; } let live = true;
    call<{ items: Record<string, string> }>('GET', `/conv/${cid}/nicknames?ids=${encodeURIComponent(some)}`).then(r => { if (live) setN(r.items ?? {}); }).catch(() => {});
    return () => { live = false; }; }, [on, cid, some]);
  return n;
}

/** Group info: a photo, a video or a few words only this group sees, for a day. Everybody in it can add to it. */
export function GroupStoryCard({ cid, show, open }: { cid: string; show: Show; open: (id: string) => void }) {
  const on = useOn('groupStories'); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); if (!on) return null;
  const post = async (pic: boolean) => {
    setBusy(true);
    try {
      let mediaUrl: string | undefined;
      if (pic) { const f = await pickMedia('gallery'); if (!f) return; mediaUrl = (await uploadPicked(f)).url; }
      const r = await call<{ id: string }>('POST', `/conv/${cid}/group-story`, { text: text.trim(), ...(mediaUrl ? { mediaUrl } : {}) });
      setText(''); show($t(K + 'story_up', 'Your story is up. Only this group sees it, for a day.')); if (r?.id) open(r.id);
    } catch (e) { show(failed(e), true); } finally { setBusy(false); }
  };
  return <CCard style={{ marginBottom: 10 }}>
    <Text style={[ct.h3, { marginBottom: 6 }]}>{$t(K + 'group_story', 'A story for this group')}</Text>
    <Text style={ct.small}>{$t(K + 'group_story_what', 'Only the people in this group see it, for a day. They can add their own pictures to it.')}</Text>
    <CInput label={$t(K + 'story_words', 'A few words')} value={text} onChangeText={setText} maxLength={200} multiline />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      <CBtn small disabled={busy} title={$t(K + 'story_pic', 'Add a photo or video')} onPress={() => post(true)} />
      <CBtn small kind="ghost" disabled={busy || !text.trim()} title={$t(K + 'story_text', 'Post the words')} onPress={() => post(false)} /></View>
  </CCard>;
}

type Did = { at: number; by: string; action: string; target?: string | null; detail?: string };
const did = (x: Did) => { const off = /^0 /.test(x.detail ?? '');      // 0 minutes: it was taken back
  return ({ keywords: $t(K + 'did_words', 'changed the blocked words'), muted: off ? $t(K + 'did_unmute', 'unmuted') : $t(K + 'did_mute', 'muted'), restricted: off ? $t(K + 'did_unhold', 'let write again') : $t(K + 'did_hold', 'held back'),
    roles: $t(K + 'did_roles', 'changed the roles'), automod: $t(K + 'did_rules', 'changed the automatic rules'), 'held.post': $t(K + 'did_pass', 'let a held message through') } as Record<string, string>)[x.action]
    ?? (x.action.startsWith('held.') ? $t(K + 'did_drop', 'removed a held message') : x.action.replace(/[._]/g, ' ')); };
const long = (x: Did) => ['muted', 'restricted', 'keywords'].includes(x.action) && !/^0 /.test(x.detail ?? '') ? x.detail : '';
/** Group info, for its admins: who muted whom and when. */
export function GroupLog({ cid, members, admin }: { cid: string; members: { id: string; name: string }[]; admin: boolean }) {
  const on = useCatalogOn(itemId(30, 10, 1), 'hush') && admin; const [open, setOpen] = useState(false); const { d, err, load } = useGet<{ items: Did[] }>(on && open ? `/conv/${cid}/group/modlog` : null);
  if (!on) return null;
  const who = (id?: string | null) => id ? members.find(m => m.id === id)?.name ?? $t(K + 'left', 'Someone who left') : '';
  return <CCard style={{ marginBottom: 10 }}>
    <CRow icon="clock" title={$t(K + 'log', 'What admins did here')} onPress={() => setOpen(v => !v)} />
    {open ? err ? <Again text={err} onPress={load} /> : !d ? <Text style={ct.small}>{$t(K + 'loading', 'Loading…')}</Text>
      : d.items.length ? d.items.slice(0, 50).map((x, i) => <CRow key={i} title={`${who(x.by)} ${did(x)} ${who(x.target)}`.trim()} sub={[long(x), ago(x.at)].filter(Boolean).join(' · ')} />)
      : <Text style={ct.small}>{$t(K + 'log_none', 'Nothing yet.')}</Text> : null}
  </CCard>;
}
