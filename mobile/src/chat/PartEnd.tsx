// The end of a list that comes with the chat store (my chats, friends, Moods, local groups, my profile): still on its way, could not be read
// (Try again), or really nothing yet. "No friends yet" stood there for somebody with friends whenever that one read had failed.
import React, { useEffect } from 'react';
import { LoadState } from '../components/UI';
import { online } from '../lib/api';
import { chat, useChat, type ChatPart } from './useChat';

/** got: the server gave this part; no: why it could not be read. `own`: how this page reads the part by itself (otherwise the whole chat load is asked for once). */
export function usePart(part: ChatPart, own?: () => Promise<unknown>) {
  const at = useChat(s => s.parts[part]), wait = at === undefined && online();
  useEffect(() => { if (wait && !own) chat.ensure(); }, [wait]);   // eslint-disable-line react-hooks/exhaustive-deps
  const again = () => { useChat.setState(s => ({ parts: { ...s.parts, [part]: undefined } })); (own ?? chat.loadAll)().catch(() => {}); };
  return { got: at === true, wait, no: typeof at === 'string' ? at : null, again };
}
/** Put it where an empty list would stand. `none`: what is said when there is nothing. */
export function PartEnd({ part, none, own }: { part: ChatPart; none?: React.ReactNode; own?: () => Promise<unknown> }) {
  const { wait, no, again } = usePart(part, own);
  return wait || no ? <LoadState loading={wait} err={no} onRetry={again} /> : <>{none ?? null}</>;
}
