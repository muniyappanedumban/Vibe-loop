/* Add-ons desk: what staff can read, remove and set in the add-ons. One table here instead of twenty screens; each address is one the server has
   (test/addonDesk.test.ts checks every one). Hush add-ons have no list on purpose: staff act on a reported number and don't read private things. */
export type Row = Record<string, unknown>;
export type Field = { name: string; label: string; max: number; min: number; kind?: 'days' };
export type Section = {
  key: string; title: string; path: string; id: string; say: (r: Row) => string[];
  remove?: string;                                             // DELETE remove/{id}
  acts?: { label: string; action: string; when: (r: Row) => boolean }[]; actPath?: string;   // POST actPath/{id} {action}
  set?: { method: 'POST' | 'PUT'; path: string; keep?: string; fields: Field[]; label: string };   // keep: the field of the row that is sent along
};
const s = (v: unknown) => v === null || v === undefined ? '' : String(v);
const who = (v: unknown) => { const u = v as { handle?: string; name?: string } | null; return u?.handle ? s(u.handle) : ''; };
const n = (v: unknown, word: string) => `${Number(v ?? 0)} ${word}`;
const ANY = (p: string, title: string, key: string, say: Section['say'], more: Partial<Section> = {}): Section => ({ key, title, path: p, id: 'id', say, remove: p, ...more });

export const SECTIONS: Section[] = [
  { key: 'pulse', title: 'Reported area updates', path: 'b3/pulse/reports', id: 'id', say: r => [s(r.text), `${who(r.user)} · ${s(r.area)}`, (r.reports as Row[] ?? []).map(x => s(x.reason)).join(', ')], actPath: 'b3/pulse',
    acts: [{ label: 'Hide', action: 'hide', when: r => !r.hidden }, { label: 'Show again', action: 'restore', when: r => !!r.hidden }] },
  { key: 'deals', title: 'Reported local deals', path: 'b12/deals/reported', id: 'id', say: r => [`${s(r.shop)}: ${s(r.text)}`, `${who(r.user)} · ${s(r.area)}`, Object.entries(r.reasons as Row ?? {}).map(([k, v]) => `${k} ${s(v)}`).join(', ')], actPath: 'b12/deals',
    acts: [{ label: 'Show again', action: 'restore', when: r => !!r.hidden }, { label: 'Remove', action: 'remove', when: () => true }] },
  ANY('b13/questions', 'Questions', 'questions', r => [s(r.title), s(r.body), `${who(r.user)} · ${n(r.answers, 'answers')}`]),
  ANY('b13/guides', 'City guides', 'guides', r => [s(r.title), s(r.blurb), `${who(r.user)} · ${s(r.city)}`]),
  ANY('b13/needs', 'Help wanted', 'needs', r => [s(r.title), s(r.details), `${who(r.organiser)} · ${s(r.place)}`]),
  ANY('b10/relays', 'Story relays', 'relays', r => [s(r.title), s(r.lastLine), `${who(r.owner)} · ${n(r.count, 'lines')}`]),
  ANY('b10/polls', 'Polls', 'polls', r => [s(r.question), (r.options as string[] ?? []).join(' / '), `${who(r.creator)} · ${n(r.total, 'votes')}`]),
  { key: 'thanks', title: 'Thank-you notes', path: 'b5/thanks', id: 'id', say: r => [s(r.text), `${who(r.author)} to ${who(r.subject)}`], remove: 'b5/thanks' },
  ANY('b2/challenges', 'Challenges', 'challenges', r => [s(r.title), s(r.rules), `${r.ended ? 'Ended' : 'Running'} · ${n(r.entries, 'entries')}`],
    { set: { method: 'POST', path: 'b2/challenges', label: 'Start a challenge', fields: [{ name: 'title', label: 'Title', min: 3, max: 80 }, { name: 'rules', label: 'Rules', min: 3, max: 2000 }, { name: 'endsAt', label: 'Days it runs (1 to 30)', min: 1, max: 2, kind: 'days' }] } }),
  ANY('b2/spotlight', 'Fame (featured creators)', 'spotlight', r => [who(r.user), s(r.reason)], { set: { method: 'POST', path: 'b2/spotlight', label: 'Put someone on the wall', fields: [{ name: 'user', label: 'Username', min: 1, max: 60 }, { name: 'reason', label: 'Why', min: 3, max: 200 }] } }),
  ANY('b11/throwback', 'Throwback prompts', 'throwback', r => [s(r.text), `${s(r.week)}${r.open ? ' · open now' : ''} · ${n(r.entries, 'entries')}`], { set: { method: 'POST', path: 'b11/throwback', label: 'Set this week’s prompt', fields: [{ name: 'text', label: 'Prompt', min: 5, max: 140 }] } }),
  { key: 'photo', title: 'Weekly photo themes', path: 'b4/photo-prompt', id: 'week', say: r => [s(r.title) || 'No theme set', s(r.hint), `${s(r.week)}${r.current ? ' · this week' : ''} · ${n(r.entries, 'photos')}`],
    set: { method: 'PUT', path: 'b4/photo-prompt', keep: 'week', label: 'Set the theme', fields: [{ name: 'title', label: 'Theme', min: 3, max: 80 }, { name: 'hint', label: 'Hint (may be empty)', min: 0, max: 200 }] } },
  { key: 'words', title: 'Daily drawing words', path: 'b12/doodle-words', id: 'day', say: r => [s(r.word), `${s(r.day)}${r.custom ? ' · set by staff' : ''} · ${n(r.doodles, 'drawings')}`], remove: 'b12/doodle-words',
    set: { method: 'PUT', path: 'b12/doodle-words', keep: 'day', label: 'Set the word', fields: [{ name: 'word', label: 'Word', min: 2, max: 40 }] } },
];

