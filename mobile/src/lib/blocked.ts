// Block, restrict: only lib/edge asks the server, and nothing is shown before its answer. After a confirmed block the person is gone from every store at once (lib/gone).
import { call, online, useSession } from './api';
import { setEdge } from './edge';
import { refresh } from './sync';
import { useOutbox } from './outbox';
import { useRealtime } from './realtime';
import { useSocial } from '../store/useSocial';
import { useStore } from '../store/useStore';
import { useChat } from '../chat/useChat';
import { withoutChat, withoutNotices, withoutOutbox, withoutSocial } from './gone';

const OFF = new Error('You’re offline, so nothing was changed. Please try again when you’re connected.');
const post = (p: string, b: { on: boolean }) => call<any>('POST', p, b);
const same = (me: string | null) => useSession.getState().activeId === me;
/** For the account that asked, and only while it is the active one. */
export function afterBlock(me: string | null, id: string) {
  if (!same(me)) return;
  useSocial.setState(s => withoutSocial(s, id)); useStore.setState(s => ({ notices: withoutNotices(s.notices as any, id) }) as any);
  const { patch, convs } = withoutChat(useChat.getState(), id); useChat.setState(patch); useOutbox.setState(s => ({ items: withoutOutbox(s.items, me, convs) }) as any);
  useRealtime.setState(s => ({ presence: Object.fromEntries(Object.entries(s.presence).filter(([k]) => k !== id)), typing: Object.fromEntries(Object.entries(s.typing).filter(([c]) => !convs.includes(c)).map(([c, who]) => [c, Object.fromEntries(Object.entries(who).filter(([k]) => k !== id))])) }) as any);
}
export function afterUnblock(me: string | null, id: string) { if (!same(me)) return; useSocial.setState(s => ({ blocked: s.blocked.filter(x => x !== id) })); refresh(); useChat.getState().ready && import('../chat/useChat').then(m => { if (same(me)) m.chat.loadAll().catch(() => {}); }); }
export async function block(id: string, want: boolean): Promise<void> {
  const me = useSession.getState().activeId; if (!online() || !me) throw OFF;
  await setEdge(post, 'block', id, want); want ? afterBlock(me, id) : afterUnblock(me, id);
}
export async function restrict(id: string, want: boolean): Promise<void> {
  const me = useSession.getState().activeId; if (!online() || !me) throw OFF;
  await setEdge(post, 'restrict', id, want); if (same(me)) useSocial.setState(s => ({ restricted: want ? [...new Set([...s.restricted, id])] : s.restricted.filter(x => x !== id) }));
}
