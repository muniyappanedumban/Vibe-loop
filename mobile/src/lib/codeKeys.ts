/** What the code box does next so the keyboard is open: nothing, take the focus, or let go and take it again (Android can keep the focus with no keyboard). Three tries at most: with a real keyboard none ever opens. */
export const keysStep = (os: string, focused: boolean, keys: boolean, tries: number): 'done' | 'focus' | 'again' =>
  tries >= 4 ? 'done' : !focused ? 'focus' : os === 'android' && !keys ? 'again' : 'done';
