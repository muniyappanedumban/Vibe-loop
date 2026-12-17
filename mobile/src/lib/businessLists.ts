// Suppliers and places of a business (module 60): the pure part, for node tests.
export type Supplier = { id?: string; name: string; person: string; phone: string; email: string; gstin: string; brings: string; note: string };
export type Line = { name: string; qty: number; unit: string; low: number };
export type Kind = 'branch' | 'warehouse' | 'franchise' | 'office';
export type Place = { id?: string; kind: Kind; name: string; address: string; pin: string; person: string; phone: string; open: boolean; note: string; stock: Line[]; low?: string[] };
export const KINDS: Kind[] = ['branch', 'warehouse', 'franchise', 'office'];
export const newSupplier = (): Supplier => ({ name: '', person: '', phone: '', email: '', gstin: '', brings: '', note: '' });
export const newPlace = (): Place => ({ kind: 'branch', name: '', address: '', pin: '', person: '', phone: '', open: true, note: '', stock: [] });
/** A whole number from what was typed: never below 0, never a word. */
export const whole = (s: string): number => Math.min(10_000_000, parseInt(s.replace(/\D/g, '').slice(0, 9), 10) || 0);
/** The same word finds a supplier by name, person or what they bring. */
export const find = <T extends { name: string; person: string }>(rows: T[], q: string): T[] => { const w = q.trim().toLowerCase(); return w ? rows.filter(r => `${r.name} ${r.person} ${'brings' in r ? r.brings : ''}`.toLowerCase().includes(w)) : rows; };
/** Lines without a name are not sent. */
export const ready = (p: Place): Place => ({ ...p, stock: p.stock.filter(l => l.name.trim()).map(l => ({ ...l, name: l.name.trim() })) });
