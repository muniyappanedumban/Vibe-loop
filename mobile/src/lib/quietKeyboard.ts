// H14 (features.quietKeyboard, strict OFF): in a vault chat the keyboard is asked not to correct, suggest or fill in what is typed.
// An iPhone doesn't learn words from such a field. Android keyboards may still learn them: that needs a native flag React Native doesn't have, so nothing here promises it.
const QUIET = { autoCorrect: false, spellCheck: false, autoComplete: 'off', importantForAutofill: 'no' } as const;
export const quietKeyboard = (on: boolean, inVault: boolean): Partial<typeof QUIET> => (on && inVault ? QUIET : {});
