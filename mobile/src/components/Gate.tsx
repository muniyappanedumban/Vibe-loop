import { skylineOn } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import { useBlueprint } from '../lib/blueprint';
import { BlueprintScreen } from './Blueprint';
// Wraps every stack screen: if the server config turns a screen off for this user's region/slab, show an honest notice.
import React from 'react';
import { useConfig } from '../lib/config';
import { doorShown, pageOpen } from '../lib/openDoor';
import { OPT_IN_ROUTES, SECTION_SWITCH } from '../lib/sectionSwitches';
import { remarkFor } from '../lib/remarks';
import { Screen, Header } from './UI';
import { OffNote } from './OffNote';
import { useIsFocused } from '@react-navigation/native';
import { PLAIN } from '../lib/quietRules';
import { plainPage } from '../theme/festivalWear';
import { VaultGate } from './VaultGate';
import { HushLock } from './HushLock';
import { PageGuard } from './PageGuard';
(globalThis as any).__door = (name: () => unknown) => doorShown(useConfig.getState().cfg as any, name);   // scripts/babel-open-doors.js asks this for every button that opens a page
/** On a festival day the pages about money, safety and locks keep LoopVib's own colours: decided before the page's content is drawn, and again when the page behind comes back. Draws nothing. */
export function PlainPage({ name }: { name: string }) { const at = useIsFocused(); if (at) plainPage(PLAIN.has(name)); return null; }
export function gate(key: string, Comp: React.ComponentType<any>) {
  const Gated = (props: any) => {
    const on = useConfig(s => pageOpen(s.cfg as any, key)); const closed = useConfig(s => (s.cfg.screens as any)?.[key] === false); const where = useConfig(s => s.cfg.resolvedFor); const remark = useConfig(s => remarkFor(s.cfg.features as any, (s.cfg as any).remarks, { screen: key }));   // R114 admin note, plain text
    const bp = useBlueprint(key);  // EM-03 Blueprint: a published server layout replaces the built-in UI
    if (on) return <PageGuard name={key} navigation={props.navigation}><PlainPage name={key} /><HushLock screen={key} params={props.route?.params}><VaultGate screen={key} params={props.route?.params} navigation={props.navigation}>{bp ? <BlueprintScreen layout={bp} navigation={props.navigation} /> : <Comp {...props} />}</VaultGate></HushLock></PageGuard>;
    return (
      <Screen>
        <Header title={$t("app.components.Gate.not_available_here", "Not available here")} />
        <OffNote of={[...(OPT_IN_ROUTES[key] ?? []), ...(SECTION_SWITCH[key] ? [SECTION_SWITCH[key]] : [])]} page={closed ? key : undefined} remark={remark} text={(skylineOn() ? '' : `${$t("app.components.Gate.zone", "Zone")} ${where.zone} · plan ${where.slab}. `) + $t("app.components.Gate.by_state", "LoopVib controls what is available in each state; nothing is broken.")} />
      </Screen>
    );
  };
  Gated.displayName = `Gate(${key})`;
  return Gated;
}
