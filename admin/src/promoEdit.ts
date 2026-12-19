// Editing a promotion (PromotionCentre): the server replaces every field, so the ones the form doesn't show go back as they are (test/promoEdit.test.ts).
import { istToMs, msToIst } from './schedules';
export type Cta = { label: string; url?: string | null; deepLink?: string | null };
export type PromoFull = { priority?: number; title: string; text: string; format: string; channel: string; media: { url: string; kind: string } | null; cta: Cta | null; startAt: number | null; endAt: number | null; zone?: { shapes?: import('./mapShapes').Shape[]; [k: string]: unknown } | null };
export const promoForm = (p: PromoFull) => ({ order: String(p.priority ?? 0), title: p.title, text: p.text, media: p.media, label: p.cta?.label ?? '', link: p.cta?.url ?? p.cta?.deepLink ?? '', start: msToIst(p.startAt), end: msToIst(p.endAt), shapes: (p.zone?.shapes ?? []) as import('./mapShapes').Shape[] });
export type PromoForm = ReturnType<typeof promoForm>;

export function promoBody<P extends PromoFull>(p: P, f: PromoForm): P {
  const was = promoForm(p), link = f.link.trim(), label = f.label.trim();
  const cta: Cta | null = label === was.label && link === was.link ? p.cta : !label ? null : link === was.link ? { ...p.cta, label } : { label, ...(link ? (/^(loopvib|vibeloop):\/\//.test(link) ? { deepLink: link } : { url: link }) : {}) };
  const { shapes: _old, ...zoneRest } = p.zone ?? {};      // drawn map areas: sent only when there are some, so a promotion without them is unchanged
  return { ...p, ...(f.order === was.order || !/^-?\d{1,4}$/.test(f.order.trim()) ? {} : { priority: Math.max(-100, Math.min(1000, +f.order)) }), title: f.title.trim(), text: f.text.trim(), media: f.media, cta, ...(f.shapes.length || p.zone?.shapes?.length ? { zone: { ...zoneRest, ...(f.shapes.length ? { shapes: f.shapes } : {}) } } : {}),
    startAt: f.start === was.start ? p.startAt : istToMs(f.start), endAt: f.end === was.end ? p.endAt : istToMs(f.end) };   // an untouched time keeps its seconds
}
