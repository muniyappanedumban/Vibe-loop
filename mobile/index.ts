import React, { useEffect, useState } from 'react';
import { registerRootComponent } from 'expo';
import './src/lib/crash';   // ENT-2: report uncaught errors to /client-errors
import { loadAppliedTheme, applyTheme } from './src/theme/applyTheme';
import { dressed, loadDesign } from './src/theme/designs';
import { loadAppearance, applyAppearance, loadA11y, applyA11y } from './src/theme/appearance';

// Boot: apply the last server theme to the design tokens BEFORE any screen module (and its StyleSheets) loads.
function Boot() {
  const [App, setApp] = useState<React.ComponentType | null>(null);
  useEffect(() => { Promise.all([loadAppliedTheme(), loadAppearance(), loadA11y(), loadDesign()]).then(([t, m, a]) => { applyTheme(dressed(t)); applyAppearance(m); applyA11y(a); setApp(() => require('./App').default); }); }, []);
  return App ? React.createElement(App) : null;
}
registerRootComponent(Boot);
