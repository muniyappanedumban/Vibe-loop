/** English headings are kept in capitals in the word list; the LoopVib look writes them like a sentence. Other scripts have no capitals and stay as they are. */
export function sentence(s: string): string {
  if (!/[A-Z]{2}/.test(s) || s !== s.toUpperCase()) return s;
  const low = s.toLowerCase().replace(/\braji\b/g, 'RAJI').replace(/\bloopvib\b/g, 'LoopVib').replace(/\bi\b/g, 'I');
  return low.charAt(0).toUpperCase() + low.slice(1);
}
