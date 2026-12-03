import { extOf } from './fileKind.ts';
/** E/077 what a chat file is, from its name (the server already checked that name against the bytes). */
export type DocKind = 'pdf' | 'word' | 'sheet' | 'slides' | 'text' | 'zip' | 'other';
const KIND: Record<string, DocKind> = { pdf: 'pdf', docx: 'word', xlsx: 'sheet', pptx: 'slides', txt: 'text', zip: 'zip' };
export const docKind = (name?: string | null): DocKind => KIND[extOf(name ?? '')] ?? 'other';
/** Text is read inside the chat up to 1 MB; only its start is shown. */
export const canRead = (name: string | null | undefined, size: number | null | undefined) => docKind(name) === 'text' && !!size && size <= 1048576;
export const firstPart = (text: string, max = 3000) => (text.length > max ? `${text.slice(0, max).trimEnd()}…` : text);
