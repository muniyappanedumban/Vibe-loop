import { turn } from '../lib/rtl';
import { vsp } from '../theme/tokens';
import { LAYOUT_MS } from '../theme/motionTokens';
// One shared section format for long screens in Glow, Hush and chats (owner 30 Nov). Grown from Blueprint's ExpandB.
// Header row (whole row tappable, 44 pt): title left, count/value right, chevron down when closed and up when open.
// Smooth expand (LayoutAnimation) unless Reduce Motion; opening scrolls the section into view. Admin control from
// app-config `sections` (shown / open by default); safety sections can never be hidden. The user's own choice is
// remembered per account on this device. Renders nothing when empty or hidden.
import React from 'react';
import { View, Text, Pressable, LayoutAnimation, Platform, UIManager } from 'react-native';
import { useSession } from '../lib/api';
import { openState, sectionShownByAdmin, chevronTurn, isForced, isSafety, type SectionCfg } from '../lib/sectionsOpen';
import { inLang, openNow } from '../lib/moduleRules';
import { RulesButton, useRule } from './RulesButton';
import { isIconName } from './Icon';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { useConfig } from '../lib/config';
import { useStillFor } from '../lib/motion';
import { ScrollHostCtx } from './ScrollHost';
import { Icon } from './Icon';
import { useLexLabel } from '../lib/lexicon';
import { C, T } from '../theme/tokens';
import { CC } from '../chat/theme';
if (Platform.OS === 'android') UIManager.setLayoutAnimationEnabledExperimental?.(true);
type P = { screen: string; id: string; index: number; title: string; /** The title holds words people typed (a name, a place): shown as it is. */ own?: boolean; summary?: string | number; hush?: boolean; children?: React.ReactNode };
export function CollapsibleSection({ screen, id, index, title: given, own, summary, hush, children }: P) {
  const named = useLexLabel(given); let title = own ? given : named;   // the same name as the page it leads to
  const account = useSession(s => s.activeId); const m = useSectionsOpen(s => s.m); const set = useSectionsOpen(s => s.set); const see = useSectionsOpen(s => s.see);
  const cfg = useConfig(s => (s.cfg as any).sections as SectionCfg | undefined);
  const rm = useStillFor('both.section_collapse'); const host = React.useContext(ScrollHostCtx); const box = React.useRef<any>(null);
  const kids = React.Children.toArray(children).filter(Boolean);
  const rule = useRule(`${screen}.${id}`); const ownName = inLang(rule.it?.name, rule.lang); const ruleIcon = rule.it?.icon && isIconName(rule.it.icon) ? rule.it.icon : null;
  const shown = kids.length > 0 && sectionShownByAdmin(cfg, screen, id) && (isSafety(screen, id) || openNow(rule.it?.hours));      // moduleRules: outside the admin's hours the section is closed (never a safety one)
  const forced = isForced(cfg, screen, id);
  // a forced section isn't registered for Expand/Collapse all (it can't be closed)
  React.useEffect(() => { if (!shown || forced) return; see(screen, id, index, true); return () => see(screen, id, index, false); }, [screen, id, index, shown, forced]);
  if (!shown) return null;
  if (ownName) title = ownName;
  const open = openState(m, account, screen, id, index, cfg);
  const toggle = () => { if (!rm) LayoutAnimation.configureNext(LayoutAnimation.create(LAYOUT_MS, 'easeInEaseOut', 'opacity')); set(screen, id, !open); if (!open) host?.reveal(box.current); };
  const ink = hush ? CC.ink : C.ink; const soft = hush ? CC.inkSoft : C.inkSoft;
  return (
    <View ref={box} collapsable={false} style={{ marginBottom: 12 }}>
      {forced ? <View accessibilityRole="header" style={{ minHeight: 44, flexDirection: 'row', alignItems: 'center', paddingHorizontal: vsp(4), paddingVertical: vsp(10), gap: 8 }}>
        {ruleIcon ? <Icon name={ruleIcon} size={20} color={soft} /> : null}<Text style={[T.h3, { flex: 1, color: ink }]} numberOfLines={2}>{title}</Text><RulesButton k={`${screen}.${id}`} color={soft} />
        {summary != null ? <Text style={[T.small, { color: soft }]} numberOfLines={1}>{summary}</Text> : null}
      </View> : <Pressable onPress={toggle} accessibilityRole="button" accessibilityState={{ expanded: open }} accessibilityLabel={`${title}${summary != null ? `, ${summary}` : ''}`}
        hitSlop={4} style={{ minHeight: 44, flexDirection: 'row', alignItems: 'center', paddingHorizontal: vsp(4), paddingVertical: vsp(10), gap: 8 }}>
        {ruleIcon ? <Icon name={ruleIcon} size={20} color={soft} /> : null}<Text style={[T.h3, { flex: 1, color: ink }]} numberOfLines={2}>{title}</Text><RulesButton k={`${screen}.${id}`} color={soft} />
        {summary != null ? <Text style={[T.small, { color: soft }]} numberOfLines={1}>{summary}</Text> : null}
        <View style={{ transform: [{ rotate: turn(chevronTurn(open)) }] }}><Icon name="chevron" size={18} color={soft} /></View>
      </Pressable>}
      {open ? <View>{kids}</View> : null}
    </View>
  );
}
/** "Expand all / Collapse all" for the top of a long screen: acts on the sections of this screen that are showing. */
export function SectionsToolbar({ screen, hush }: { screen: string; hush?: boolean }) {
  const account = useSession(s => s.activeId); const m = useSectionsOpen(s => s.m); const seen = useSectionsOpen(s => s.seen[screen]); const ids = Object.keys(seen ?? {}); const setAll = useSectionsOpen(s => s.setAll);
  const cfg = useConfig(s => (s.cfg as any).sections as SectionCfg | undefined); const rm = useStillFor('both.section_collapse');
  if (ids.length < 3) return null;
  const allOpen = ids.every(id => openState(m, account, screen, id, seen![id].index, cfg));
  return <Pressable onPress={() => { if (!rm) LayoutAnimation.configureNext(LayoutAnimation.create(LAYOUT_MS, 'easeInEaseOut', 'opacity')); setAll(screen, !allOpen); }} accessibilityRole="button"
    style={{ alignSelf: 'flex-end', minHeight: 44, justifyContent: 'center', paddingHorizontal: vsp(4) }}>
    <Text style={{ color: hush ? CC.teal : C.violet, fontWeight: '700' }}>{allOpen ? 'Collapse all' : 'Expand all'}</Text>
  </Pressable>;
}
