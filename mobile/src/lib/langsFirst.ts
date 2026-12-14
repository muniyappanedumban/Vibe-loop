// Owner #35 (features.placeLanguages, OFF): the languages of the person's state come first; nothing is hidden. `first` is GET /languages/suggested.
export const langsFirst = (offered: string[], first: string[] | null | undefined): string[] => { const f = (first ?? []).filter(l => offered.includes(l)); return [...f, ...offered.filter(l => !f.includes(l))]; };
