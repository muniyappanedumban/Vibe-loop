/** Item 30 Creator Bridge: @IDs typed with spaces or commas → handles without @, lower case, once each, at most `max`. */
export const bridgeHandles = (text: string, max = 5) => [...new Set(text.split(/[\s,]+/).map(x => x.trim().replace(/^@/, '').toLowerCase()).filter(Boolean))].slice(0, max);
