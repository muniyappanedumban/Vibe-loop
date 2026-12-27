/* Collapsible sections (owner 30 Nov): per screen and section, whether it shows and whether it starts open.
   Stored in the config layer as `sections` = { [screen]: { [id]: { shown?, open? } } }. The person's own open/closed choice
   on their device still wins over "starts open". Sections that hold Report, Block, child safety, Delete account, or a
   person's own privacy, devices or sign-out controls can never be hidden: this page doesn't offer it, the server refuses it
   and the app ignores it. Hiding only removes the app's entry point (routes still work); it is not a security boundary. */
import { useState } from 'react';
import { KIT } from '../App';
import { SECTION_CATALOG, SECTION_MOVES, SECTION_NAMES } from './sectionsCatalog';
import { useApi } from '../api';
import { codeWord } from '../plainWords';
import { TurnOn } from '../TurnOn';
import { asBuilt, cleanOwn, inOrder, moved, MOST_OWN, newOwnId, numbered, ownProblem, OWN_ID, type Entry, type Own, type Words } from '../sectionOrder';

// Same rule as mobile/src/lib/sectionsOpen.ts and backend/app/sections_cfg.py (backend test keeps those two equal).
const SAFETY_SECTIONS: Record<string, string[]> = {
  Settings: ['account-security', 'privacy-data'], Trust: ['accounts', 'report-hub'], PrivacyDashboard: ['your-controls'],
  HushSettings: ['account', 'vibe-check', 'more'], ChatMe: ['privacy', 'accounts'], EditProfile: ['lastseen'], ChatInfo: ['controls'], HushCalls: ['who-can-call'],
  SettingsHub: ['settings', 'help-safety'],
};
const SAFETY_WORDS = /report|block|child|safety|delete|privacy|device|security|sign|account|who-can|guard/i;
export const isSafety = (screen: string, id: string) => (SAFETY_SECTIONS[screen] ?? []).includes(id) || SAFETY_WORDS.test(id);
const NAME = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;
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
  const [q, setQ] = useState(''); const [ns, setNs] = useState(''); const [ni, setNi] = useState(''); const [edit, setEdit] = useState<{ screen: string; id: string; own: Own } | null>(null);
  return <Gate rs={e.rs}>{() => {
    const mine: Record<string, Record<string, Entry>> = e.draft.sections ?? {};
    const eff: Record<string, Record<string, Entry>> = cfgMerge({ sections: {} }, cfgMerge({ sections: e.inherited.sections ?? {} }, { sections: mine })).sections ?? {};
    const screens = [...new Set([...Object.keys(SECTION_CATALOG), ...Object.keys(eff)])].sort();
    const t = q.trim().toLowerCase();
    const setE = (screen: string, id: string, k: 'shown' | 'open' | 'forced', v: Tri) => e.upd(d => {
      const s = { ...(d.sections ?? {}) }; const sc = { ...(s[screen] ?? {}) }; const en: Entry = { ...(sc[id] ?? {}) };
      if (v === 'inherit') delete en[k]; else en[k] = v === 'yes';
      if (Object.keys(en).length) sc[id] = en; else delete sc[id];
      if (Object.keys(sc).length) s[screen] = sc; else delete s[screen];
      if (Object.keys(s).length) d.sections = s; else delete d.sections;
    });
    const put = (screen: string, next: Record<string, Entry>) => e.upd(d => { const all = { ...(d.sections ?? {}) }; if (Object.keys(next).length) all[screen] = next; else delete all[screen]; if (Object.keys(all).length) d.sections = all; else delete d.sections; });
    const builds = (e.draft.features?.sectionsBuild ?? e.inherited.features?.sectionsBuild) === true;
    const isForced = (screen: string, id: string) => (mine[screen]?.[id]?.forced ?? eff[screen]?.[id]?.forced) === true;
    const sel = (screen: string, id: string, k: 'shown' | 'open' | 'forced', label: string, safe: boolean) => <select aria-label={`${screen} ${id} ${label}`}
      disabled={e.isLang || (k !== 'forced' && isForced(screen, id))} title={k !== 'forced' && isForced(screen, id) ? 'Forced: always shown and open' : undefined} value={tri(mine[screen]?.[id]?.[k])}
      onChange={ev => setE(screen, id, k, ev.target.value as Tri)}>
      <option value="inherit">{label}: normal{eff[screen]?.[id]?.[k] !== undefined ? ` (${eff[screen][id][k] ? 'yes' : 'no'})` : ' (as built)'}</option>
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
        {builds ? null : <TurnOn k="sectionsBuild" title="Moving sections and own sections" />}
        <p className="muted small">Move a section with the arrows, or add your own with words and a button to a page from Page Studio. Another name, sign, rules or open hours: <a href="#/simpleplaces">Rules and names of modules</a>.</p>
        {e.isLang && <p className="note">A language can't change sections. Pick everyone, a zone or a creator tier above.</p>}
        {screens.map(screen => {
          const cat = SECTION_CATALOG[screen] ?? [], hit = (id: string) => !t || `${screen} ${id} ${SECTION_NAMES[`${screen}.${id}`] ?? ''} ${eff[screen]?.[id]?.own?.title.en ?? ''}`.toLowerCase().includes(t);
          const built = cat.filter(id => SECTION_MOVES.includes(`${screen}.${id}`)), order = inOrder(built, eff[screen] ?? {});      // what has a place, as people see it
          const ids = [...new Set([...order, ...cat, ...Object.keys(eff[screen] ?? {})])].filter(hit); if (!ids.length) return null;
          const step = (id: string, by: 1 | -1) => put(screen, numbered(moved(order, id, by), mine[screen] ?? {})), owns = order.filter(id => OWN_ID.test(id)).length;
          return <div key={screen} className="mb"><b>{codeWord(screen)}</b> <small className="muted">{screen}</small>
            {ids.map(id => { const safe = isSafety(screen, id), own = eff[screen]?.[id]?.own, at = order.indexOf(id), name = own?.title.en ?? SECTION_NAMES[`${screen}.${id}`] ?? codeWord(id); return <div key={id} className="frow" style={{ flexWrap: 'wrap' }}><div className="grow">{name} {own ? <Pill tone="violet">own section</Pill> : null} {safe ? <Pill tone="amber">safety · always shown</Pill> : null}
              {mine[screen]?.[id] && !own ? <Pill tone="violet">changed here</Pill> : null}</div>
              {at >= 0 && order.length > 1 ? <span className="row"><button className="iconbtn sm" aria-label={`Move ${name} up`} disabled={e.isLang || at === 0} onClick={() => step(id, -1)}>↑</button><button className="iconbtn sm" aria-label={`Move ${name} down`} disabled={e.isLang || at === order.length - 1} onClick={() => step(id, 1)}>↓</button></span> : null}
              {sel(screen, id, 'shown', 'Shown', safe)}{sel(screen, id, 'open', 'Starts open', safe)}{sel(screen, id, 'forced', 'Forced', safe)}
              {own ? <><button className="btn sm ghost" disabled={e.isLang} onClick={() => setEdit({ screen, id, own })}>Change</button>{mine[screen]?.[id]?.own ? <button className="btn sm ghost" onClick={() => { const { [id]: _, ...rest } = mine[screen]!; void _; put(screen, rest); }}>Take out</button> : null}</> : null}</div>; })}
            {built.length ? <div className="row"><button className="btn sm ghost" disabled={e.isLang || owns >= MOST_OWN} onClick={() => setEdit({ screen, id: newOwnId(Object.keys(eff[screen] ?? {})), own: { title: {}, text: {} } })}>Add a section to {codeWord(screen)}</button>
              {built.some(id => mine[screen]?.[id]?.pos) ? <button className="btn sm ghost" onClick={() => put(screen, asBuilt(mine[screen]!))}>Order as built</button> : null}</div> : null}
            {edit?.screen === screen ? <OwnForm key={edit.id} at={edit.own} close={() => setEdit(null)} save={o => { const m = { ...(mine[screen] ?? {}) }; const had = eff[screen]?.[edit.id]; m[edit.id] = { ...(m[edit.id] ?? {}), own: o, pos: had?.pos ?? 99 }; put(screen, had ? m : numbered([...order, edit.id], m)); setEdit(null); }} /> : null}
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

const LANG: [keyof Words, string][] = [['en', 'English'], ['ta', 'Tamil'], ['hi', 'Hindi']];
/** Words and a button of an own section. Another language is optional: the English words stand in for it. */
function OwnForm({ at, save, close }: { at: Own; save: (o: Own) => void; close: () => void }) {
  const [o, setO] = useState(at); const pages = useApi<{ slug: string; title: string; published: boolean }[]>('/admin/pages'), problem = ownProblem(o);
  const box = (k: 'title' | 'text' | 'button', name: string, most: number) => LANG.map(([l, lang]) => <label key={k + l} className="small">{name}, {lang}{k === 'text' ? <textarea rows={2} maxLength={most} value={o.text[l] ?? ''} onChange={ev => setO({ ...o, text: { ...o.text, [l]: ev.target.value } })} /> : <input maxLength={most} value={o[k]?.[l] ?? ''} onChange={ev => setO({ ...o, [k]: { ...o[k], [l]: ev.target.value } })} />}</label>);
  return <div className="mt" role="group" aria-label="Own section" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 8 }}>{box('title', 'Title', 60)}{box('text', 'Words', 600)}
    <label className="small">Button opens<select value={o.page ?? ''} onChange={ev => setO({ ...o, page: ev.target.value || undefined })}><option value="">No button</option>{(pages.data ?? []).filter(p => p.published || p.slug === o.page).map(p => <option key={p.slug} value={p.slug}>{p.title}</option>)}</select></label>{o.page ? box('button', 'Button', 40) : null}
    <div className="row"><button className="btn sm prism" disabled={!!problem} onClick={() => save(cleanOwn(o))}>Put it in the page</button><button className="btn sm ghost" onClick={close}>Cancel</button>{problem ? <span className="small">{problem}</span> : <span className="small muted">It counts after Save.</span>}</div></div>;
}
