import { bootMark } from './src/lib/bootMarks';   // first: the clock starts here (measure only, off unless EXPO_PUBLIC_BOOT_MARKS=1)
import React, { useEffect, useState } from 'react';
import { registerRootComponent } from 'expo';
import './src/lib/installRandom';   // first: encryption, vault and backup need it
import './src/lib/crash';   // ENT-2: report uncaught errors to /client-errors
import './src/lib/openWords';   // a link, UPI or phone app that does not open says so in plain words
import './src/lib/firstTapOn';   // with the keyboard open, a tap on a chip or a result counts the first time
import { StartGround } from './src/components/StartGround';   // draws only; reads nothing of the look
import { loadAppliedTheme, applyTheme } from './src/theme/applyTheme';
import { loadSkyline, skylineTheme, skylineSoftInk } from './src/theme/skylineTheme';
import { SKY_TYPE, skylineType } from './src/theme/skyline';
import { loadSkyFonts, skyFontEverywhere, wearSkyFonts } from './src/theme/skylineFonts';
import { C, T } from './src/theme/tokens';
import { CC } from './src/chat/theme';
import { dressed, loadDesign } from './src/theme/designs';
import { loadFestival, paintFestival, wearFestival } from './src/theme/festivalWear';
import { loadAppearance, applyAppearance, loadA11y, applyA11y, loadFont, isDark } from './src/theme/appearance';

// Set by the Ads build alongside APP_VARIANT=ads (app.config.js); unset = the LoopVib app.
const ADS = process.env.EXPO_PUBLIC_APP_VARIANT === 'ads';

// Boot: apply the last server theme to the design tokens BEFORE any screen module (and its StyleSheets) loads.
bootMark('imports');
function Boot() {
  const [App, setApp] = useState<React.ComponentType | null>(null);
  let opened = false;
  const open = () => { if (ADS) { opened = true; import('./src/ads/AdsRoot').then(m => setApp(() => m.default)); } else { const A = require('./App').default; bootMark('appModule'); opened = true; setApp(() => A); } };      // import(): the website's main file leaves the Ads app out
  useEffect(() => { Promise.all([loadAppliedTheme(), loadAppearance(), loadA11y(), loadDesign(), loadFont(), loadSkyline().then(async on => { if (on) { await loadSkyFonts(); skyFontEverywhere(); } return on; }), loadFestival()]).then(([t, m, a, , , sky]) => { bootMark('look');   // R190: Skyline's fonts load before the first screen
    // Live look (no restart on light / dark / glass): the tokens are remembered as shipped, and the same dressing runs again on a change.
    const { keep, setDresser } = require('./src/theme/liveSheet'); const tok = require('./src/theme/tokens'); const cth = require('./src/chat/theme'); const cui = require('./src/chat/ui'); const at = require('./src/theme/applyTheme');
    keep(C, T, tok.S, tok.R, tok.ICON, tok.PRISM, tok.VIVID, CC, cth.AQUA, cth.BUBBLE_THEMES, cui.ct, at.NAV, at.TOKENS);
    const { rebuildSheets } = require('./src/theme/liveSheet');
    const inkChat = () => { for (const k of ['h1', 'h3']) cui.ct[k].color = CC.ink; for (const k of ['small', 'tiny']) cui.ct[k].color = CC.inkSoft; };   // Hush's text styles read the tokens once, when chat/ui loads: before the look is applied. Headings were dark on dark
    const dress = () => {
      wearFestival(sky);
      if (sky) { applyTheme(skylineTheme()); applyAppearance(m); skylineSoftInk(C, CC, { social: isDark('social'), chat: isDark('chat') }); wearSkyFonts(T, cui.ct); skylineType(T, SKY_TYPE as any); }   // R190 Skyline (switch ON): its colours, fonts and type
      else { applyTheme(dressed(t)); applyAppearance(m); }
      paintFestival(C, CC, tok.PRISM, cth.AQUA, { social: isDark('social'), chat: isDark('chat') }, sky);
      inkChat();
    };
    dress(); rebuildSheets(); setDresser(() => { dress(); applyA11y(); });
    applyA11y(a); open();
    // R90: Black needs features.amoledTheme; when the loaded server config has it off, fall back to Dark (reloads once).
    const { useConfig } = require('./src/lib/config'); const { blackFallback, appearanceMode, setAppearance, allowFont, allowDensity, allowSlim } = require('./src/theme/appearance');
    const check = (st: any) => { const f = st.loadedAt ? st.cfg?.features : null; if (f) { allowFont(f.fontChoice === true); allowDensity(f.lookDensity === true); allowSlim(f.slimPages === true); try { require('./src/lib/offlineShell').offlineShell(f.webOfflineShell === true); } catch {} } const so = blackFallback(appearanceMode('social'), f), ch = blackFallback(appearanceMode('chat'), f); if (so || ch) setAppearance({ ...(so ? { social: so } : {}), ...(ch ? { chat: ch } : {}) }); };   // per module (APPEAR-2)
    check(useConfig.getState()); useConfig.subscribe(check); }).catch(e => { try { require('./src/lib/crash').report(e, false, 'start'); } catch {} if (!opened) open(); }); }, []);      // a saved look that can't be put on: the app opens with the usual one, never an empty screen
  return React.createElement(App ?? StartGround);      // never an empty window: the start picture the phone already shows
}
registerRootComponent(Boot);
