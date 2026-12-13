/* Collapsible sections (owner 30 Nov): per screen and section, whether it shows and whether it starts open.
   Stored in the config layer as `sections` = { [screen]: { [id]: { shown?, open? } } }. The person's own open/closed choice
   on their device still wins over "starts open". Sections that hold Report, Block, child safety, Delete account, or a
   person's own privacy, devices or sign-out controls can never be hidden: this page doesn't offer it, the server refuses it
   and the app ignores it. Hiding only removes the app's entry point (routes still work); it is not a security boundary. */
import { useState } from 'react';
import { KIT } from '../App';
import { SECTION_CATALOG } from './sectionsCatalog';

// Same rule as mobile/src/lib/sectionsOpen.ts and backend/app/sections_cfg.py (backend test keeps those two equal).
const SAFETY_SECTIONS: Record<string, string[]> = {
  Settings: ['account-security', 'privacy-data'], Trust: ['accounts', 'report-hub'], PrivacyDashboard: ['your-controls'],
  HushSettings: ['account', 'vibe-check', 'more'], ChatMe: ['privacy', 'accounts'], EditProfile: ['lastseen'], ChatInfo: ['controls'], HushCalls: ['who-can-call'],
  SettingsHub: ['settings', 'help-safety'],
};
const SAFETY_WORDS = /report|block|child|safety|delete|privacy|device|security|sign|account|who-can|guard/i;
export const isSafety = (screen: string, id: string) => (SAFETY_SECTIONS[screen] ?? []).includes(id) || SAFETY_WORDS.test(id);
const NAME = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;
type Entry = { shown?: boolean; open?: boolean; forced?: boolean };   // forced (owner R26): always shown and open, the person can't fold it
type Tri = 'inherit' | 'yes' | 'no';
const tri = (v: boolean | undefined): Tri => (v === undefined ? 'inherit' : v ? 'yes' : 'no');

