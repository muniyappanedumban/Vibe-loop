// S20.7 similar screens, one door: the page that stays leads to the others of its kind. Each keeps its address, its functions and its own switch.
import React from 'react';
import { t as $t, useConfig } from '../lib/config';
import { extraShown } from '../lib/sectionSwitches';
import { CCard, CRow } from '../chat/ui';
import { Card, Row } from './UI';
import type { IconName } from './Icon';
import type { ChatIconName } from '../chat/ChatIcon';
import { S } from '../theme/tokens';

/** route -> plain name, icon in Glow, icon in Hush, the add-on switch or the feature switch it needs. */
type Page = [name: () => string, icon: IconName, chat: ChatIconName, flag?: string, needs?: string];
export const PAGES: Record<string, Page> = {
  FocusModes: [() => $t('app.also.focus', 'Focus modes'), 'clock', 'clock'],
  HushNightOwl: [() => $t('app.also.night', 'Hold chat alerts at night'), 'clock', 'moon', 'hush.nightOwl'],
  Wellbeing: [() => $t('app.also.breaks', 'Time limits and breaks'), 'heart', 'clock'],
  Consents: [() => $t('app.also.consents', 'What you agreed to'), 'check', 'shield'],
  DataUse: [() => $t('app.also.data_use', 'What uses your data'), 'layers', 'shield'],
  RetentionView: [() => $t('app.also.kept', 'How long things are kept'), 'clock', 'clock'],
  PrivacyCheckup: [() => $t('app.also.checkup', 'Privacy checkup'), 'shield', 'shield'],
  FeatureTour: [() => $t('app.also.tour', 'A short look around'), 'compass', 'spark'],
  Learn: [() => $t('app.also.lessons', 'Short lessons'), 'book', 'board'],
  SafetyCentre: [() => $t('app.also.safety', 'Safety centre'), 'shield', 'shield'],
  HiddenGems: [() => $t('app.also.gems', 'Local places worth knowing'), 'pin', 'pin', 'glow.hiddenGems'],
  WanderLists: [() => $t('app.also.routes', 'Routes through a city'), 'compass', 'pin', 'glow.wanderLists'],
  Nearby: [() => $t('app.also.near', 'Public posts near you'), 'pin', 'pin', 'glow.places'],
  VibeSphere: [() => $t('app.also.around', 'Friends and groups around you'), 'users', 'friends', undefined, 'vibeSphere'],
  MentorMatch: [() => $t('app.also.mentor', 'Find a mentor'), 'users', 'friends', 'glow.mentorMatch'],
  TongueSwap: [() => $t('app.also.language', 'Practise a language together'), 'globe', 'globe', 'glow.tongueSwap'],
  OfficeHours: [() => $t('app.also.hours', 'Book time with a creator'), 'calendar', 'clock', 'glow.officeHours'],
  PublicGroups: [() => $t('app.also.group_chats', 'Public group chats'), 'users', 'chats', undefined, 'publicGroups'],
  RegionalHoods: [() => $t('app.also.local_groups', 'Local groups near you'), 'users', 'towns', 'hush.regionalHoods'],
  VibeMarket: [() => $t('app.also.sellers', 'All sellers'), 'shop', 'chats', undefined, 'vibeMarket'],
  CreatorTeam: [() => $t('app.also.team', 'Your team and its invitations'), 'users', 'friends', undefined, 'creatorTeams'],
  ScriptTogether: [() => $t('app.also.script', 'Scripts written together'), 'text', 'chats', undefined, 'scriptTogether'],
  CreateHub: [() => $t('app.also.creator_tools', 'Creator tools'), 'spark', 'chats'],
  AskOrShare: [() => $t('app.also.ask', 'Ask a question or share a link'), 'bulb', 'chats', 'glow.askOrShare'],
  Connections: [() => $t('app.also.requests', 'Requests you sent, contacts and more'), 'users', 'friends', undefined, 'connectionsCenter'],
  Search: [() => $t('app.also.saved_search', 'Saved and earlier searches'), 'search', 'search'],
};
export const alsoShown = (route: string, cfg: any): boolean => {
  const p = PAGES[route]; return !!p && cfg?.screens?.[route] !== false && (!p[4] || cfg?.features?.[p[4]] === true) && extraShown({ route, flag: p[3] }, cfg?.addons, cfg?.features);
};
export function AlsoHere({ routes, navigation, hush }: { routes: string[]; navigation: any; hush?: boolean }) {
  const cfg = useConfig(s => s.cfg) as any; const on = routes.filter(r => alsoShown(r, cfg)); if (!on.length) return null;
  return hush ? <CCard style={{ marginTop: S.md }}>{on.map(r => <CRow key={r} icon={PAGES[r][2]} title={PAGES[r][0]()} onPress={() => navigation.navigate(r)} />)}</CCard>
    : <Card style={{ marginTop: S.md }}>{on.map(r => <Row key={r} icon={PAGES[r][1]} title={PAGES[r][0]()} onPress={() => navigation.navigate(r)} />)}</Card>;
}
