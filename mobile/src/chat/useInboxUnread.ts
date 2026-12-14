// The unread number of one inbox (Hush tab badge, Glow's Messages button). One rule for both: chat/inbox.ts.
import { useConfig } from '../lib/config';
import { type Side, unreadOf } from './inbox';
import { useChat } from './useChat';
import { useVaultForCounts } from './vault';
export const useInboxUnread = (side: Side): number => { const on = useConfig(s => (s.cfg.features as any)?.glowMessages === true); const vault = useVaultForCounts(); return useChat(x => unreadOf(x.convs, side, on, vault)); };
