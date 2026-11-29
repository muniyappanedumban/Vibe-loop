// What a file really is, from its first bytes. The server checks the same thing (backend/app/routes_uploads.py: ALLOWED + family) and
// refuses a file whose name disagrees, e.g. a photo the phone re-compressed to JPEG but still called .png.
const MIME: Record<string, string> = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', gif: 'image/gif', webp: 'image/webp', mp4: 'video/mp4', mov: 'video/quicktime', webm: 'video/webm',
  m4a: 'audio/mp4', mp3: 'audio/mpeg', ogg: 'audio/ogg', wav: 'audio/wav', pdf: 'application/pdf', zip: 'application/zip', txt: 'text/plain',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', pptx: 'application/vnd.openxmlformats-officedocument.presentationml.presentation' };
export const extOf = (name: string) => (name.includes('.') ? name.slice(name.lastIndexOf('.') + 1).toLowerCase() : '');
const HELP = 'You can send photos (JPG, PNG, GIF, WebP), videos (MP4, MOV, WebM), audio (M4A, MP3, OGG, WAV), PDF, Word, Excel, PowerPoint (new formats), text and ZIP files.';
const TIP: Record<string, string> = { heic: 'Save the photo as JPG and pick it again.', heif: 'Save the photo as JPG and pick it again.', doc: 'Save it as DOCX or PDF.', xls: 'Save it as XLSX or PDF.', ppt: 'Save it as PPTX or PDF.', csv: 'Save it as XLSX or TXT.' };
export const refusal = (name: string) => { const e = extOf(name); return `${e ? `.${e} files` : 'Files without a type'} can’t be sent. ${TIP[e] ?? HELP}`; };
/** Before uploading: the reason this file can't be sent, or null. m4v and extension-less names are settled by the bytes later. */
export const pickProblem = (name: string): string | null => { const e = extOf(name); return !e || e === 'm4v' || MIME[e] ? null : refusal(name); };

const str = (b: Uint8Array, a: number, z: number) => String.fromCharCode(...Array.from(b.slice(a, z)));
/** Extensions these bytes may carry, best first; null = not recognised (text, or something the server will judge). */
export function extsOf(b: Uint8Array): string[] | null {
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return ['jpg', 'jpeg'];
  if (str(b, 0, 8) === '\x89PNG\r\n\x1a\n') return ['png'];
  if (/^GIF8[79]a/.test(str(b, 0, 6))) return ['gif'];
  if (str(b, 0, 4) === 'RIFF') return str(b, 8, 12) === 'WEBP' ? ['webp'] : str(b, 8, 12) === 'WAVE' ? ['wav'] : [];
  if (str(b, 4, 8) === 'ftyp') {
    const brand = str(b, 8, 12);
    if (/^(heic|heix|hevc|heim|heis|mif1|msf1|avif|avis)/.test(brand)) return [];
    return brand === 'qt  ' ? ['mov', 'mp4', 'm4a'] : /^(M4A|M4B)/.test(brand) ? ['m4a', 'mp4'] : ['mp4', 'mov', 'm4a'];
  }
  if (b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3) return ['webm'];
  if (str(b, 0, 3) === 'ID3' || (b[0] === 0xff && [0xfb, 0xf3, 0xf2].includes(b[1]))) return ['mp3'];
  if (str(b, 0, 4) === 'OggS') return ['ogg'];
  if (str(b, 0, 5) === '%PDF-') return ['pdf'];
  if (str(b, 0, 4) === 'PK\x03\x04') return ['zip', 'docx', 'xlsx', 'pptx'];
  return null;
}
/** The name and type to upload under, or the reason it can't be sent. */
export function realFile(name: string, head: Uint8Array): { name: string; mime: string } | { error: string } {
  const e = extOf(name); const may = extsOf(head);
  if (!may) return e === 'txt' ? { name, mime: MIME.txt } : { error: MIME[e] ? `This file isn’t a real .${e} file, or it is damaged. Pick it again.` : refusal(name) };
  if (!may.length) return { error: refusal(MIME[e] ? 'photo.heic' : name) };
  if (may.includes(e)) return { name, mime: MIME[e] };
  // Only a harmless mislabel is corrected; a ZIP is never guessed to be a document, nor anything renamed to a ZIP.
  if (may[0] === 'zip') return { error: refusal(MIME[e] ? `file.zip-as-${e}` : name) };
  const base = (e ? name.slice(0, -(e.length + 1)) : name) || 'file';
  return { name: `${base}.${may[0]}`, mime: MIME[may[0]] };
}
