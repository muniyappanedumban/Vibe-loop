// The sections of a page in the admin's order, with the admin's own sections between them (features.sectionsBuild, OFF: the page as built). lib/sectionsArrange.ts has the rule.
import { linkKey } from '../lib/linkKey';
import React from 'react';
import { Text } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { useConfig, useSwitch } from '../lib/config';
import { arranged, type Entry, type Own } from '../lib/sectionsArrange';
import { inLang } from '../lib/moduleRules';
import { C, T, vsp } from '../theme/tokens';
import { CC } from '../chat/theme';
import { CollapsibleSection } from './Collapsible';
import { useRule } from './RulesButton';
import { linkInk } from '../lib/linkInk';

const flat = (kids: React.ReactNode): any[] => React.Children.toArray(kids).flatMap((x: any) => (x?.type === React.Fragment ? flat(x.props.children).map((y, i) => (React.isValidElement(y) ? React.cloneElement(y, { key: `${x.key}/${y.key ?? i}` }) : y)) : [x]));
const isSection = (x: any) => x?.type === CollapsibleSection;
export function Sections({ children, hush }: { children: React.ReactNode; hush?: boolean }) {
  const on = useSwitch('sectionsBuild'), all = useConfig(s => (s.cfg as any).sections as Record<string, Record<string, Entry>> | undefined);
  if (!on || !all) return <>{children}</>;
  const list = flat(children), screen = list.find(isSection)?.props.screen as string | undefined, cfg = screen ? all[screen] : undefined;
  if (!screen || !cfg || !Object.values(cfg).some(e => typeof e.pos === 'number')) return <>{children}</>;
  return <>{arranged(list, x => (isSection(x) ? x.props.id : null), cfg, (id, own) => <OwnSection key={`own-${id}`} screen={screen} id={id} own={own} hush={hush} />)}</>;
}
function OwnSection({ screen, id, own, hush }: { screen: string; id: string; own: Own; hush?: boolean }) {
  const { lang } = useRule(`${screen}.${id}`); const nav = useNavigation<any>(); const title = inLang(own.title, lang), text = inLang(own.text, lang), button = inLang(own.button, lang);
  const go = () => nav.navigate('PageView', { slug: own.page });
  if (!title) return null; const ink = hush ? CC.ink : C.ink;
  return <CollapsibleSection screen={screen} id={id} index={99} own title={title} hush={hush}>
    {text ? <Text style={[T.body, { color: ink, paddingHorizontal: vsp(4) }]}>{text}</Text> : null}
    {button && own.page ? <Text {...linkKey(go)} accessibilityRole="link" onPress={go} style={{ color: hush ? CC.teal : linkInk(), fontWeight: '800', paddingHorizontal: vsp(4), paddingVertical: vsp(12), minHeight: 44 }}>{button}</Text> : null}
  </CollapsibleSection>;
}
