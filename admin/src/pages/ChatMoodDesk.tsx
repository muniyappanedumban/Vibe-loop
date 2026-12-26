/* Chat moods and effects (owner 26 Dec, "LoopVib Chat — Effects Engine" and the "social engines" page; features.chatMoodSet, chatSendFx,
   chatRoomMood and chatMagicWords, all OFF). One page for the LoopVib mood set: the four switches, which moods, shades and patterns are live
   ("N of 5,376 mood emoji are live"), the ONE list of 37 send effects in three groups (each OFF until switched on here) and how often each was
   used, the magic words, the standard emoji groups, the icon style and where it shows. One Save; the server
   checks and audits every change (PUT /admin/chat-moods). The pictures are drawn with the same engine as the app (moodSet.ts, a copy of
   mobile/src/lib/moodSet.ts kept identical by a test). Reports and announcements stay on their own pages: linked, not copied. */
import { Fragment, useCallback, useEffect, useMemo, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { cleanGates, EFFECT_IDS, EFFECTS, FX_GROUPS, FX_TEXT, fxPic, home, liveCount, MAGIC_MAX, MOOD_COUNT, MOODS, moodSvg, SHADES, swatchSvg, type EffectId, type MagicRow, type MoodGates } from '../moodSet';

type Got = { switches: Record<string, boolean>; parentOn: boolean; gates: MoodGates; lists: { moods: string[]; shades: string[]; patterns: string[]; icons: string[]; effects: string[]; std: Record<string, number> };
  counts: { moods: number; icons: number; live: number; standard: number }; usage: Record<string, number>; days: number };
const SWITCHES: [string, string, string][] = [
  ['chatMoodSet', 'Mood emoji in chats', 'Mood emoji inside messages, big when sent alone, as reactions, and the picker tabs (Mood emoji, Icons, Standard emoji).'],
  ['chatSendFx', 'Send effects', 'People can send a message with an effect. The server refuses an effect that is switched off.'],
  ['chatRoomMood', 'Chat mood', 'Each person can colour one chat for themselves: bubbles, wallpaper and the picture at the top.'],
  ['chatMagicWords', 'Magic words', 'A phrase from the list below in a new message plays its effect full screen. Works only while Send effects is on.'],
];
const GROUP_WORDS: Record<string, [string, string]> = { arrive: ['Arrive', 'How the message comes in'], play: ['Play', 'What it does once it is there'],
  hide: ['Hide', 'Hidden until they open it with a gesture, a tap or the screen reader. Hidden, not extra private: kept like any other message.'] };
const LANGS = ['any', 'en', 'ta', 'hi', 'te', 'kn', 'ml', 'bn', 'mr', 'gu', 'pa', 'ur', 'or'];
const pic = (svg: string) => `data:image/svg+xml,${encodeURIComponent(svg)}`;
const flip = (l: string[], k: string) => (l.includes(k) ? l.filter(x => x !== k) : [...l, k]);
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
/** Hover for this page only (admin toggle row: a nudge; stat card: a lift); none with reduced motion. */
const CSS = `.cmd-row{transition:transform .18s cubic-bezier(.2,.9,.25,1),border-color .18s}.cmd-row:hover{transform:translateX(3px);border-color:#8b5cf6}
.cmd-kpi .kpi{transition:transform .18s cubic-bezier(.2,.9,.25,1),box-shadow .18s}.cmd-kpi .kpi:hover{transform:translateY(-3px);box-shadow:0 8px 20px rgba(0,0,0,.08)}
.cmd-tile{transition:transform .15s cubic-bezier(.2,.9,.25,1)}.cmd-tile:hover{transform:scale(1.12)}
@media (prefers-reduced-motion:reduce){.cmd-row,.cmd-kpi .kpi,.cmd-tile{transition:none!important;transform:none!important}}`;

export function ChatMoodDesk() {
  const { Card, Toggle, Kpi } = KIT;
  const [got, setGot] = useState<Got | null>(null); const [g, setG] = useState<MoodGates | null>(null); const [sw, setSw] = useState<Record<string, boolean>>({});
  const [why, setWhy] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try { const r = await api<Got>('/admin/chat-moods'); setGot(r); setG(cleanGates(r.gates)); setSw(r.switches); }
    catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const live = useMemo(() => (g ? liveCount(g) : 0), [g]);
  const dirty = !!got && !!g && (JSON.stringify(g) !== JSON.stringify(cleanGates(got.gates)) || SWITCHES.some(([k]) => sw[k] !== got.switches[k]));
  if (!got || !g) return <Card title="Chat moods and effects"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const set = (p: Partial<MoodGates>) => setG({ ...g, ...p });
  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      const changed = Object.fromEntries(SWITCHES.filter(([k]) => sw[k] !== got.switches[k]).map(([k]) => [k, sw[k]]));
      const r = await api<{ ok?: boolean; live?: number; message?: string; detail?: string }>('/admin/chat-moods', { method: 'PUT', body: { gates: g, switches: changed, why: why.trim() } });
      if (r && r.ok === false) setMsg(r.message ?? r.detail ?? 'Waiting for a second admin to approve.'); else { setWhy(''); await load(); setMsg(`Saved. ${(r?.live ?? live).toLocaleString('en-IN')} of ${MOOD_COUNT.toLocaleString('en-IN')} mood emoji are live.`); }
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const effOn = g.effectsOn.length;
  const setMagic = (k: number, p: Partial<MagicRow>) => set({ magic: g.magic.map((r, j) => (j === k ? { ...r, ...p } : r)) });
  const fxOptions = EFFECT_IDS.filter(f => EFFECTS[f].group !== 'hide');
  return <div className="grid" id="chat-moods">
    <style>{CSS}</style>
    <Card title="Chat moods and effects">
      <p className="muted small">LoopVib's own emoji set: 24 moods × 16 shades × 14 patterns = 5,376 mood emoji, and 34 chat icons in the same shades and patterns (7,616). Messages keep them as short text, so nothing breaks when one is switched off: it shows as its name.</p>
      {!got.parentOn ? <p className="small" role="note"><strong>The emoji keyboard (above) is off.</strong> These switches only work while it is on.</p> : null}
      <div className="row cmd-kpi" style={{ flexWrap: 'wrap', gap: 12 }}>
        <Kpi label="Mood emoji live" value={`${live.toLocaleString('en-IN')} of ${MOOD_COUNT.toLocaleString('en-IN')}`} sub={`${got.lists.moods.length - g.moodsOff.length} moods × ${got.lists.shades.length - g.shadesOff.length} shades × ${got.lists.patterns.length - g.patternsOff.length} patterns`} />
        <Kpi label="Chat icons" value={got.counts.icons.toLocaleString('en-IN')} sub={g.iconStyle === 'room' ? 'Coloured by the chat mood' : 'Each in its own shade'} />
        <Kpi label="Standard emoji" value={(got.counts.standard - Object.entries(got.lists.std).filter(([k]) => g.stdOff.includes(k)).reduce((a, [, n]) => a + n, 0)).toLocaleString('en-IN')} sub={`of ${got.counts.standard.toLocaleString('en-IN')}`} />
        <Kpi label="Effects on" value={`${effOn} of ${EFFECT_IDS.length}`} />
      </div>
      <fieldset disabled={busy} style={{ border: 0, padding: 0 }}>
        {SWITCHES.map(([k, name, words]) => <Fragment key={k}><div className="cmd-row" style={{ border: '1px solid transparent', borderRadius: 10, padding: '6px 8px' }}>
          <Toggle label={name} on={!!sw[k]} onClick={() => setSw({ ...sw, [k]: !sw[k] })} /> <strong>{name}</strong> <span className="muted small">{words}</span></div>
          {k === 'chatMoodSet' ? <p className="small muted" style={{ margin: '0 8px 6px 52px' }}>People on an older app see the short text (:joy-mango-dots:) until they update, so switch this on after most people have the new app.</p> : null}</Fragment>)}
      </fieldset>
    </Card>

    <Card title="Moods" extra={<span className="small muted">{got.lists.moods.length - g.moodsOff.length} of {got.lists.moods.length} on · tap to switch one</span>}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>{got.lists.moods.map(m => { const on = !g.moodsOff.includes(m); return (
        <button key={m} type="button" className="btn ghost cmd-tile" aria-pressed={on} disabled={busy} onClick={() => set({ moodsOff: flip(g.moodsOff, m) })} title={MOODS[m]?.[0] ?? m}
          style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 2, padding: 6, width: 84, opacity: on ? 1 : 0.35 }}>
          <img alt="" width={40} height={40} src={pic(moodSvg(home(m)))} /><span className="small">{MOODS[m]?.[0] ?? m}</span><span className="small muted">{on ? 'On' : 'Off'}</span></button>); })}</div>
    </Card>

    <Card title="Shades and patterns" extra={<span className="small muted">Any mood works in any shade and pattern</span>}>
      <p className="small"><strong>Shades</strong> ({got.lists.shades.length - g.shadesOff.length} of {got.lists.shades.length} on)</p>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>{got.lists.shades.map(s => { const on = !g.shadesOff.includes(s); return (
        <button key={s} type="button" className="btn ghost cmd-tile" aria-pressed={on} aria-label={`Shade ${s}, ${on ? 'on' : 'off'}`} disabled={busy} onClick={() => set({ shadesOff: flip(g.shadesOff, s) })}
          style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '4px 8px', opacity: on ? 1 : 0.35 }}>
          <span aria-hidden style={{ width: 20, height: 20, borderRadius: 10, background: SHADES[s]?.[1], border: `3px solid ${SHADES[s]?.[2]}` }} /><span className="small">{cap(s)}</span></button>); })}</div>
      <p className="small" style={{ marginTop: 12 }}><strong>Patterns</strong> ({got.lists.patterns.length - g.patternsOff.length} of {got.lists.patterns.length} on)</p>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>{got.lists.patterns.map(p => { const on = !g.patternsOff.includes(p); return (
        <button key={p} type="button" className="btn ghost cmd-tile" aria-pressed={on} aria-label={`Pattern ${p}, ${on ? 'on' : 'off'}`} disabled={busy} onClick={() => set({ patternsOff: flip(g.patternsOff, p) })}
          style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '4px 8px', opacity: on ? 1 : 0.35 }}>
          <img alt="" width={24} height={24} style={{ borderRadius: 6 }} src={pic(swatchSvg('ocean', p))} /><span className="small">{cap(p)}</span></button>); })}</div>
    </Card>

    <Card title="Send effects" extra={<span className="small muted">{effOn} of {EFFECT_IDS.length} on · each is off until you switch it on · used in the last {got.days} days, counted from messages</span>}>
      {FX_GROUPS.map(gr => <div key={gr} style={{ marginBottom: 10 }}>
        <p className="small" style={{ margin: '6px 0' }}><strong>{GROUP_WORDS[gr][0]}</strong> <span className="muted">{GROUP_WORDS[gr][1]}</span></p>
        {EFFECT_IDS.filter(k => EFFECTS[k].group === gr).map(k => { const on = g.effectsOn.includes(k); return <div key={k} className="cmd-row" style={{ display: 'flex', alignItems: 'center', gap: 10, border: '1px solid transparent', borderRadius: 10, padding: '4px 8px' }}>
          <Toggle label={`Effect ${FX_TEXT[k][0]}`} on={on} disabled={busy} onClick={() => set({ effectsOn: flip(g.effectsOn, k) })} />
          <img alt="" width={24} height={24} src={pic(moodSvg(fxPic(k, g.iconStyle)))} /><strong style={{ minWidth: 110 }}>{FX_TEXT[k][0]}</strong>
          <span className="muted small" style={{ flex: 1 }}>{FX_TEXT[k][1]}</span><span className="small">{(got.usage[k] ?? 0).toLocaleString('en-IN')} sent</span></div>; })}
      </div>)}
      <div className="cmd-row" style={{ border: '1px solid transparent', borderRadius: 10, padding: '6px 8px', marginTop: 8 }}>
        <Toggle label="Falling mood emoji" on={g.particles} disabled={busy} onClick={() => set({ particles: !g.particles })} /> <strong>Falling mood emoji</strong> <span className="muted small">With an effect and on a new reaction. Never with Reduce Motion, low battery or a slow phone; at most 24 at once on a phone.</span></div>
    </Card>

    <Card title="Magic words" extra={<span className="small muted">{g.magic.filter(r => r.on).length} of {g.magic.length} on · switch: Magic words</span>}>
      <p className="muted small">A phrase in a new message plays its effect full screen, with the same player as a sent effect. Whole words, any capital letters; it plays on arrival only, once per message, never for old messages when scrolling, and never inside a hidden message until it is opened. A message sent with its own effect plays that one instead. The effect itself must be on above. Language is your label for the list.</p>
      {g.magic.length ? <table className="table small"><thead><tr><th>On</th><th>Phrase</th><th>Language</th><th>Effect</th><th /></tr></thead><tbody>
        {g.magic.map((r, k) => <tr key={k}>
          <td><Toggle label={`Magic word ${r.phrase}`} on={r.on} disabled={busy} onClick={() => setMagic(k, { on: !r.on })} /></td>
          <td><input aria-label="Phrase" value={r.phrase} maxLength={40} disabled={busy} onChange={e => setMagic(k, { phrase: e.target.value })} /></td>
          <td><select aria-label="Language" value={r.lang} disabled={busy} onChange={e => setMagic(k, { lang: e.target.value })}>{(LANGS.includes(r.lang) ? LANGS : [r.lang, ...LANGS]).map(l => <option key={l} value={l}>{l}</option>)}</select></td>
          <td><select aria-label="Effect" value={r.fx} disabled={busy} onChange={e => setMagic(k, { fx: e.target.value as EffectId })}>{fxOptions.map(f => <option key={f} value={f}>{FX_TEXT[f][0]}{g.effectsOn.includes(f) ? '' : ' (off)'}</option>)}</select></td>
          <td><button type="button" className="btn ghost" disabled={busy} onClick={() => set({ magic: g.magic.filter((_, j) => j !== k) })}>Remove</button></td>
        </tr>)}</tbody></table> : <p className="small muted">No magic words yet.</p>}
      <p><button type="button" className="btn ghost" disabled={busy || g.magic.length >= MAGIC_MAX} onClick={() => setG({ ...g, magic: [...g.magic, { phrase: '', lang: 'any', fx: 'pop', on: false }] })}>Add a phrase</button> <span className="small muted">Up to {MAGIC_MAX}. An empty phrase is dropped when saved.</span></p>
    </Card>

    <Card title="Where it shows">
      <div className="cmd-row" style={{ border: '1px solid transparent', borderRadius: 10, padding: '6px 8px' }}><Toggle label="Big emoji" on={g.jumbo} disabled={busy} onClick={() => set({ jumbo: !g.jumbo })} /> <strong>Big emoji</strong> <span className="muted small">1 to 3 emoji sent alone show big and moving.</span></div>
      {(['hush', 'glow', 'web'] as const).map(k => <div key={k} className="cmd-row" style={{ border: '1px solid transparent', borderRadius: 10, padding: '6px 8px' }}>
        <Toggle label={`Show in ${k}`} on={g.sides[k]} disabled={busy} onClick={() => set({ sides: { ...g.sides, [k]: !g.sides[k] } })} /> <strong>{k === 'hush' ? 'Hush chats' : k === 'glow' ? 'Glow comments' : 'Web app'}</strong>
        <span className="muted small">{k === 'web' ? ' Also inside the web app (otherwise only in the phone app).' : ''}</span></div>)}
      <p className="small" style={{ marginTop: 8 }}><label>Chat icons <select value={g.iconStyle} disabled={busy} onChange={e => set({ iconStyle: e.target.value === 'room' ? 'room' : 'own' })}>
        <option value="own">Each icon in its own shade and pattern</option><option value="room">In the shade of the person's chat mood</option></select></label></p>
    </Card>

    <Card title="Standard emoji groups" extra={<span className="small muted">The Standard emoji tab of the picker</span>}>
      {Object.entries(got.lists.std).map(([k, n]) => { const on = !g.stdOff.includes(k); return <div key={k} className="cmd-row" style={{ display: 'flex', alignItems: 'center', gap: 10, border: '1px solid transparent', borderRadius: 10, padding: '4px 8px' }}>
        <Toggle label={`Group ${k}`} on={on} disabled={busy} onClick={() => set({ stdOff: flip(g.stdOff, k) })} /><strong style={{ flex: 1 }}>{k}</strong><span className="small muted">{n.toLocaleString('en-IN')} emoji</span></div>; })}
    </Card>

    <Card title="Save">
      <p><label className="small">Why (kept in the history) <input value={why} maxLength={300} onChange={e => setWhy(e.target.value)} style={{ width: '100%' }} /></label></p>
      <p><button type="button" className="btn" disabled={busy || !dirty} onClick={() => void save()}>{busy ? 'Saving…' : 'Save'}</button> {dirty ? <span className="small muted">Not saved yet</span> : null}</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <p className="muted small">Reported messages are handled in <a href="#/moderation">Reports to review</a>. To tell people about the new emoji, use <a href="#/announcements">Announcements</a>.</p>
    </Card>
  </div>;
}
