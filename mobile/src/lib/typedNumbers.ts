/** Phone numbers a person typed or pasted: one per line, or with commas between. Anything without at least 10 digits is left out. */
export const typedNumbers = (text: string, most = 500): string[] =>
  [...new Set(text.split(/[\n,;]+/).map(s => s.trim()).filter(s => s.length <= 30 && s.replace(/\D/g, '').length >= 10))].slice(0, most);
