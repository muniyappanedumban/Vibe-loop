// One line about a message (pinned bar, quotes, reminders, search…): never a sticker's or card's code, or a Mystery Drop's secret. Same shapes as backend
// routes_chat.notice_words. The server cuts a quote to 200 characters, so a long card can arrive without its end: that counts too.
export const shortWords = (text: string | null | undefined): string => {
  const t = (text ?? '').trim();
  if (/^\[\[(v|b):\d{1,4}\]\]$|^\[\[s:\d\.\d\.[^\]]+\]\]$/.test(t)) return 'Sticker';
  return /^\[\[(mystery|timer|place|way|id|touch|bounce|beat|kolam|game|deck|swara|relay|line):/.test(t) && (t.startsWith('[[mystery:') || t.endsWith(']]') || !t.includes(']]')) ? 'Special card' : text ?? '';
};
