// Small and apart from the call pages: every list of pages needs it at the start, the calls themselves only when one is opened.
import React from 'react';
import { t as $t, useFeature } from '../lib/config';
import { CHeader, CNotReady, CScreen } from './ui';

/** Admin on/off: shows an honest "switched off" screen when the feature flag is off. 'a|b': open when any of them is on, as its row on Me. */
export const needs = (flag: string, Comp: React.ComponentType<any>) => function Flagged(p: any) {
  return flag.split('|').map(x => useFeature(x)).some(Boolean) ? <Comp {...p} /> : <CScreen><CHeader title={$t("app.chat.screens.Parity.switched_off", "Switched off")} /><CNotReady what="This feature is switched off" why="LoopVib turned this off for now." /></CScreen>;
};
