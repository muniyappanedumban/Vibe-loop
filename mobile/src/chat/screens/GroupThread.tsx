// R164 (tab vibeloop9): one thread of a group (params rootId) or one topic of a group (params topic), with a box to write in it.
// Thread: GET /conv/{cid}/threads/{rootId}, oldest first, "Load more" pages on. Topic: GET /conv/{cid}/topics/{id}/messages, newest page
// first, "Earlier" pages back. Sending: POST /conv/{cid}/messages with {replyTo, thread: true} or {topic}. Switches groupThreads / groupTopics.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { CScreen, CHeader, CCard, CChip, CInput, CBtn, ct, useCToast } from '../ui';
import { ListSkeleton } from '../../lib/motion';
import { CC } from '../theme';
import { call } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { withVault } from '../../components/VaultGate';

type Msg = { id: string; from: string; text: string; at: number; replies?: number; deleted?: boolean };
type Page = { items: Msg[]; next?: { after: number; afterId: string } | null; older?: { before: number; beforeId: string } | null; root?: Msg };

function GroupThreadScreen({ route }: any) {
  const { convId, rootId, topic, title } = route?.params ?? {};
  const [root, setRoot] = useState<Msg | null>(null); const [items, setItems] = useState<Msg[]>([]); const [more, setMore] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false); const { toast, show } = useCToast();   // no "Nothing here yet" before the first answer; a failed send is said by the box
  const base = rootId ? `/conv/${convId}/threads/${rootId}` : `/conv/${convId}/topics/${topic?.id}/messages`;
  const load = useCallback((cursor?: any) => {
    const q = cursor ? '?' + Object.entries(cursor).map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&') : '';
    return call<Page>('GET', base + q).then(p => {
      setErr(null); if (p.root) setRoot(p.root);
      setItems(xs => !cursor ? p.items : rootId ? [...xs, ...p.items] : [...p.items, ...xs]);
      setMore(rootId ? p.next ?? null : p.older ?? null); setLoaded(true);
    }).catch(e => { setErr(e?.message || $t("app.ux6.load_failed", "Couldn't load this. Try again.")); setLoaded(true); });
  }, [base, rootId]);
  useEffect(() => { load(); }, [load]);
  const send = async () => {
    const t = text.trim(); if (!t) return; setBusy(true);
    try { await call('POST', `/conv/${convId}/messages`, rootId ? { text: t, replyTo: rootId, thread: true } : { text: t, topic: topic?.id }); setText(''); await load(); }
    catch (e: any) { show(e?.message || $t("app.ux6.not_sent", "Not sent. Try again."), true); } finally { setBusy(false); }
  };
  const head = rootId ? $t('app.chat.thread.title', 'Thread') : `# ${topic?.name ?? ''}`;
  return (
    <View style={{ flex: 1 }}><CScreen onRefresh={() => load()}>
      <CHeader title={head} sub={title} />
      {err ? <View style={{ gap: 6, alignItems: 'flex-start', marginBottom: 8 }}><Text style={ct.small} accessibilityLiveRegion="polite">{err}</Text><CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={() => { setErr(null); return load(); }} /></View> : null}
      {!loaded && !err ? <ListSkeleton hush rows={3} /> : null}
      {root ? <CCard style={{ marginBottom: 10 }}><Text style={ct.h3}>{root.deleted ? $t('app.chat.thread.deleted', 'Message deleted') : root.text}</Text>
        <Text style={ct.small}>{root.replies ?? 0} {root.replies === 1 ? $t('app.chat.thread.reply_one', 'reply') : $t('app.chat.thread.replies', 'replies')}</Text></CCard> : null}
      {!rootId && more ? <CChip label={$t('app.chat.thread.earlier', 'Earlier')} onPress={() => load(more)} /> : null}
      {items.map(m => <CCard key={m.id} style={{ marginBottom: 6 }}><Text style={ct.small}>{m.from === 'me' ? $t('app.chat.thread.you', 'You') : m.from}</Text><Text style={{ color: CC.ink }}>{m.deleted ? $t('app.chat.thread.deleted', 'Message deleted') : m.text}</Text></CCard>)}
      {loaded && !items.length && !err ? <Text style={ct.small}>{$t('app.chat.thread.empty', 'Nothing here yet.')}</Text> : null}
      {rootId && more ? <CChip label={$t('app.chat.thread.more', 'Load more')} onPress={() => load(more)} /> : null}
      <CInput label={rootId ? $t('app.chat.thread.reply', 'Reply in thread') : $t('app.chat.thread.write', 'Write in this topic')} value={text} onChangeText={setText} maxLength={4000} multiline />
      <CBtn title={$t('app.chat.thread.send', 'Send')} disabled={busy || !text.trim()} onPress={send} />
    </CScreen>{toast}</View>
  );
}

export const GroupThread = withVault('GroupThread', GroupThreadScreen);
