/** Tapping one of your videos adds it as a choice (at most 3), or takes it away again. */
export const withChoice = (items: { label: string; post: string }[], post: string, text: string) =>
  items.some(c => c.post === post) ? items.filter(c => c.post !== post) : items.length >= 3 ? items : [...items, { post, label: text.trim().slice(0, 40) }];