/** The compose-tray tools, same ids as mobile/src/chat/trayTools.ts (screen AttachSheet). */
export const TRAY_TOOLS: [string, string, string][] = [   // id, the title the app shows, what else must be on
  ['media', 'Photos, GIFs and files', ''], ['send-as', 'Send as', ''], ['stickers', 'My stickers', 'Also needs the stickers switch'],
  ['moji-favs', 'Favourite Mojis', 'Also needs the favourite Mojis switch'], ['date', 'Share a date', 'Also needs the My plans switch'],
  ['share', 'Share', ''], ['fun', 'Fun', ''], ['later', 'Future Drop', ''],
];
export function SectionsPage() {
  const { useLayerEditor, LayerBar, Gate, Card, Pill, Search, cfgMerge, Toggle } = KIT;
  const e = useLayerEditor();
  const [q, setQ] = useState(''); const [ns, setNs] = useState(''); const [ni, setNi] = useState('');
  return <Gate rs={e.rs}>{() => {
    const mine: Record<string, Record<string, Entry>> = e.draft.sections ?? {};
    const eff: Record<string, Record<string, Entry>> = cfgMerge({ sections: {} }, cfgMerge({ sections: e.inherited.sections ?? {} }, { sections: mine })).sections ?? {};
    const screens = [...new Set([...Object.keys(SECTION_CATALOG), ...Object.keys(eff)])].sort();
    const t = q.trim().toLowerCase();
    const setE = (screen: string, id: string, k: keyof Entry, v: Tri) => e.upd(d => {
      const s = { ...(d.sections ?? {}) }; const sc = { ...(s[screen] ?? {}) }; const en: Entry = { ...(sc[id] ?? {}) };
      if (v === 'inherit') delete en[k]; else en[k] = v === 'yes';
      if (Object.keys(en).length) sc[id] = en; else delete sc[id];
      if (Object.keys(sc).length) s[screen] = sc; else delete s[screen];
      if (Object.keys(s).length) d.sections = s; else delete d.sections;
    });
    const isForced = (screen: string, id: string) => (mine[screen]?.[id]?.forced ?? eff[screen]?.[id]?.forced) === true;
    const sel = (screen: string, id: string, k: keyof Entry, label: string, safe: boolean) => <select aria-label={`${screen} ${id} ${label}`}
      disabled={e.isLang || (k !== 'forced' && isForced(screen, id))} title={k !== 'forced' && isForced(screen, id) ? 'Forced: always shown and open' : undefined} value={tri(mine[screen]?.[id]?.[k])}
      onChange={ev => setE(screen, id, k, ev.target.value as Tri)}>
      <option value="inherit">{label}: normal{eff[screen]?.[id]?.[k] !== undefined ? ` (${eff[screen][id][k] ? 'yes' : 'no'})` : ' (as the app is built)'}</option>
      <option value="yes">{label}: yes</option>{k === 'shown' && safe ? null : <option value="no">{label}: no</option>}</select>;
    const okNew = NAME.test(ns) && NAME.test(ni);
    return <>
      <LayerBar e={e} note="Which collapsible sections show on each app screen, and which start open. A person's own open/closed choice on their phone still wins. Sections with Report, Block, child safety or Delete account can't be hidden." />
      <Card title="Message tray tools (Hush chat)">
        <p className="muted small">The tools a person sees when they open the tray beside the message box. OFF hides the tool for everyone in the group chosen above. A person can also hide a tool for themselves in the app.</p>
        <table><thead><tr><th>Tool</th><th>Note</th><th>Shown</th></tr></thead><tbody>{TRAY_TOOLS.map(([id, name, what]) => { const on = eff.AttachSheet?.[id]?.shown !== false;
          return <tr key={id}><td><b>{name}</b></td><td className="muted">{what}</td><td><Toggle on={on} disabled={e.isLang} label={`Show ${name} in the message tray`} onClick={() => setE('AttachSheet', id, 'shown', on ? 'no' : (e.inherited.sections?.AttachSheet?.[id]?.shown === false ? 'yes' : 'inherit'))} /></td></tr>; })}</tbody></table>
      </Card>
      <Card title="Sections" extra={<Search v={q} set={setQ} ph="Filter screens or sections…" />}>
        {e.isLang && <p className="note">A language can't change sections. Pick everyone, a zone or a creator tier above.</p>}
        {screens.map(screen => {
          const ids = [...new Set([...(SECTION_CATALOG[screen] ?? []), ...Object.keys(eff[screen] ?? {})])].filter(id => !t || (screen + ' ' + id).toLowerCase().includes(t));
          if (!ids.length) return null;
          return <div key={screen} className="mb"><b>{screen}</b>
            {ids.map(id => { const safe = isSafety(screen, id); return <div key={id} className="frow"><div className="grow"><code>{id}</code> {safe ? <Pill tone="amber">safety · always shown</Pill> : null}
              {mine[screen]?.[id] ? <Pill tone="violet">changed here</Pill> : null}</div>
              {sel(screen, id, 'shown', 'Shown', safe)}{sel(screen, id, 'open', 'Starts open', safe)}{sel(screen, id, 'forced', 'Forced', safe)}</div>; })}
          </div>;
        })}
        <form className="row mt" onSubmit={ev => { ev.preventDefault(); if (okNew) { setE(ns, ni, 'open', 'yes'); setNs(''); setNi(''); } }}>
          <input placeholder="Screen, e.g. EditProfile" value={ns} onChange={ev => setNs(ev.target.value.trim())} maxLength={64} aria-label="Screen" />
          <input placeholder="Section id, e.g. state" value={ni} onChange={ev => setNi(ev.target.value.trim())} maxLength={64} aria-label="Section id" />
          <button className="btn sm ghost" disabled={!okNew || e.isLang}>Add a section not listed</button></form>
      </Card>
    </>;
  }}</Gate>;
}
