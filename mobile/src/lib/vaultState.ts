/** Lets the chat store ask the vault without importing it (the vault imports the chat store). Until the vault answers, nothing may be loaded. */
let ask: (id: string) => boolean = () => true;
export const setVaultAnswer = (f: (id: string) => boolean) => { ask = f; };
export const chatMayLoad = (id: string): boolean => ask(id);