/** Things without a list: staff have the number from a report. [address, name] */
export const BY_NUMBER: [string, string][] = [['spark/answers', 'Daily Spark answer'], ['b2/challenges/entries', 'Challenge entry'], ['b2/duels', 'Duel'], ['b3/ask', 'Question someone was asked'], ['b4/photo-prompt/entries', 'Photo of the week'], ['b4/gems', 'Local gem'],
  ['b5/canvas', 'Shared canvas'], ['b5/missions', 'Mission'], ['b5/moodboards', 'Moodboard'], ['b5/polls', 'Locked poll'], ['b5/office', 'Office hour'], ['b7/santa', 'Gift exchange'], ['b7/trips', 'Trip plan'], ['b8/kindness', 'Kindness note'], ['b8/jar', 'Jar note'],
  ['b9/confessions', 'Anonymous note'], ['b10/sunrise', 'Sunrise note'], ['b10/relays/links', 'Line of a story relay'], ['b10/cards', 'Card'], ['b10/countdowns', 'Countdown'], ['b11/pins', 'Pin'], ['b11/truths', 'Two truths game'], ['b11/bucket', 'Bucket list item'],
  ['b11/throwback/entries', 'Throwback entry'], ['b12/fits', 'Outfit'], ['b12/notes', 'Study note'], ['b12/pets', 'Pet'], ['b12/doodles', 'Drawing'], ['b13/answers', 'Answer'], ['b13/lang', 'Language partner profile (the person’s number)'], ['b15/cards', 'Payment card'], ['b15/place-notes', 'Place note'],
  ['b15/countdowns', 'Chat countdown'], ['b15/appreciations', 'Appreciation'], ['b16/lost', 'Lost and found post'], ['b16/recipes', 'Recipe']];

export const address = (...parts: string[]) => '/admin/addons/' + parts.map((p, i) => i ? encodeURIComponent(p) : p).join('/');
/** What is sent, or why not. */
export function ready(set: NonNullable<Section['set']>, form: Record<string, string>, row: Row | null, now: number): { body?: Row; problem?: string } {
  const body: Row = set.keep ? { [set.keep]: row?.[set.keep] } : {};
  for (const f of set.fields) {
    const v = (form[f.name] ?? '').trim();
    if (f.kind === 'days') { const d = /^\d{1,2}$/.test(v) ? Number(v) : 0; if (d < 1 || d > 30) return { problem: f.label }; body[f.name] = now + d * 86_400_000; continue; }
    if (v.length < f.min || v.length > f.max) return { problem: f.label };
    body[f.name] = v;
  }
  return { body };
}
