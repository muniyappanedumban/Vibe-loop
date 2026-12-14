// R132 "screen content rises": one place for pages whose title rises once when they open. Each key stays behind its own admin switch (OFF), the area and
// master switches, the person's choice and Reduce Motion (useMotion). Only the title moves, so scrolling costs nothing more.
import { useMotion } from './motion';
import { useScreenKey } from './usePulled';
export const PAGE_MOTION: Readonly<Record<string, string>> = {
  ProfessionDocs: 'both.r132_screen_pro_verify_enter', IdCheck: 'both.r132_screen_individual_verify_enter', StudioTools: 'both.r132_screen_converters_enter',
  Subscription: 'both.r132_screen_plans_lengths_enter', HushBlocked: 'both.r132_screen_blocked_seen_enter', HushCalls: 'both.r132_screen_calls_enter',
};
export function usePageMotion(): boolean {
  const key = PAGE_MOTION[(useScreenKey() ?? '').split('-')[0]]; const on = useMotion(key ?? 'none'); return !!key && on;
}
