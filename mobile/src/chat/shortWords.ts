// One line about a message (pinned bar, reply bar): never a sticker's or card's code, or a Mystery Drop's secret. Same shapes as backend routes_chat.notice_words.
export const shortWords = (text: string | undefined): string => {
  const t = (text ?? '').trim(); const own = /^\[\[s:\d\.\d\.([^\]]+)\]\]$/.exec(t);
  return own || /^\[\[(v|b):\d{1,4}\]\]$/.test(t) ? 'Sticker' : /^\[\[(mystery|timer|place|id):[\s\S]*\]\]$/.test(t) ? 'Special card' : text ?? '';
};
