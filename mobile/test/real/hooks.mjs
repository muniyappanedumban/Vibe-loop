// Runs the REAL stores (useChat, sync, outbox, api …) under node: only the phone's own modules are replaced (phone.mjs). Nothing goes on the network.
import { registerHooks, createRequire } from 'node:module';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const ts = createRequire(import.meta.url)('typescript');
const here = new URL('./phone.mjs', import.meta.url).href;
const PHONE = /^(react-native$|react$|react-native-|@react-native-async-storage|@react-native-community|@react-navigation|expo-|expo$)/;
registerHooks({
  resolve(spec, ctx, next) {
    if (PHONE.test(spec) && !/node_modules/.test(ctx.parentURL ?? '') || spec === 'react') return { url: here, shortCircuit: true };
    if (spec.startsWith('.') && /\/src\//.test(ctx.parentURL ?? '')) {
      if (/\/(components|screens|theme)\//.test(spec) && !/\/appearanceRules$/.test(spec)) return { url: here, shortCircuit: true };
      for (const e of ['.ts', '/index.ts']) { const u = new URL(spec + e, ctx.parentURL); if (existsSync(fileURLToPath(u))) return { url: u.href, shortCircuit: true, format: 'commonjs' }; }
      if (existsSync(fileURLToPath(new URL(spec + '.tsx', ctx.parentURL)))) return { url: here, shortCircuit: true };
    }
    return next(spec, ctx);
  },
  load(url, ctx, next) {
    if (!/\/src\/.*\.ts$/.test(url)) return next(url, ctx);
    const js = ts.transpileModule(readFileSync(fileURLToPath(url), 'utf8'), { compilerOptions: { module: 'CommonJS', target: 'ES2022', esModuleInterop: true } }).outputText;
    return { format: 'commonjs', source: js, shortCircuit: true };
  },
});
