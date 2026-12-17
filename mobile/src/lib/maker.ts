// Design maker + Story maker (owner 13 Dec 2026): what the app needs to know from /maker, and the pure rules for a pasted link.
// A link gives words and where they came from. The app never takes the page's pictures, video or music (the server sends none).
import { rupeeText } from './applyFee';

export type MakerTool = 'design' | 'story' | 'photo' | 'style' | 'adpic' | 'advid' | 'scene';
export type MakerStatus = { on: boolean; usedToday: number; freePerDay: number; freeLeft: number | null; unlimited: boolean; paid: boolean; nextPaise: number; ads: boolean; credits?: number; buyReady?: boolean; /** a limit for the month (ad pictures and ad videos); null left: none for this person */ perMonth?: number; monthLeft?: number | null; /** several at once for one price (saves without the watermark); null: not sold */ pack?: { n: number; paise: number } | null };
export type MakerState = { scene?: MakerStatus; /** ready-made designs to start from (designLibrary) */ library?: boolean; design: MakerStatus; story: MakerStatus; photo?: MakerStatus; style?: MakerStatus; adpic?: MakerStatus; advid?: MakerStatus; fromLink: boolean; /** the slides may also be saved as one short video (storyVideo) */ video?: boolean; /** RAJI may draft text in this maker (makerRaji) */ raji?: { design: boolean; story: boolean }; /** what a story can become besides slides; an older server sends none */ outputs?: Partial<Record<'map' | 'timeline' | 'quiz' | 'comic', boolean>> };
export type LinkRead = { title: string | null; about: string | null; points: string[]; site: string; source: string; credit: string | null };

export const looksLikeLink = (s: string) => /^https?:\/\/[^\s/.]+\.[^\s]+$/i.test(s.trim());

/** Cut at a word, never in the middle of one. */
export function fit(s: string | null | undefined, max: number): string {
  const t = (s ?? '').replace(/\s+/g, ' ').trim(); if (t.length <= max) return t;
  const cut = t.slice(0, max + 1); const sp = cut.lastIndexOf(' ');
  return (sp > max * 0.5 ? cut.slice(0, sp) : t.slice(0, max)).replace(/[\s,;:·|-]+$/, '');
}

/** The three lines of a poster from what the link showed: headline, one detail, and the source as "from". */
export function posterLines(r: LinkRead, max = 40): { title: string; detail: string; from: string } {
  const title = fit(r.title || r.points[0] || r.about, max);
  const rest = r.points.find(p => fit(p, max) !== title) ?? (r.title ? r.about : null);
  return { title, detail: fit(rest, max), from: fit(r.credit, max) };
}

/** The words a story starts with: the subject, up to three points, and the source on its own line. */
export function storyText(r: LinkRead, max = 200): string {
  const credit = r.credit ? `\n${r.credit}` : '';
  const body = [r.title, ...r.points.slice(0, 3)].filter(Boolean).join('\n') || (r.about ?? '');
  return fit(body, max - credit.length) + credit;
}

/** One plain line under the tool: how many are left, or what happens next. */
export function leftLine(s: MakerStatus): string {
  if (s.unlimited) return 'No daily limit on your plan';
  if (s.perMonth && s.monthLeft === 0) return 'All used for this month';
  if ((s.freeLeft ?? 0) > 0) return s.freeLeft === 1 ? '1 free left today' : `${s.freeLeft} free left today`;
  if ((s.credits ?? 0) > 0) return s.credits === 1 ? '1 bought one left' : `${s.credits} bought ones left`;
  if (s.paid && !s.buyReady) return "Today's free ones are used. Buying more is coming later.";
  if (s.paid && s.nextPaise > 0) return `Today's free ones are used. The next one costs ${rupeeText(s.nextPaise)}.`;
  return "Today's free ones are used. More tomorrow.";
}

/** A paid extra: the person may tap Make, sees the price, and only then pays (the server never spends without payPaise). */
export const canMake = (s: MakerStatus) => s.on && (s.unlimited || (s.freeLeft ?? 0) > 0 || (s.credits ?? 0) > 0 || (s.buyReady === true && s.paid && s.nextPaise > 0));

export type PriceAsk = { paise: number; balancePaise: number };
/** One id per finished item, the same on a retry of that item (8 to 60 characters), so a lost answer never pays twice. */
export const newIdem = (now = Date.now(), rnd = Math.random()) => `mk-${now.toString(36)}-${Math.floor(rnd * 0xffffffff).toString(36).padStart(7, '0')}`;
/** The server's "this one costs" answer (402 with a price). Anything else is not a price question. */
export function askFrom(status: number | undefined, body: any): PriceAsk | null {
  const d = body?.detail; return status === 402 && d && typeof d.paise === 'number' && d.paise > 0 ? { paise: d.paise, balancePaise: Math.max(0, Number(d.balancePaise) || 0) } : null;
}
export const canPay = (a: PriceAsk) => a.balancePaise >= a.paise;
export const askLine = (a: PriceAsk) => canPay(a) ? `This one costs ${rupeeText(a.paise)}. Your credits: ${rupeeText(a.balancePaise)}.`
  : `This one costs ${rupeeText(a.paise)}. Your credits: ${rupeeText(a.balancePaise)}, which is not enough.`;
