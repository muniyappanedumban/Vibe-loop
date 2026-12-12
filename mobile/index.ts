import React, { useEffect, useState } from 'react';
import { registerRootComponent } from 'expo';
import './src/lib/installRandom';   // first: encryption, vault and backup need it
import './src/lib/crash';   // ENT-2: report uncaught errors to /client-errors
import { loadAppliedTheme, applyTheme } from './src/theme/applyTheme';
import { loadSkyline, skylineTheme, skylineSoftInk } from './src/theme/skylineTheme';
import { SKY_TYPE, skylineType } from './src/theme/skyline';
import { loadSkyFonts, wearSkyFonts } from './src/theme/skylineFonts';
import { C, T } from './src/theme/tokens';
import { CC } from './src/chat/theme';
import { dressed, loadDesign } from './src/theme/designs';
import { loadAppearance, applyAppearance, loadA11y, applyA11y, loadFont, isDark } from './src/theme/appearance';

// Set by the Ads build alongside APP_VARIANT=ads (app.config.js); unset = the VibeLoop app.
const ADS = process.env.EXPO_PUBLIC_APP_VARIANT === 'ads';

// Boot: apply the last server theme to the design tokens BEFORE any screen module (and its StyleSheets) loads.
function Boot() {
  const [App, setApp] = useState<React.ComponentType | null>(null);
  useEffect(() => { Promise.all([loadAppliedTheme(), loadAppearance(), loadA11y(), loadDesign(), loadFont(), loadSkyline().then(async on => { if (on) await loadSkyFonts(); return on; })]).then(([t, m, a, , , sky]) => {   // R190: Skyline's fonts load before the first screen
    if (sky) { applyTheme(skylineTheme()); applyAppearance(m); skylineSoftInk(C, CC, { social: isDark('social'), chat: isDark('chat') }); wearSkyFonts(T, require('./src/chat/ui').ct); skylineType(T, SKY_TYPE as any); }   // R190 Skyline (switch ON): its colours for every screen
    else { applyTheme(dressed(t)); applyAppearance(m); }
    applyA11y(a); setApp(() => (ADS ? require('./src/ads/AdsRoot') : require('./App')).default);
    // R90: Black needs features.amoledTheme; when the loaded server config has it off, fall back to Dark (reloads once).
    const { useConfig } = require('./src/lib/config'); const { blackFallback, appearanceMode, setAppearance, allowFont } = require('./src/theme/appearance');
    const check = (st: any) => { const f = st.loadedAt ? st.cfg?.features : null; if (f) allowFont(f.fontChoice === true); const so = blackFallback(appearanceMode('social'), f), ch = blackFallback(appearanceMode('chat'), f); if (so || ch) setAppearance({ ...(so ? { social: so } : {}), ...(ch ? { chat: ch } : {}) }); };   // per module (APPEAR-2)
    check(useConfig.getState()); useConfig.subscribe(check); }); }, []);
  return App ? React.createElement(App) : null;
}
registerRootComponent(Boot);
