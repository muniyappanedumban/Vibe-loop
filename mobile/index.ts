import React, { useEffect, useState } from 'react';
import { registerRootComponent } from 'expo';
import './src/lib/crash';   // ENT-2: report uncaught errors to /client-errors
import { loadAppliedTheme, applyTheme } from './src/theme/applyTheme';
import { loadAppearance, applyAppearance } from './src/theme/appearance';

// Boot: apply the last server theme to the design tokens BEFORE any screen module (and its StyleSheets) loads.
function Boot() {
  const [App, setApp] = useState<React.ComponentType | null>(null);
  useEffect(() => { Promise.all([loadAppliedTheme(), loadAppearance()]).then(([t, m]) => { applyTheme(t); applyAppearance(m); setApp(() => require('./App').default); }); }, []);
  return App ? React.createElement(App) : null;
}
registerRootComponent(Boot);
