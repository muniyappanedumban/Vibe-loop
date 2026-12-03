// R95 @mention suggestions in the comment box (features.mentionSuggest, OFF by default). Pure helpers, tested.
/** The word being typed after a trailing "@" (letters, digits, _ and .), or null when the caret isn't in a mention. */
export function mentionQuery(txt: string): string | null {
  const m = /(?:^|\s)@([\w.]{1,30})$/.exec(txt);
  return m ? m[1] : null;
}
/** Replace the trailing "@word" with "@handle " (handle may come with or without its "@"). */
export function applyMention(txt: string, handle: string): string {
  const h = handle.replace(/^@/, '');
  return txt.replace(/@([\w.]{1,30})$/, `@${h} `);
}
