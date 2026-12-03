// R105 members-only posts: the app hooks around lib/membersPostsRules (pure). Admin switch read from config (=== true, never useFeature).
import { useEffect, useState } from 'react';
import { useConfig } from './config';
import { call, online } from './api';
import { membersPostsOn, lockTiers, type TierRow } from './membersPostsRules';
export const useMembersPostsOn = () => useConfig(s => membersPostsOn(s.cfg.features as any));
/** The creator's own active tiers (GET /me/earn/tiers), fetched only while the admin switch is on. */
export function useMyLockTiers(): TierRow[] {
  const on = useMembersPostsOn(); const [xs, setXs] = useState<TierRow[]>([]);
  useEffect(() => { let live = true; setXs([]); if (on && online()) call<TierRow[]>('GET', '/me/earn/tiers').then(r => live && setXs(lockTiers(r))).catch(() => {}); return () => { live = false; }; }, [on]);
  return xs;
}
